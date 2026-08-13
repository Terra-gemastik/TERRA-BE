# TERRA — Backend

Two-sided matching platform connecting farmers holding unsold harvest to B2B
buyers who don't need cosmetic quality. Built for **GEMASTIK 2026**
(Pengembangan Perangkat Lunak).

**This repository is the backend only.** The production client is a React
Native app built separately by a teammate. There is no web frontend and none
should be added — see `context.md`, "No Web Frontend". FastAPI's Swagger UI at
`/docs` is both the live API contract for the mobile teammate and the manual
test surface.

Source of truth: [PRD.md](PRD.md) for *what* to build, [context.md](context.md)
for *how* to structure it.

---

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
cp .env.example .env              # then set DATABASE_URL

python -m scripts.init_db --seed  # create schema + demo data
uvicorn terra.main:app --reload
```

Open **http://127.0.0.1:8000/docs**, press **Authorize**, paste `demo-petani-1`.

Then, to walk the entire flow end to end without clicking anything:

```bash
python -m scripts.smoke_flow
```

### You need a PostgreSQL to point at

Anything Postgres 13+ works. The fastest options:

```bash
# Docker
docker run --name terra-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 -d postgres:16
createdb -h localhost -U postgres terra     # or: CREATE DATABASE terra;
```

…or a free Neon project, or an existing local install. Set `DATABASE_URL` in
`.env` accordingly. **No application code changes between any of these** — see
"Database" below.

---

## Layout

```
api/index.py            Vercel entrypoint — the only Vercel-specific file
vercel.json             function config (see "Vercel deployment" — thinner than it should be)
config/                 rule base + shelf life (hand-edited), OSM directory (generated)
scripts/                init_db.py, export_openapi.py, ingest_osm.py, smoke_flow.py
terra/
  main.py               app factory, router mounting, error mapping
  core/                 shared infrastructure — the one package all modules may import
    config.py           env settings (incl. DATABASE_URL)
    db.py               per-request connection, serverless-shaped
    deps.py             ★ THE WIRING FILE — where modules meet
    domain.py           Indonesian domain enums + cross-seam DTOs
    geo.py              Haversine (D-01, F-02)
    events.py           §12 analytics
    storage.py          image storage port          [PLACEHOLDER]
    security.py         MVP token auth
    errors.py           domain exceptions → HTTP
  modules/              one folder per PRD feature area
  db/                   schema.sql, seed.py
```

Every module folder has the same shape:

```
router.py      HTTP layer — translate, delegate, return. No logic.
schemas.py     request/response models (the contract the RN app builds against)
service.py     the logic. Never imports FastAPI, never imports another module.
repository.py  SQL. Touches only tables this module owns.
ports.py       Protocols for what this module needs FROM others (+ no-op fallbacks)
```

---

## Modules and how they map to the PRD

| Module | PRD | Owns tables | Status |
|---|---|---|---|
| `onboarding` | Epic A | `profil_petani`, `profil_pembeli` | Real |
| `classification` | Epic B | `klasifikasi` | **Mock model, final interface** |
| `listings` | §8 entities, B-09, E-01/E-04, H-02 | `penawaran_petani`, `permintaan_pembeli` | Real |
| `recommendation` | Epic C | — (reads `config/rule_base.yaml`) | Real |
| `matching` | Epics D, E | `kecocokan` | Real (Haversine) |
| `trust` | Epic F | `transaksi`, `laporan_ketidaksesuaian`, `reputasi` | Real |
| `notifications` | Epic H | `notifikasi` | **Real events, placeholder delivery** |
| `community` | Epic G | `pos_komunitas` | Real (card payload, no web page) |
| `dashboard` | Epic I | — (aggregates via ports) | Real |

`listings` is not in the PRD's module list — it exists because
`PenawaranPetani` and `PermintaanPembeli` are read by six other modules, and
parking them inside `matching` would mean deleting `matching` breaks
everything.

The PRD §9 table `basis_pengetahuan_penyaluran` is deliberately **not** in the
database. The rule base lives in `config/rule_base.yaml` so non-engineers can
edit it without a migration or a deploy (C-04).

---

## Modularity: the delete test

The stated requirement was that any one module can be deleted or rewritten
without breaking the others. That is enforced structurally, not by convention:

- A module may import `terra.core`. **A module may never import another
  module** — not its service, not its schemas.
- When module A needs something from B, A declares the shape it needs as a
  `Protocol` in its own `ports.py`. `core/deps.py` passes in B's service at
  construction time. B satisfies it structurally and never learns A exists.
- **Every port ships a no-op fallback** in the consumer's `ports.py`. A missing
  provider degrades one feature instead of crashing the process.
- `core/deps.py` and `main.py`'s router list are the only two files that know
  all nine modules exist. That is the blast radius.

Verified by deleting module folders and booting the app (endpoint counts were
taken before the venue-directory endpoint was added, so they now read one
lower than the current 38-path total):

```
$ rm -rf terra/modules/{notifications,recommendation,dashboard}
  → app boots, most endpoints remain, three warnings logged

