# TERRA — Product Requirements Document (PRD)

| | |
|---|---|
| **Product** | Terra — Platform Dua Sisi untuk Penyaluran Hasil Panen Tidak Terserap Pasar |
| **Version** | 1.0 |
| **Status** | Draft for team review |
| **Owner** | Ammar Muhammad Rafif |
| **Contributors** | Muhammad Kaila Aidam Riyan, Lessyarta Kamali Sopamena Pirade |
| **Related docs** | Proposal Gemastik 2026 v2, ToR Wawancara TERRA, Interview Findings Summary |
| **Competition milestone** | GEMASTIK 2026 — Pengembangan Perangkat Lunak |

---

## 0. Explicit Scope Note (read first)

This PRD deliberately **excludes the logistics/transport cost-feasibility module** that appears in the proposal document (proposal §4.4, "Modul Kelayakan Logistik" — net-value-after-shipping calculator and multi-farmer consolidation logic). That module remains in the proposal as a forward-looking differentiator but is treated here as **not buildable within the competition timeline** and is formally out of scope for this PRD (see §3.2).

What survives from the logistics-driven interview findings, because it's cheap to build and doesn't require transport cost modeling:
- **Radius-based proximity filtering** (hyper-local matching) — this is just a distance filter, not a cost calculator.
- **Urgency flagging** based on shelf-life windows — this is a date calculation, not a logistics calculation.
- **Community board and shareable offer cards** — general coordination surface; the PRD does not commit to building shipment-pooling logic on top of it.

Everything involving Rp/km tariffs, net-value-after-shipping, or multi-party cost-splitting is removed.

---

## 1. Overview

### 1.1 Problem Statement (condensed)

Farmers lose value on two distinct failure paths: (A) cosmetic defects rejected by consumer-facing buyers despite the produce being safe and nutritious, and (B) last-minute order cancellations during oversupply periods, where verbally-agreed purchases are pulled and farmers absorb 100% of the loss because no alternative buyer can be found in time. On the demand side, small-to-medium food processors independently report that supply continuity — not cosmetic quality — is their single largest sourcing constraint. These two failures are geographically co-located but not connected.

### 1.2 Product Vision

Terra is a two-sided matching layer that translates a photo of unsold harvest into a machine-readable condition label, and connects that label to nearby B2B buyers (processors, livestock farmers, compost producers) who don't require cosmetic quality — without requiring farmers to leave the communication channels (WhatsApp, Facebook groups) they already use.

### 1.3 What This Document Covers

This PRD defines the buildable product for the GEMASTIK submission: classification, rule-based recommendation, radius-based two-sided matching, a trust/verification layer, and community-channel integration. It does not define the transport-cost engine (see §3.2).

---

## 2. Goals and Success Metrics

### 2.1 Product Goals

| # | Goal |
|---|---|
| G1 | Produce a standardized, machine-readable condition label from a photo, for both defect and no-defect (oversupply) cases |
| G2 | Surface actionable, non-generic disposal/sale recommendations tied to actual nearby demand |
| G3 | Connect farmer supply to buyer demand bidirectionally (farmer-initiated and buyer-initiated) |
| G4 | Reduce the risk of misrepresented condition claims through verifiable evidence, not just self-report |
| G5 | Fit into farmers' existing communication behavior rather than requiring migration to an isolated app |

### 2.2 Success Metrics (for demo/evaluation purposes — not live-traffic KPIs)

| Metric | Target for competition demo | Notes |
|---|---|---|
| Classification produces a label (any class, incl. K0) within target latency | < 5 seconds on 4G | NF-01 |
| End-to-end flow completion (upload → recommendation → matched buyer) | Demonstrable without manual intervention | Core demo path |
| Reverse-match notification fires correctly | Triggers within test scenario | Validates two-sidedness claim |
| Judge-facing: number of judge feedback points (original 8) with a traceable PRD requirement | 8/8 | Cross-reference in §14 |

