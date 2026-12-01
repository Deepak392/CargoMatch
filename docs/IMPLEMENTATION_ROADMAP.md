# CargoMatch — Implementation Roadmap

Status: **Proposed — awaiting review.** Calendar assumes ~4 weeks from 27 Nov 2026, one developer.

---

## 1. Reality check on the 4-week window

The full plan (Phases 0–10) is roughly 6–8 weeks of solo work. To finish in 4 weeks:
- Build **all SRS "Must" items** first; "Should" items get a minimal version or are deferred (listed in §4).
- Work on **real provider data collection in parallel**, from day 1. It is human work that I can't do for you, and it is the biggest schedule risk (R-01).
- Frontend starts in Week 2 against the real API contract (OpenAPI-generated types), not after the backend is finished.
- Each week ends with a working, demoable slice rather than a half-finished layer.

If the deadline slips to 6+ weeks, restore deferred Should items in this order: comparison explanation → admin UI → status history UI → evaluation dashboard.

---

## 2. Milestones and phases

| Week | Dates | Phases | Exit condition (demoable) | PRD milestone |
|---|---|---|---|---|
| 0 | 26–27 Nov | **0** Analysis & plan | These docs reviewed; D-01…D-08 decided | M1 (partial) |
| 1 | 28 Nov – 4 Dec | **1** Foundation, **2** Data foundation | `docker compose up` → all 6 services healthy; taxonomies, localities, synthetic providers + first real records imported and validated; `make check-data` passes | M1, M2 |
| 2 | 5 – 11 Dec | **3** Shipment processing, **4** Recommendation engine, start **7** (request page, results page) | Example query → parsed summary → editable → ranked list with factors and UNCONFIRMED list, through the real UI; B0 vs HYBRID metrics computed on the eval set (first numbers) | M3 |
| 3 | 12 – 18 Dec | **5** Graph + vectors, **6** GraphRAG + Gemini, continue **7** (provider detail, evidence, explanation panel) | Graph synced; f_graph live; evidence retrieval traceable; explanation with validated citations; LLM-down fallback demoed | M4, M5 |
| 4 | 19 – 25 Dec | **7** finish (compare, request, status), **8** minimal admin, **9** evaluation, **10** packaging | Full journey A/B/C; admin import + index refresh + status update; evaluation report with measured numbers; README + clean-machine smoke test | M6, M7 |
| buffer | 26 – 31 Dec | fixes, report writing, screenshots | — | — |

### Phase task lists

**Phase 1 — Foundation (Days 1–2)**
- Monorepo layout, `docker-compose.yml`, `.env.example`, `Makefile` (`up`, `down`, `test`, `migrate`, `seed`, `eval`)
- FastAPI app factory, config, JSON logging + correlation ID, error envelope, `/health` checking all deps
- SQLAlchemy + Alembic, first migration with `CREATE EXTENSION vector`
- Neo4j driver + constraint bootstrap; Celery app + `ping` task
- Next.js + TS + Tailwind skeleton, API client, layout and design tokens
- CI-like local `make test` (pytest + vitest)
- ✅ Verify: all containers healthy, `/health` all green, `ping` task round-trips

**Phase 2 — Data foundation (Days 2–5)**
- Reference YAML: cargo categories, capabilities, vehicle categories, zones, localities (with OSM-sourced coordinates)
- Pydantic `ProviderRecord` import schema; validation report (duplicates, missing, invalid, unknown codes)
- Ingestion: JSON → validate → upsert PG (idempotent) → job record
- Synthetic dataset (~30 providers, `PRV-S-*`) designed to cover edge cases
- Real dataset: as many providers as you can source responsibly (target 10–20, `PRV-R-*`)
- Data dictionary generated from models (FR-DP-05)
- ✅ Verify: re-import produces 0 changes; integrity checks pass

**Phase 3 — Shipment processing (Days 6–8)**
- Rule-based parser (cargo synonyms, quantity, localities incl. aliases/misspellings, date/time-window words, handling phrases, weight/dims/value regex)
- Optional Gemini extraction → merged → normaliser → validator (rules win on conflicts with explicit user form values)
- Out-of-scope detection (BR-10); missing/ambiguous → clarification questions; graph-based handling suggestions (stubbed until Phase 5)
- `POST /shipments/parse`, `POST /shipments`
- 50-query gold-parse set; parsing metrics script
- ✅ Verify: tests T-QU-*, parsing P/R measured for rules-only and rules+LLM

**Phase 4 — Recommendation engine (Days 8–11)**
- Eligibility with 3 outcomes + reason codes; factors; weighted score; tie-break; B0/B1/HYBRID strategies
- Versioned `ranking_config`; `recommendation_run` persistence; empty-state payload
- `POST /providers/recommendations`, `GET /providers`, `GET /providers/{id}`
- Relevance judgments (graded 0–2) for ~40 queries; ranking metrics script
- ✅ Verify: determinism test (100 repeated runs, identical output), hard-constraint property tests, first metrics