$ rm -rf terra/modules/{matching,trust}
  → app boots; offers still publish, they just don't auto-match
    and carry no reputation
```

Construction order in `deps.py` resolves two genuine cycles (`listings`↔
`matching` for E-02, `onboarding`↔`trust` for A-04) by building a read-only
instance first and the full instance second. No lazy proxies, no service
locator.

---

## What is real vs. placeholder

**Three placeholders. Everything else is real logic.**

| # | Placeholder | File | What you see instead |
|---|---|---|---|
| 1 | YOLO classification | `modules/classification/pengklasifikasi_mock.py` | Plausible varied fake results; `sumber_placeholder: true` on every response and row |
| 2 | Push delivery | `modules/notifications/pengirim.py` | Notification composed, prioritised and stored; `status_kirim: "tercatat"`; readable at `GET /notifikasi/saya` |
| 3 | Image storage | `core/storage.py` | Deterministic fake URL; bytes are classified in memory then discarded |

Placeholder #3 wasn't in the original brief — it's forced by the deployment
target. Vercel functions have no persistent disk and neither PRD.md nor
context.md picks an object store, so rather than guessing, the call is isolated
behind a port with the same TODO treatment as the other two.

Real and working: Haversine matching both directions, the rule engine,
two-directional reputation from logged events, mismatch reporting, shelf-life
urgency, share card generation, impact aggregation, onboarding/profile CRUD,
the confidence threshold and its manual fallback, and the F-02 geotag check.

### What "real interface, fake implementation" means here

The mock is **deterministic in the image bytes** — the same photo always
returns the same result, so a demo is repeatable and a screenshot stays true —
and **varied across photos**, so it never looks canned. About 1 in 8 results
lands below the confidence threshold on purpose, because the low-confidence
branch (B-06) is a P0 requirement that needs to be reachable live without
hunting for a special photo.

---

## Swapping in the trained YOLO model

**The seam is `terra/modules/classification/pengklasifikasi.py`.** It contains
one Protocol and the shape it returns. Nothing else in TERRA knows anything
about classification.

**Step 1** — create `modules/classification/pengklasifikasi_yolo.py`:

```python
from ultralytics import YOLO
from .pengklasifikasi import Deteksi, HasilKlasifikasi

class PengklasifikasiYOLO:
    def __init__(self, jalur_model: str) -> None:
        self._model = YOLO(jalur_model)          # models/terra_yolo.pt

    async def klasifikasi(self, *, citra, komoditas, pemicu) -> HasilKlasifikasi:
        hasil = self._model.predict(citra, verbose=False)
        ...  # map boxes → Deteksi, class ids → KondisiKode
        return HasilKlasifikasi(..., sumber_placeholder=False)