---

## 3. Scope

### 3.1 In Scope (MVP — this PRD)

- Condition classification (CV/YOLO) for defect types + no-defect class
- Manual classification fallback
- Rule-based recommendation engine (commodity × condition → disposal option)
- Radius-based two-sided matching (forward and reverse), Haversine distance only — no cost modeling
- Urgency flagging based on shelf-life estimate
- Trust layer: photo metadata verification, mismatch reporting, two-way reputation
- Shareable offer cards (for WhatsApp/Facebook)
- Community board (general coordination, not transport-specific)
- Buyer demand posting (reverse flow)
- Impact dashboard

### 3.2 Out of Scope (explicit)

| Excluded | Reason |
|---|---|
| **Transport cost calculation (Rp/km, Rp/kg tariffs)** | Requires real tariff data the team doesn't have validated; high effort for uncertain payoff within competition timeline |
| **Net-value-after-shipping gating** | Depends on the above; would block/hide matches based on unverified cost assumptions |
| **Multi-farmer shipment consolidation logic** | Depends on cost modeling; assumes farmer-to-farmer trust coordination that is not validated for the app context (only validated as an informal, socially-mediated practice) |
| **Third-party logistics/shipping API integration** (Lalamove-type) | No integration partner secured; not needed for MVP demo |
| **Payment processing / escrow** | Stated as out of scope in the proposal (§1.5); unchanged |
| **Live courier booking** | Same as above |
| **Full buyer-side interview-validated demand data** | Not yet collected; buyer-side knowledge base entries remain literature-derived until validated (flagged in proposal §3.1.2) |

**Handling this at the proposal/pitch level:** because the proposal document frames logistics as Terra's primary methodological differentiator (proposal §1.1.4, §4.4), and this PRD does not build it, the team should decide explicitly how to present this gap to judges — see the closing note after this document is delivered.

### 3.3 Assumptions & Dependencies

- A working YOLO classification model exists or will exist per the proposal's Sprint 3 (dataset + training), independent of this PRD.
- Seeded/mock buyer data will be used for demo purposes per proposal §1.5 batasan.
- No live logistics partner or tariff source is assumed.
- Farmers and buyers are assumed to have basic smartphone literacy per proposal §3.1.3 adoption considerations.

---

## 4. Users & Personas

### 4.1 Persona: Petani (Farmer / Supply Side)

| | |
|---|---|
| **Goal** | Recover some value from harvest that a buyer just rejected or that the retail market won't take, before it spoils |
| **Pain points** | Doesn't know who else might want it; verbal deals get cancelled with no recourse; already relies on WhatsApp/Facebook groups informally |
| **Tech comfort** | Variable; low-friction flows and manual fallback required (proposal §3.1.3) |
| **Trigger moment** | Just had an order cancelled, or sorted out cosmetically-rejected produce during harvest |

### 4.2 Persona: Pembeli Industri (Buyer / Demand Side)

| | |
|---|---|
| **Goal** | Secure a continuous, predictable raw material supply; cosmetic appearance is explicitly not a priority |
| **Pain points** | Supply continuity is their top-ranked sourcing constraint (weight 0.3088 in cited literature, proposal §1.1.5); no structured way to signal demand to nearby farmers |
| **Trigger moment** | Running low on input stock; wants to post standing demand rather than search reactively |

---

## 5. Epics and User Stories

### Epic A — Onboarding & Profile

- As a farmer, I want to sign up with minimal fields, so I can start using the app without a long setup process.
- As a buyer, I want to register my business type (processor / livestock / compost / other) so recommendations and matches are relevant to what I can use.

### Epic B — Condition Classification

- As a farmer, I want to photograph my harvest and get an automatic condition read, so I don't have to describe it manually in inconsistent terms.
- As a farmer, I want a manual override if I already know the condition, so I'm not blocked by the model.
- As a farmer, I want to understand why the system is uncertain (low confidence), so I know whether to retake the photo.