**Phase 5 — Graph + semantic retrieval (Days 12–14)**
- PG→Neo4j sync (MERGE), constraints, parity checks
- Chunking, embedding task, HNSW index, semantic search with filters
- `f_graph` factor wired in; `POST /evidence/retrieve`
- Retrieval qrels (~30 queries); Recall@K / MRR
- ✅ Verify: every graph node/vector row maps to a PG id; retrieval metrics recorded

**Phase 6 — GraphRAG + Gemini (Days 14–17)**
- Context builder with budgets; prompt files v1; Gemini adapter; fake adapter
- Validator; fallback template; `POST /graphrag/explain`; explanation_record
- Hallucination suite (fake LLM emits bad IDs, unsupported "insured", reorders)
- ✅ Verify: T-RAG-* pass; manual review of 10 real outputs

**Phase 7 — Frontend (Days 6–21, in parallel)**
- Landing → Ship (NL + form + summary/edit) → Results (ranked, factors, UNCONFIRMED, compare select) → Provider detail (facts, sources, unknowns, freshness) → Explanation panel (why, evidence chips, missing/conflict, follow-up) → Compare → Request → Confirmation/status
- ✅ Verify: Playwright smoke of journeys A, B, C against live API

**Phase 8 — Admin (Days 19–21, minimal)**
- Token login, provider list with status edit, import upload, index refresh + job status, request status transition with evidence note, latest evaluation runs table

**Phase 9 — Evaluation (Days 20–23)**
- Run all evaluation scripts on frozen dataset version; latency benchmark (p50/p95 per stage); explanation human review (20 cases, rubric)
- `docs/evaluation/EVALUATION_REPORT.md` with measured numbers only

**Phase 10 — Packaging (Days 23–25)**
- README, setup guide, architecture + ER diagrams, OpenAPI export, screenshots, demo script, limitations, future work
- Clean-clone test on a second machine or fresh Docker context

---

## 3. First implementation milestone (after your approval)

**Milestone 1 = Phase 1 complete + Phase 2 reference data** (target: 30 Nov)

Deliverables:
1. Repository skeleton exactly as ARCHITECTURE §3
2. `docker compose up` brings up 6 services; `/health` reports each dependency
3. Alembic migration 0001 (all reference + provider tables, pgvector extension)
4. Reference YAML (taxonomies, ~40 Chennai localities, ~6 zones) loaded and validated
5. Neo4j constraints created on startup; Celery ping task
6. Next.js shell with landing page and design tokens
7. Tests: health, config, migration up/down, reference-data validation
8. DEVELOPMENT_LOG entry with exact commands and results

Needs from you before/while I start: answers to D-01…D-08, a Gemini API key in `.env` (only needed by Phase 3/6), and where the code should live (a local folder I can write to, or a GitHub repo).

---

## 4. Scope cuts for the 4-week plan (proposed)

| Item | Priority | Plan |
|---|---|---|
| Comparison via LLM narrative (FR-RAG-04) | Should | Structured comparison table always; LLM comparison only if Week 3 finishes on time |
| Admin UI (FR-ADM-01/02, PR-11) | Should | Minimal screens; API complete |
| Status history (FR-BKG-05) | Should | Stored in DB; shown as a simple list |
| Quote / availability in ranking (FR-REC-05) | Should | Zero-weight hook; displayed "Not available in current data" |
| Feedback signals (FR-REC-06) | Should | Deferred; no legitimate data source expected |
| Requester auth (FR-AUTH-02) | Should | Deferred; no accounts (SRS default) |
| Evaluation dashboard (FR-EVAL-05) | Should | Admin table of evaluation runs only |
| HTTPS (NFR-SEC-04) | Must (deployed) | Local demo over HTTP; documented reverse-proxy note if deployed |

---

## 5. Requirement conflicts and decisions to confirm