```

**Step 2** — return it from `core/deps.py::get_pengklasifikasi()` when
`USE_MOCK_CLASSIFIER=false`. That function is the only place in the codebase
that names an implementation.

**Step 3** — set `USE_MOCK_CLASSIFIER=false`.

That's the whole change. What the integration will need:

- **Trained weights** at `models/terra_yolo.pt` (gitignored — too large).
- **A class-id → `KondisiKode` mapping** agreed with whoever trains the model.
  Record the training class order somewhere permanent; a silent reordering
  between training runs is the likeliest way this breaks.
- **`ultralytics` in requirements.txt** — but note it pulls in torch (~2GB),
  which does not fit in a Vercel serverless function. Realistically inference
  moves to a separate always-on host (HF Spaces, Modal, Railway, a GPU box)
  and `PengklasifikasiYOLO` becomes a thin HTTP client. **The Protocol is
  identical either way** — that is the point of the seam.
- **Latency budget**: PRD NF-01 gives the whole call < 5s on 4G.

Deliberately not rebuilt when the model lands: confidence thresholding, the
manual fallback, plain-language labelling, the geotag check, persistence and
event logging. All of that lives in `service.py` and already works against a
real model.

The same pattern applies to the other two placeholders — `get_pengirim()` and
`get_penyimpanan()` in the same file.

---

## Database

`DATABASE_URL` is the only knob. Local Postgres, Neon, Supabase and any
PgBouncer in front of them differ by that string alone — **there is no
provider-specific code anywhere in this repository.** Switching is a `.env`
edit, not a code change.

Currently pointed at a local Postgres for development. `context.md` records
Neon (pooled endpoint) as the production choice; that decision is untouched and
this structure is what makes honouring it a one-line change.

Shaped for serverless, per the brief:

- **Nothing connects at import time.** No module-level engine, no module-level
  pool. A pool held across a frozen Vercel invocation either burns a connection
  slot or gets torn down mid-flight.
- **One short-lived connection per request**, opened by the `get_conn`
  dependency and closed when the response is sent.
- **Pooling is the provider's job**, upstream where it survives our process
  dying. Point `DATABASE_URL` at Neon's `-pooler` host or Supabase's 6543.
- **Prepared statements auto-disable** behind a pooler.
  `Settings.is_pooled_connection` detects it from the DSN shape, because a
  transaction-mode pooler will hand the next EXECUTE to a backend that never
  saw the PREPARE.
- **Demand expiry is evaluated on read** (E-04) rather than by a sweeper job —
  there is no always-on process to run one.

---

## Vercel deployment

| Local | Vercel |
|---|---|
| `uvicorn terra.main:app` | `api/index.py` exports `app`; the platform serves it |
| `.env` | Project → Settings → Environment Variables |
| local Postgres | Neon pooled connection string |
| `config/*.yaml` read from disk | same, shipped with the function bundle |

```bash
npm i -g vercel
vercel link
vercel env add DATABASE_URL       # the pooled connection string
vercel deploy
```

`api/index.py` is the only Vercel-aware file in the repository — everything
else runs unchanged under uvicorn, in a test, or in a script. It sets
`app.root_path = "/api"` because the platform serves the function under that
prefix.

Run `python -m scripts.init_db --seed` once against the production database
before demoing (it connects over the network like anything else).

---

## Demo path

The forward flow (PRD §10.1), all runnable from `/docs`:

```
POST /klasifikasi                          upload photo → condition + confidence
POST /penawaran                            publish; auto-fires the reverse scan
GET  /penawaran/{id}/rekomendasi           2–3 options, each naming its rule
GET  /penawaran/{id}/pembeli               ranked buyers + score breakdown
GET  /penawaran/{id}/tempat-penyaluran     nearby pasar/peternak from open data
GET  /penawaran/{id}/kartu                 share card payload
```

Note what happens *when*. Classification alone searches for nothing. The
reverse scan (E-02/E-03) fires on `POST /penawaran` — publishing is what
notifies buyers. `/rekomendasi` then runs the rule engine and asks matching for
a per-option buyer count. The full buyer list and the venue list are separate
calls the farmer makes deliberately.

The reverse flow (§10.2) — switch to a buyer token:

```
POST /permintaan                           post standing demand
  … a farmer publishes matching supply …
GET  /notifikasi/saya                      the alert that fired
GET  /kecocokan/saya                       matches against your demands
```

**Seed data** puts 2 farmers and 6 buyers around Lembang / Bandung Barat,
spread 5–30 km apart so radius filtering visibly does something rather than
matching everyone. Buyer `pmt_keripik` has a deliberately high
`volume_minimum` so small offers get filtered out and the API says why (D-04);
`pmt_jus_wortel` has a tight severity ceiling.

Reputation is seeded from real transaction events and then **recomputed by the
actual `TrustService`**, not hand-written — so the demo can't show numbers the
application itself couldn't produce. The result gives you the contrast PRD F-06
asks for: `usr_petani_1` clean, `usr_petani_2` carrying a confirmed mismatch
report (accuracy 50%), and `usr_pembeli_6` with a cancellation on record
(reliability 0%).

Tokens: `demo-petani-1`, `demo-petani-2`, `demo-pembeli-1` … `demo-pembeli-6`.

---

## Editing the recommendation rules

`config/rule_base.yaml` is edited by non-engineers — see
[config/README.md](config/README.md) (written in Indonesian for the team).
The file is re-read whenever its mtime changes, so a local edit takes effect
without a restart. Validate an edit with:

```bash
python -m terra.modules.recommendation.rules
```

A broken edit reports the offending **rule id** and field, not a stack trace.

The rule base covers **80 of 80** reachable `komoditas × jenis_kondisi ×
tingkat_keparahan` combinations, so no farmer hits a "no rule for this" dead
end on the five supported commodities. Adding a commodity means adding rows for
every condition × severity it can produce, or reopening that hole.

**Routing decisions carry citations.** Each rule's comment block cites the
source behind it — tomato pomace as ruminant feed, the glycoalkaloid hazard in
wounded potatoes, cull-carrot feeding limits, SNI 19-7030-2004 for compost.
Full list in [config/README.md](config/README.md). **The Rp/kg figures are not
sourced** — no public data prices off-grade produce at the Indonesian farmgate,
so they remain provisional estimates (PRD §15).

---

## The open-data venue directory

`config/direktori_osm.yaml` answers "no buyer is registered near me, now what?"
by naming real nearby places — pasar, peternakan, compost facilities — served
at `GET /penawaran/{id}/tempat-penyaluran`.

```bash
python -m scripts.ingest_osm                       # Lembang, 40 km
python -m scripts.ingest_osm --lat -7.2 --lon 112.7 --radius 30
```

It is deliberately **not** merged with registered buyer demand. A demand
posting means someone wants this; a directory entry means only that a place
exists. Every row is `status_verifikasi: dari_sumber_terbuka`, and the response
type carries no price, reputation or contact field at all.

**Two licence obligations, both load-bearing:**

1. **Attribution.** The data is OpenStreetMap under **ODbL 1.0**. Any surface
   showing it must display "© OpenStreetMap contributors". The API returns
   `atribusi` and `lisensi` in the payload so a client cannot silently omit it.
2. **Share-alike.** Extracting OSM into our file creates a Derivative Database.
   That is why it lives in its **own** file and must never be mixed with
   team-curated or farmer-contributed entries — the OSMF "Collective Database"
   pattern keeps share-alike off our own data.

No contact details are collected. OSM has almost none for this region, and a
small business's number in Indonesia is usually a personal number — personal
data under UU 27/2022. Contacts enter by consent, never by scraper.

Honest coverage for Lembang: **83 pasar, 7 peternak, 1 compost, 0 pengolah
pangan.** Open data solves the pasar problem and does nothing for industrial
buyers; that category needs self-registration or team curation.

---

## Out of scope — do not add

Per PRD §3.2 and context.md "Explicit Non-Goals":

- **No transport cost logic.** No Rp/km tariffs, no net-value-after-shipping,
  no cost-based filtering or ranking. Distance is used to filter (radius) and
  to rank (proximity), and for nothing else. `core/geo.py` and
  `modules/matching/pencocok.py` both carry this warning at the top, and every
  stored match records `catatan_lingkup` saying so explicitly.
- **No shipment consolidation.** The community board is a passive surface
  (G-04); a board that groups farmers by shared destination is the cut feature
  wearing a hat.
- **No payment processing or escrow.** `transaksi` records that an agreement
  happened; it moves no money.
- **No web frontend**, including throwaway test scaffolding. Use `/docs`, or
  `scripts/smoke_flow.py` for multi-step flows.

One thing that looks like cost but isn't: `rentang_harga` on
`PermintaanPembeli` is the buyer's offer price per kg of produce (E-01). That's
demand data and it stays.

---

## Known gaps

- **`GET /laporan/{id}/tinjau` has no moderator role.** Any authenticated user
  can confirm a mismatch report. Production-grade auth is out of scope for the
  MVP (context.md), and a half-built admin role would be worse than an honest
  gap — but gate this endpoint first when roles arrive.
- **Share cards don't produce a WhatsApp link preview.** PRD §6.7's acceptance
  criterion needs a public HTML page with OG meta tags, which context.md rules
  out. The card payload + deep link + native share sheet (G-01, G-02) work.
- **Photo URLs resolve to nothing** until real object storage is chosen.
- **H-03** (urgent listings notified more prominently) is P2 and not built.
  `mendesak` is already computed and stored, so a real sender maps it to the
  provider's priority field with no logic change.
- **Auth is a plaintext token lookup.** Fine for the MVP by explicit decision;
  not fine for real users.
- **The venue directory has no pengolah pangan.** Open data covers pasar well
  and industrial food processors not at all, so the highest-value buyer type
  still depends on registration or manual curation. This is a property of the
  available data, not of the code — the directory format and the endpoint
  handle that category the moment entries exist.

Operational notes for contributors — deployment caveats, in-progress work and
environment quirks — live in [context.md](context.md) rather than here.

---

## Verification status

- All sources compile; the app imports and generates a valid OpenAPI schema
  with **38 paths** across 9 modules.
- Rule base loads and validates: **16 rules, 38 options**, all five
  commodities, and **80 of 80 reachable combinations covered** — verified by
  enumerating every `komoditas × jenis_kondisi × tingkat_keparahan` the
  classifier can produce and confirming each one fires a rule. No farmer
  reaches a "no recommendation available" dead end.
- Recommendation ordering audited across all 80 combinations: no empty result,
  no duplicated destination, every result inside PRD C-01's 2–3 option range.
- Venue directory loads and validates: 91 entries, ODbL attribution intact, no
  contact fields present.
- Modularity verified by deletion, not asserted — see "the delete test".

To reproduce the end-to-end flow against a live database:

```bash
python -m scripts.init_db --seed     # schema + demo data
python -m scripts.smoke_flow         # walks PRD §10.1 and §10.2
```

`smoke_flow` prints each step's result and exits non-zero on the first failure.
The checks above were run as one-off scripts rather than a committed `pytest`
suite; the pure-logic modules (`pencocok.py`, `reputasi.py`,
`jendela_simpan.py`, `rules.py`) have no I/O and would be straightforward to
cover if the team wants regression protection.