### Epic C — Recommendation Engine

- As a farmer, I want 2–3 concrete disposal/sale options for my harvest's condition, so I have alternatives to dumping it or accepting the lowest offer.
- As a farmer, I want to know approximately what each option is worth, so I can compare it to what I'd get otherwise.

### Epic D — Two-Sided Matching (Forward)

- As a farmer, I want to see nearby buyers who want produce in my harvest's condition, so I don't waste time contacting buyers who won't take it.
- As a farmer, I want listings ranked by relevance and proximity, so the most viable options surface first.

### Epic E — Reverse Matching (Buyer-Initiated)

- As a buyer, I want to post what I need (commodity, acceptable condition, volume, radius), so farmers with matching supply can find me without me searching manually.
- As a buyer, I want to be notified when new matching supply appears, so I don't have to keep checking the app.

### Epic F — Trust & Verification

- As a buyer, I want confidence that a listed condition reflects reality, so I don't waste a trip or a purchase on misrepresented goods.
- As a farmer, I want buyers held accountable too, so I'm not the only side facing reputational consequences (this directly reflects the interview finding that buyer-side cancellation is also a reliability problem).

### Epic G — Community & Sharing

- As a farmer, I want to share a listing directly to my existing WhatsApp/Facebook groups, so I can use the channel I already trust without abandoning it.
- As a farmer, I want a community board for my region, so I can see what others are dealing with and coordinate informally.

### Epic H — Notifications

- As a buyer, I want an alert the moment matching supply appears, especially for urgent (short shelf-life) listings.

### Epic I — Impact Dashboard

- As a farmer, I want to see cumulative value I've recovered through the app, so I have evidence the platform is worth continuing to use.

---

## 6. Functional Requirements

Priority key: **P0** = required for competition demo. **P1** = strongly desired, cut if time-constrained. **P2** = post-competition roadmap.

### 6.1 Epic A — Onboarding & Profile

| ID | Requirement | Priority |
|---|---|---|
| A-01 | User selects role at signup: Petani or Pembeli | P0 |
| A-02 | Farmer profile captures: name, primary location (GPS or manual pin), primary commodities grown | P0 |
| A-03 | Buyer profile captures: business type (pengolah pangan / peternak / produsen kompos / lainnya), location | P0 |
| A-04 | Profile displays reputation summary (see Epic F) once transaction history exists | P1 |

**Acceptance criteria:** A new user can complete signup and reach the home screen in under 3 taps/screens (per proposal NF-02).

### 6.2 Epic B — Condition Classification

| ID | Requirement | Priority |
|---|---|---|
| B-01 | User uploads 1–3 photos via in-app camera capture | P0 |
| B-02 | System timestamps and geotags each photo at capture | P0 |
| B-03 | User selects commodity from supported list (tomat, kentang, wortel, jagung; sayuran daun supported for oversupply scenario only per proposal §3.2) | P0 |
| B-04 | User indicates trigger: cacat mutu or kelebihan pasokan | P0 |
| B-05 | System runs YOLO inference and returns condition class (K0–K6 per proposal Table 4.2) + confidence score | P0 |
| B-06 | If confidence is below threshold, system prompts re-upload or manual selection | P0 |
| B-07 | Manual classification path exists; resulting listing is tagged "self-reported" | P0 |
| B-08 | Result is displayed in plain language, not raw class codes | P0 |
| B-09 | User optionally enters days-since-harvest and storage condition (open/closed/refrigerated) | P1 |

**Acceptance criteria:** Given a valid photo, the system returns a condition label and confidence score within 5 seconds on a 4G connection (NF-01). Given a photo below confidence threshold, the system does not silently proceed — it explicitly prompts the user.

**Edge cases:**
- No photo provided → block submission with clear message.
- Photo shows no recognizable produce → return low confidence, route to manual fallback.
- Multiple commodities visible in one photo → out of scope for MVP; instruct single-commodity photos only.