| ID | Conflict / gap | Impact | Recommendation |
|---|---|---|---|
| D-01 | **Endpoint names.** Prompt: `POST /api/v1/recommendations`, `/api/v1/health`, `/graphrag/explain`. SRS: `/api/v1/providers/recommendations`, `/health`, `/evidence/retrieve`, no explain endpoint. | Docs/report must match the API. | Use SRS paths, add `/graphrag/explain`, `GET /providers`, `/providers/{id}`, `POST /shipments`, and serve health on both paths. Record as SRS change note. |
| D-02 | **Graph in ranking.** SRS FR-REC-07 (Must) requires graph-derived ranking signals; prompt says "don't integrate GraphRAG into ranking to look advanced". | Missing a Must vs. artificial complexity. | Not a real conflict: use a **deterministic graph signal** (`f_graph`, document corroboration), no LLM. Prove its value with the B1 vs HYBRID ablation; report honestly if it adds nothing. |
| D-03 | **Request statuses.** Prompt: Submitted / Under review / Provider accepted / Booking confirmed. SRS: Submitted / Provider Contact Pending / Accepted / Declined / Closed. | UI labels and state machine. | Union: SUBMITTED, UNDER_REVIEW (= Provider Contact Pending), PROVIDER_ACCEPTED, PROVIDER_DECLINED, BOOKING_CONFIRMED, CLOSED. Accept/confirm need admin + evidence note. |
| D-04 | **Unknown facts on hard constraints.** BR-02: unknown must not satisfy a hard constraint. With sparse real data, most real providers would disappear. | Empty results in demo. | Three outcomes (ELIGIBLE / UNCONFIRMED / EXCLUDED). UNCONFIRMED providers are shown unranked, in a separate labelled list ("verify directly"). They are never ranked as eligible. |
| D-05 | **Intent classification** (FR-QU-01, Must) is not in the prompt. | Missing Must. | Lightweight intent field in the parser (recommend / compare / clarify / request_status / out_of_scope). No chatbot. |
| D-06 | **Shipment & Quote nodes in Neo4j** (prompt) vs. "avoid unnecessary relationships". | Sync complexity. | Keep shipments and quotes in PG only; pass shipment needs as Cypher parameters. |
| D-07 | **Feedback entity** (SRS, "where available"). | Schema/graph scope. | Don't build until a legitimate source exists. |
| D-08 | **Real provider data.** I cannot establish real Chennai provider capabilities. Only you (manual research within site terms, or provider interviews with consent) can do that. | Evaluation validity, PRD honesty. | Synthetic set (`PRV-S-*`) drives development and controlled evaluation; real set (`PRV-R-*`) reported separately for coverage. **Need your decision on how much real data you can collect in Week 1.** |

Also noted: the PRD says "exact item categories require confirmation" and "verified-provider definition" is open. This plan uses the 5 categories in DATA_STRATEGY §2 and does not use "Verified" until you define a verification checklist.

---

## 6. Risks

| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R-01 | Too little real provider data | High | High | Parallel collection from day 1; synthetic set for development; report real coverage honestly |
| R-02 | 4-week schedule overrun | High | High | Must-first; §4 cuts; weekly demoable slices; buffer week |
| R-03 | Circular evaluation (labels derived from the same fields the ranker uses) | Med | High | Write the judgment rubric before tuning; label blind to scores; freeze weights before final eval; state limitation |
| R-04 | Gemini rate limits / cost / model changes | Med | Med | Bounded context, temp 0, cache by package hash, fake adapter in tests, fallback path |
| R-05 | Docker resource load (Neo4j + PG + model) on a student laptop | Med | Med | Neo4j heap ~512 MB; CPU-only MiniLM; document min 8 GB RAM |
| R-06 | PG ↔ Neo4j drift | Med | Med | PG canonical; full rebuild job; parity check test |
| R-07 | Locality coverage / misspellings ("Thiruvanmiyur", "OMR") | Med | Med | Alias lists; fuzzy match with ambiguity prompt instead of guessing |
| R-08 | Scraping or terms-of-service violations | Low | High | No automated scraping; manual transcription only where terms permit; record usage basis |
| R-09 | Overstated claims in UI | Med | High | Status badges everywhere; banned-term validator; copy review checklist |

---

## 7. Assumptions
- Academic prototype; local Docker demo is the target environment.
- Supervisor approval of SRS v2.0 / PRD v1.0 is pending; requirements may still change (change log in DEVELOPMENT_LOG).
- A Gemini API key will be available by Week 2.
- Developer machine: ≥ 8 GB RAM (16 GB recommended), Docker Desktop, Node 20, Python 3.11.
- No requester accounts; contact details are optional and minimised.

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## Phase 4 implementation update
Eligibility, factors and ranking implemented as specified in §7, with documented deviations: no distance (null coordinates; a base-zone proxy is used instead), graph factor unavailable until Phase 5 (HYBRID == B1, run marked degraded), and ranking config versioned in code (`rank-v1`). See PHASE_4_VERIFICATION.md.

## Phase 5 implementation update
Graph projection, graph signal, chunking/embeddings/pgvector search and the evidence API implemented (PHASE_5_VERIFICATION.md). Neo4j label names follow the Phase 1 bootstrap (CargoClass, Capability, ServiceArea) rather than §6's draft names; Chunk and EvidenceSource were added. Shipments stay out of the graph (D-06).
