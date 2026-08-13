# TERRA — Project Context

This document is context for whoever (human or AI agent) is building this codebase. It complements `PRD.md`, which is the feature-level source of truth. **This file explains the "why" and "how to structure things"; PRD.md explains the "what."** If the two ever conflict on what to build, PRD.md wins. If they conflict on how to structure the code, this file wins.

---

## What TERRA Is

TERRA is a two-sided marketplace platform being built for **GEMASTIK 2026**, an Indonesian national software competition (division: Pengembangan Perangkat Lunak). It connects farmers (`petani`) holding harvest that didn't sell — either due to cosmetic defects or due to last-minute buyer cancellations during oversupply periods — with B2B buyers (`pembeli`: food processors, livestock farms, compost producers) who need raw material and don't care about cosmetic appearance.

The core mechanic: a photo gets turned into a standardized condition label (via computer vision), and that label drives rule-based recommendations and two-sided matching (both farmer-initiated and buyer-initiated).

## Why This Document Exists

This is a fast-moving competition project. The proposal has already changed scope once mid-development (a logistics/transport-cost module was designed, written into the proposal as the primary differentiator, and then explicitly cut from the buildable scope because it wasn't feasible in the timeline — see "Explicit Non-Goals" below). Assume more of this will happen. Code should be structured so that kind of change is cheap, not painful.

## Team & Division of Labor

- Backend/core logic: this codebase.
- Frontend (real, production): React Native, built separately by a teammate. **Not part of this task.** This is a mobile-only product — there is no web app and no web version of any part of the product.
- Model training (YOLO): separate track, happening in parallel. This codebase should assume a trained model does not exist yet.

## Timeline Context

This is being built under competition deadline pressure. Prioritize:
1. A working end-to-end flow over a complete one.
2. Modularity over completeness — it's fine for a piece to be a stub, it's not fine for a stub to be hidden or hard to find and replace.
3. Clarity for teammates picking this up mid-build over cleverness.

---

## Tech Stack Decisions (already made — don't relitigate these)

| Layer | Choice | Why |
|---|---|---|
| Mobile app (production) | **React Native** | Native performance on Android specifically — the primary user base (farmers) is assumed predominantly Android, and native rendering matters more than cross-platform convenience here. |
| Backend | **Python + FastAPI** | The CV work (Ultralytics YOLO) will be Python regardless, so the team is in one language. FastAPI's auto-generated OpenAPI/Swagger docs (`/docs`) double as both a live API contract for the React Native teammate and the de facto test interface — see "No Web Frontend" below. |
| Database | **PostgreSQL via Neon** | Production choice, used from the start — not a placeholder/dev-only database. Neon specifically because it's serverless-friendly (pooled connections built in) and pairs natively with Vercel. |
| Hosting | **Vercel** (serverless functions for the FastAPI backend) | API-only hosting — no web pages are served. Because Vercel functions are stateless/short-lived, database connections need pooling (see "Serverless + Postgres" below) rather than a long-lived connection pool assumption. |
| CV model | **Ultralytics YOLO** | Not yet trained. Must be integrated behind a placeholder with a locked interface (see below). |

### No Web Frontend

There is no web app, landing page, or web-based admin panel anywhere in this product. Do not build one, including as "throwaway test scaffolding" — that instinct doesn't apply here. For exercising API flows during development, use FastAPI's automatically generated Swagger UI at `/docs`, which requires zero additional build work. If manual multi-step flow testing is needed beyond what Swagger UI conveniently supports, prefer a script (e.g., a Python `httpx` test script or a Postman/Insomnia collection) over building any kind of browser UI.

### Serverless + Postgres

Because the backend deploys as Vercel serverless functions, avoid patterns that assume a long-lived process holding a connection pool open (e.g., a naive SQLAlchemy engine created once at import time with a large pool). Each function invocation may be a cold start.

**Decision: use Neon** as the Postgres provider (either standalone, or via Vercel's native "Vercel Postgres" integration, which is Neon under the hood — functionally the same database). Use Neon's **pooled connection string** (the `-pooler` endpoint), not the direct connection string, since that's what makes it safe for many short-lived serverless invocations to hit the database concurrently without exhausting connections. Keep per-request connection lifecycles short regardless.

## What "Placeholder" Means Here

Be precise about this — it's a common source of confusion in agentic builds:

- **The interface/contract is real and final.** Function signatures, input/output shapes, API request/response schemas — these should match what the PRD specifies for the real feature, because other modules (and the React Native app) will be built against them.
- **The implementation is fake.** It returns plausible mock data (not empty/null, not an error) so downstream flows can be tested end-to-end.
- **The gap is documented, not hidden.** A `TODO` comment at the placeholder site should say exactly what real thing replaces it and what that integration will need (e.g., "replace with `model.predict(image)` call once `/models/terra_yolo.pt` exists; must return the same `ClassificationResult` shape").
- A placeholder should never silently degrade a feature into "always returns the same thing with no variance" in a way that would make a demo look broken — vary the mock output plausibly.

## Modularity Philosophy

Every feature area from the PRD (classification, recommendation, matching, trust, notifications, community, onboarding, dashboard) should be its own self-contained module: router → service → repository, with a clear interface at each seam. Prefer dependency injection / interface-based design over tight coupling between modules.

**Concrete test**: it should be possible to delete any one module's folder and reimplement it from scratch without touching unrelated modules' code. If implementing a feature requires reaching into another module's internals rather than calling its public interface, that's a signal to refactor.

This matters more than usual here because scope has already shifted once (see below) and will likely shift again as the proposal gets revised against judge feedback.

## Naming Convention

**Keep PRD/proposal field and entity names in Indonesian, exactly as written there** (e.g., `PenawaranPetani`, `PermintaanPembeli`, `pemicu`, `jenis_kondisi`, `tingkat_keparahan`) rather than translating to English in code. The team's working documents (proposal, PRD, judge feedback) are in Indonesian — translating introduces a mapping the team has to hold in their heads and a place for drift to creep in between docs and code. Code structure/control-flow (function names, class scaffolding, comments) can be in English as normal; it's specifically the domain entity/field names that should mirror the PRD.

## Domain Quick Reference

**Condition taxonomy** (`jenis_kondisi`): K0 (no defect — oversupply case), K1 (shape/size defect), K2 (bruising), K3 (partial rot), K4 (overripe), K5 (pest damage), K6 (wilting — leafy vegetables only).

**Two triggers** (`pemicu`): `cacat_mutu` (cosmetic/quality defect) vs `kelebihan_pasokan` (oversupply / buyer cancellation — produce is often fine, there's just no buyer).

**Priority commodities**: tomat, kentang, wortel, jagung. Sayuran daun (leafy greens) supported only for the oversupply scenario, not defect — see PRD §3.2 for why (leafy greens spoil in 3–4 days, too tight a window for the defect-sorting path).

Full detail is in PRD.md §11 and the proposal document — don't guess beyond what's summarized here if something's ambiguous, ask.

---

## Explicit Non-Goals (do not implement, even if it seems natural to add)

- **Transport/logistics cost calculation, net-value-after-shipping gating, or multi-farmer shipment consolidation.** This was designed and written into the proposal as a planned feature, then explicitly cut from buildable scope — it requires real tariff data the team doesn't have, and is high implementation risk for the timeline. If you find yourself wanting to add distance-based *cost* logic (as opposed to plain distance-based *filtering*, which is in scope), stop — that's the excluded feature.
- **Any web frontend**, including throwaway/test versions. Use FastAPI's `/docs` instead — see "No Web Frontend" above.
- Payment processing or escrow.
- Live courier/logistics API integration (e.g., Lalamove-style booking).
- Production-grade authentication — basic auth or session tokens are sufficient for MVP; this is not a security-hardening exercise right now.

## Operational Notes (contributor-facing — deliberately not in README.md)

`README.md` is judge-facing for the GEMASTIK submission. Deployment caveats,
in-progress work and environment quirks belong here instead, so the README
stays a description of the system rather than a punch list that goes stale.

- **`vercel.json` declares no `includeFiles`.** It currently sets only
  `functions."api/index.py".maxDuration`. The rule base, shelf-life table and
  OSM venue directory are all read from disk at runtime, so nothing guarantees
  `config/*.yaml` reaches the deployment bundle. Verify against the deployed
  instance (`GET /basis-aturan` should return the rules) before a demo depends
  on it.
- **`GET /api/info` is unreachable in production.** The path is hardcoded in
  `main.py`, and `api/index.py` also sets `root_path = "/api"`, so on Vercel it
  would need `/api/api/info`. Harmless — nothing depends on it — but it is dead
  in the deployed build.
- **No committed test suite.** Verification has been done with one-off scripts.
  `pencocok.py`, `reputasi.py`, `jendela_simpan.py` and `rules.py` are pure
  functions with no I/O and are the obvious first targets if the team wants
  regression protection before submission.
- **`.env.production` is not in `.gitignore`** (only `.env` and `.env.local`
  are). It currently holds real Supabase credentials locally. Add it before any
  commit that could sweep it in.
- **The deployed database is Supabase, not Neon.** The provider is a pure
  config choice and no code knows the difference, but the tech-stack tables in
  the project documents still say Neon.

## Known Open Gaps (flagged, not blockers)

- The recommendation engine's rule base (commodity × condition → disposal option) is currently populated from literature research, not validated buyer interviews. Treat it as provisional, editable data (a config file, not hardcoded logic) — it will be edited by non-engineers on the team.
- The trust/reputation system will show no signal until real transactions accumulate. Seed data should include a few pre-populated transaction histories so this doesn't look broken in a demo.
- Buyer-side data is entirely seeded/mocked for now per the proposal's own disclosed limitations — this is expected, not a bug to fix.