### 6.3 Epic C — Recommendation Engine

| ID | Requirement | Priority |
|---|---|---|
| C-01 | Given commodity + condition + severity, system returns 2–3 disposal/sale options from the rule-based knowledge base (proposal Table 4.3) | P0 |
| C-02 | Each option shows: name, estimated value range, effort level (Rendah/Sedang/Tinggi) | P0 |
| C-03 | Each option indicates whether a matching buyer currently exists nearby (see Epic D) vs. "no match found — informational only" | P0 |
| C-04 | Knowledge base is a static, editable rule table (commodity × condition × severity → option), not ML-based | P0 |
| C-05 | If days-since-harvest / storage condition inputs (B-09) are provided, deprioritize options requiring near-immediate freshness for aged/poorly-stored produce | P1 |

**Acceptance criteria:** Every recommendation returned must trace to an explicit row in the knowledge base — no recommendation should be generated without a defined rule (per proposal's explainability requirement, §4.5.2).

**Note:** the knowledge base table (proposal Table 4.3) is currently literature-derived and explicitly flagged in the proposal as needing interview validation before submission. This PRD assumes the table will be populated by the team; engineering does not need to wait on validation to build the lookup mechanism itself.

### 6.4 Epic D — Two-Sided Matching (Forward)

| ID | Requirement | Priority |
|---|---|---|
| D-01 | System computes distance between farmer and candidate buyers using the Haversine formula | P0 |
| D-02 | Matching filters buyers by: commodity match, accepted condition/severity, radius | P0 |
| D-03 | Buyers are ranked by: relevance to condition match, then proximity | P0 |
| D-04 | Buyer's minimum volume requirement is respected — buyers below the offered volume threshold are excluded | P0 |
| D-05 | Farmer sees buyer's reputation score (Epic F) alongside each listing | P1 |
| D-06 | Farmer can contact buyer via WhatsApp deep link or in-app chat | P0 |

**Acceptance criteria:** Given a classified offer and at least one buyer within radius meeting condition criteria, the buyer appears in the ranked list. Given no buyers within radius, the system clearly states this rather than showing an empty list with no explanation.

**Explicitly NOT included:** any filtering or ranking based on shipping cost or net value after transport (see §3.2).

### 6.5 Epic E — Reverse Matching (Buyer-Initiated)

| ID | Requirement | Priority |
|---|---|---|
| E-01 | Buyer can post a demand listing: commodity, accepted condition(s)/severity ceiling, volume needed, radius, price range | P0 |
| E-02 | Every new farmer offer is checked against all active buyer demand listings | P0 |
| E-03 | On match, buyer receives a notification | P0 |
| E-04 | Demand listings expire after a configurable period or on manual close | P1 |

**Acceptance criteria:** A buyer demand posted before a matching farmer offer is submitted correctly triggers a notification when that offer appears (this validates the reverse-matching claim central to the proposal's "two-sided" positioning).

### 6.6 Epic F — Trust & Verification

| ID | Requirement | Priority |
|---|---|---|
| F-01 | Photos may come from the in-app camera **or** the device gallery (1–3, multi-select). Provenance and capture metadata are recorded per photo, and a listing's verification status is derived from what the metadata actually shows — never assumed | P0 |
| F-02 | System flags listings where photo geotag is inconsistent with farmer's registered location, for review | P1 |
| F-03 | Manually-classified (self-reported) listings are visually distinguished from CV-classified listings wherever shown to buyers | P0 |
| F-04 | Buyer can file a post-transaction mismatch report with comparison photo | P0 |
| F-05 | Mismatch reports affect farmer's displayed accuracy score | P0 |
| F-06 | Reputation is two-directional: buyers accumulate a reliability score too, including cancellation-after-agreement tracking | P0 |
| F-07 | Reputation score is visible to the counterparty before contact is initiated | P1 |

**F-01 revision note (was: camera-only).** The original requirement forbade
gallery upload so that the timestamp and coordinates on an offer were
guaranteed genuine. That was relaxed: farmers photograph harvest away from
signal, in bulk, and often before opening the app, and forcing a retake cost
more real listings than the guarantee was worth.

The guarantee is not faked to compensate. Camera photos carry device time and
coordinates; gallery photos carry whatever EXIF survived, and nothing is
substituted when it did not. `metadata_lengkap` goes false whenever any photo
lacks a timestamp or coordinates, the geotag check (F-02) simply has less to
work with, and both farmer and buyer see the weaker status. **The verification
claim now degrades with the evidence instead of being asserted.**

Consequence to be aware of when presenting this: a buyer can no longer read
"photo-verified" as proof the photo was taken at that farm today. It means the
photo carried consistent metadata — which a gallery photo can also do, and a
re-encoded or forwarded one cannot.

**Acceptance criteria:** A farmer with multiple confirmed mismatch reports shows a visibly lower accuracy indicator than one with none. A buyer with a cancellation history shows a visibly lower reliability indicator. Neither score is purely a star rating disconnected from verifiable events — both must derive from logged transaction/report events, not free-text reviews alone (this reflects the proposal's explicit rejection of review-only trust systems, §4.7.2).

### 6.7 Epic G — Community & Sharing

| ID | Requirement | Priority |
|---|---|---|
| G-01 | System generates a shareable card per listing: photo, verified condition, volume, general location (not precise), deep link back to app | P0 |
| G-02 | Card can be shared via native share sheet (WhatsApp, Facebook, etc.) | P0 |
| G-03 | Regional community board displays active listings/discussion for a general area | P1 |
| G-04 | Community board is a passive information/coordination surface — **no shipment-pooling logic is built on top of it** (see §3.2) | P0 (as a constraint) |

**Acceptance criteria:** A generated share card renders correctly when opened via WhatsApp preview (image + key facts visible without opening the link).

### 6.8 Epic H — Notifications

| ID | Requirement | Priority |
|---|---|---|
| H-01 | Push notification on reverse-match (Epic E) | P0 |
| H-02 | Listings are flagged "urgent" based on an estimated shelf-life window derived from commodity type + days-since-harvest | P1 |
| H-03 | Urgent listings trigger notifications to matching buyers faster/more prominently than standard listings | P2 |

**Note:** urgency flagging (H-02) is a date/shelf-life estimate lookup, not a logistics calculation — it stays in scope. It answers "how much time is left," not "what will it cost to move this."

### 6.9 Epic I — Impact Dashboard

| ID | Requirement | Priority |
|---|---|---|
| I-01 | Dashboard shows cumulative estimated value recovered, volume diverted from waste, number of successful connections | P1 |
| I-02 | Data is aggregated from the user's own transaction history | P1 |

---

## 7. Non-Functional Requirements

| Code | Requirement | Target |
|---|---|---|
| NF-01 | Classification response time | < 5 seconds on 4G |
| NF-02 | Core flow depth | Max 3 steps to first recommendation |
| NF-03 | Color accessibility | WCAG 2.1 AA contrast; status never conveyed by color alone (deuteranopia/protanopia safe) |
| NF-04 | Offline resilience | Photos queue locally and auto-upload on reconnect |
| NF-05 | Device compatibility | Runs on mid-to-low-end Android |
| NF-06 | Explainability | Every recommendation and every match ranking must be traceable to an explicit rule or computed value — no unexplained black-box ordering |

---

## 8. Data Model

Entities below are the proposal's original objects **with all transport/logistics-specific fields removed**.

### `PenawaranPetani` (Farmer Offer)

| Field | Type | Notes |
|---|---|---|
| `id_penawaran` | String | |
| `id_petani` | String | |
| `pemicu` | Enum | cacat_mutu / kelebihan_pasokan |
| `komoditas` | Enum | tomat / kentang / wortel / jagung / daun |
| `citra` | Array[Object] | URL, timestamp, capture coordinates |
| `jenis_kondisi` | Array[Enum] | K0–K6 |
| `tingkat_keparahan` | Enum | tidak_ada / ringan / sedang / berat |
| `skor_keyakinan` | Float | 0.0–1.0 |
| `metode_klasifikasi` | Enum | otomatis / manual_dilaporkan_sendiri |
| `volume` | Float | kg |
| `lama_sejak_panen` | Integer | days |
| `kondisi_penyimpanan` | Enum | terbuka / tertutup / berpendingin |
| `sisa_jendela_hari` | Integer | computed shelf-life estimate |
| `koordinat` | GeoPoint | |
| `status` | Enum | baru / dicocokkan / tersalurkan / kedaluwarsa |
| `waktu_dibuat` | Timestamp | |

*Removed from original: `status_konsolidasi`, `id_grup_konsolidasi`.*

### `PermintaanPembeli` (Buyer Demand)

| Field | Type | Notes |
|---|---|---|
| `id_permintaan` | String | |
| `id_pembeli` | String | |
| `jenis_usaha` | Enum | pengolah_pangan / peternak / produsen_kompos / lainnya |
| `komoditas_dicari` | Array[Enum] | |
| `kondisi_diterima` | Array[Enum] | |
| `keparahan_maksimal` | Enum | |
| `volume_minimum` | Float | kg |
| `volume_dibutuhkan` | Float | kg |
| `radius_maksimal` | Integer | km |
| `rentang_harga` | Object | min/max per kg |
| `koordinat` | GeoPoint | |
| `status` | Enum | aktif / terpenuhi / kedaluwarsa |

*Removed from original: `menanggung_ongkos`.*

### `Reputasi`

| Field | Type | Notes |
|---|---|---|
| `id_pengguna` | String | |
| `peran` | Enum | petani / pembeli |
| `jumlah_transaksi` | Integer | |
| `skor_rata_rata` | Float | 1.0–5.0 |
| `jumlah_laporan_ketidaksesuaian` | Integer | farmer-side |
| `jumlah_pembatalan_sepihak` | Integer | buyer-side |
| `tingkat_akurasi_deskripsi` | Float | proportion of transactions without mismatch report |

---

## 9. System Architecture

Service layers, **Logistics Service removed**:

1. **Presentation Layer** — React Native app (farmer + buyer). No web frontend — chosen for native Android performance, since the primary user base (farmers) is assumed to be predominantly Android.
2. **Service Layer:**
   - *Classification Service* — YOLO inference, returns condition label + confidence
   - *Recommendation Service* — rule engine lookup (commodity × condition → options)
   - *Matching Service* — Haversine distance + attribute matching, forward and reverse
   - *Trust Service* — reputation calculation, mismatch report handling, photo metadata check
   - *Notification Service* — reverse-match and urgency alerts
   - *Community Service* — shareable card generation, regional board
3. **Data Layer** — PostgreSQL. Tables: `pengguna`, `penawaran_petani`, `permintaan_pembeli`, `basis_pengetahuan_penyaluran`, `reputasi`, `laporan_ketidaksesuaian`, `riwayat_aktivitas`
4. **Model Layer** — hosted YOLO model serving inference requests

---

## 10. Key Flows

### 10.1 Forward Flow (Farmer-Initiated)

1. Farmer selects commodity + trigger (defect / oversupply)
2. Farmer captures photo(s) in-app
3. System runs classification → returns condition + confidence
4. If confidence low → manual fallback offered
5. Recommendation engine returns 2–3 options
6. Matching service finds buyers within radius meeting condition criteria
7. Farmer views ranked buyer list, contacts via WhatsApp or shares card to external groups
8. Post-transaction: both parties rate each other

### 10.2 Reverse Flow (Buyer-Initiated)

1. Buyer posts demand: commodity, condition, volume, radius, price range
2. System stores as active demand
3. New farmer offers are checked against all active demand
4. On match, buyer is notified
5. Buyer reviews offer (including farmer's verified condition and reputation), contacts farmer

---

## 11. Condition Taxonomy (unchanged from proposal, reference copy)

| Code | Condition | Trigger |
|---|---|---|
| K0 | No defect (mulus) | Oversupply |
| K1 | Shape/size defect | Defect |
| K2 | Bruising/physical damage | Defect |
| K3 | Partial rot | Defect |
| K4 | Overripe | Defect |
| K5 | Pest damage | Defect |
| K6 | Wilting/yellowing | Defect (leafy vegetables) |

---

## 12. Analytics & Instrumentation

| Event | Purpose |
|---|---|
| `classification_completed` | confidence distribution, model performance tracking |
| `manual_fallback_used` | frequency of low-confidence/manual path — signals model gaps |
| `recommendation_shown` | which rule-base entries fire most/least |
| `match_found` / `match_empty` | radius/supply-demand coverage gaps |
| `mismatch_report_filed` | trust system effectiveness |
| `card_shared` | community/external-channel usage |

---

## 13. Release Plan (mapped to proposal sprints, logistics sprint removed)

| Phase | Scope | Maps to Proposal Sprint |
|---|---|---|
| Phase 1 | Classification (Epic B) + Recommendation (Epic C) | S3 |
| Phase 2 | Forward + reverse matching, radius-only (Epic D, E) | S4 (logistics portion removed) |
| Phase 3 | Trust layer (Epic F) | S5 |
| Phase 4 | Community/sharing (Epic G) | S5 |
| Phase 5 | App integration, dashboard (Epic A, H, I) | S6 |
| Phase 6 | Testing, demo, submission | S7 |

---

## 14. Judge Feedback Traceability

| Judge feedback # | Addressed by |
|---|---|
| #1 (storage duration affects damage) | B-09, `sisa_jendela_hari` field |
| #2 (Waterfall needs sprint detail) | §13 phasing, maps to proposal Sprint table |
| #3 (not just grade classification) | B-05 includes K0 no-defect class; classification framed as label generation, not quality judgment |
| #4 (why CV, unclear feature mapping) | §6.2 acceptance criteria; every requirement traces to a stated reason in the proposal's justification table |
| #5 (need real evidence) | Persona pain points (§4) sourced from actual interview findings |
| #6 (is this a real problem) | Reverse matching (Epic E) directly targets the buyer-side supply-continuity gap cited in proposal §1.1.5 |
| #7 (UI 8 Golden Rules, accessibility) | NF-03; not re-derived here, inherits proposal §3.6 |
| #8 (process flow unclear) | §10 Key Flows |

---

## 15. Risks & Open Questions

| Risk/Question | Impact | Owner |
|---|---|---|
| Buyer-side knowledge base (Table 4.3 equivalent) is still literature-derived, not interview-validated | Recommendation quality may not reflect real buyer needs | `[ISI TIM]` |
| Reputation system has no data until real transactions occur — cold start | Trust features may look empty in demo | `[ISI TIM]` — consider seeding demo data |
| Community board scope (G-03) may be cut if timeline is tight — it's P1, not P0 | Feature completeness for demo | `[ISI TIM]` |
| **How to present the excluded logistics module to judges**, given it's framed as the primary differentiator in the proposal narrative | Judges may ask why the "key innovation" isn't in the working build | `[ISI TIM]` — see note below |

---

## 16. Glossary

- **Petani** — farmer, supply side
- **Pembeli / Mitra** — buyer, demand side (B2B: processors, livestock, compost producers)
- **Forward flow** — farmer-initiated listing
- **Reverse flow** — buyer-initiated demand posting
- **K0–K6** — condition taxonomy codes (§11)
