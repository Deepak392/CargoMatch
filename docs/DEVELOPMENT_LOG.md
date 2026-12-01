# CargoMatch — Development Log

Format: newest first. Each entry records what was done, decisions, test results (measured only), and next step.
Feature status vocabulary: Implemented · Partially implemented · Planned · Simulated · Requires real-world integration.

---

## 2026-12-01 — Dataset v2, Phase 4 evaluation, Phase 5 graph + retrieval (Claude)
- Student decisions: richer synthetic set; Claude labels relevance; Windows verification deferred (time).
- Dataset v2: PRV-S-0031..0090 (deterministic generator), v1 unchanged; 90 providers, 320 passages.
- Ranking evaluation with rubric labels (developer-applied, independent code; 0 disagreements with the engine; 8/8 spot-check): NDCG@3 B0 0.918, B1 0.951, HYBRID 0.992; P@3 0.900 for all. Caveats in PHASE_5_VERIFICATION.md §B.
- Phase 5: migration 0005 document_chunk (pgvector, HNSW); chunking; MiniLM embedder (model baked into the image); filtered semantic search; Neo4j full-rebuild projection with parity check; graph corroboration signal in HYBRID; `POST /api/v1/evidence/retrieve`; retrieval evaluation; index CLI and Celery task.
- Measured here: 191 passed / 7 skipped (opt-in); live 5 passed. Not run here: Neo4j writes, the real embedding model, the Docker build (blocked hosts). All are listed in PHASE_5_VERIFICATION.md §E.

---

## 2026-12-01 — Phase 4: recommendation engine (Claude)
- Eligibility with ELIGIBLE / UNCONFIRMED / EXCLUDED and reason codes; stale, unknown and conflicting evidence never establish eligibility; vehicle-level enclosure enforced (PRV-S-0001 excluded for enclosed requests).
- Weighted deterministic ranking `rank-v1` with B0 / B1 / HYBRID; graph factor reported unavailable until Phase 5 (HYBRID == B1 for now); no distances (coordinates null).
- Migration 0004 `recommendation_run`; `POST /api/v1/providers/recommendations`, `GET /api/v1/recommendations/{run_id}`.
- Ranking metrics and a blind labelling workflow; **no ranking-quality numbers yet** (need human judgments).
- Measured here: 175 passed / 3 skipped; live 3 passed; oracle agreement and 0 violations over 2,000 random shipments; determinism over 100 shuffles; p95 19 ms in-process (indicative).
- Found: the Phase 2 synthetic data gives ≤2 eligible providers per query, too thin for meaningful ranking evaluation. Decision needed (real data and/or richer synthetic set).
- Windows Docker acceptance of 3.1 and 4 pending.

---

## 2026-12-01 — Phase 3 verification and Phase 3.1 parser patch (Claude)
- Took over from the ChatGPT-built repository (handover + CargoMatch_Phase_3.zip). Verified Phase 3 on Linux with PostgreSQL 16/pgvector and Redis (no Docker/Neo4j): migrations, seed counts, 97 tests, live test, evaluate, audit and the live shipment API all behaved as documented.
- Found 7 parser defects, including the PRD headline query failing and a silently dropped handling requirement (see PHASE_3_VERIFICATION.md).
- Phase 3.1 (`rules-1.1`, app 0.3.1): compound nouns, number words, route and alias resolution, time phrases, sub-clause modality, no silent drops, structured 422/404. No schema change.
- Measured here: 137 passed / 2 skipped; live 2 passed; 50/50 templated and 26/26 hand-written fixtures (developer-written, not independent).
- Windows Docker acceptance pending (WINDOWS_PHASE_3_1.md). Next: Phase 4 (eligibility incl. vehicle-level enclosure, ranking), after acceptance.

---

## 2026-11-29 — Phase 0 repository package

- Confirmed greenfield development on Windows with VS Code; GitHub managed by student.
- Packaged existing planning documents unchanged except this log, original requirements and design reference, README, Git exclusions and VS Code extension recommendations.
- Proposed Python 3.12 and Node 22; runtime compatibility not tested.
- D-01 through D-08 remain proposals; academic approval and real provider collection remain pending. Local extraction and GitHub setup are student actions.
- No application code or runtime tests yet. Next: Phase 1 foundation.

---

## 2026-11-26 — Phase 0: Requirement analysis and planning

**Done**
- Read CargoMatch PRD v1.0 and CargoMatch SRS v2.0 in full (both in the project workspace). The SRS is present, so SRS rule 7 (proceed from the PRD only) does not apply.
- Repository inspection: **no existing code or repository.** Starting fresh (confirmed by student).
- Old VERIQO spec / Amazon Reviews'23 dataset: not used.
- Created: `REQUIREMENTS_TRACEABILITY.md`, `IMPLEMENTATION_ROADMAP.md`, `ARCHITECTURE.md`, `DATA_STRATEGY.md`, `TESTING_STRATEGY.md`, this log.

**Key decisions proposed (pending review)**
- Modular monolith; PostgreSQL canonical; Neo4j as a rebuildable projection; pgvector inside PostgreSQL; no extra services.
- Eligibility has three outcomes: ELIGIBLE / UNCONFIRMED / EXCLUDED (D-04).
- Deterministic graph signal `f_graph` (document corroboration) satisfies FR-REC-07 without LLM involvement (D-02).
- Evaluation strategies: B0 (capability count), B1 (weighted, no graph), HYBRID.
- API follows SRS paths plus additions (D-01).
- Request status union (D-03).

**Conflicts found** (detail in IMPLEMENTATION_ROADMAP §5): endpoint names, graph-in-ranking wording, request statuses, intent classification missing from prompt, Shipment/Quote graph nodes, Feedback entity, real-data availability, US-05 priority (PRD Must vs SRS Should).

**Tests:** none yet (no code).

**Feature status**
| Feature | Status |
|---|---|
| All MVP features | Planned |
| Live provider receipt of requests | Requires real-world integration (not in MVP; prototype status only) |
| Quotes / availability | Planned as display-only hook; no data |

**Blockers / inputs needed**
1. Decisions D-01 … D-08.
2. Where the code should live (local folder or GitHub repo).
3. Gemini API key (by Week 2).
4. Plan for real provider data collection in Week 1.

**Next:** Milestone 1 — Phase 1 foundation + Phase 2 reference data (IMPLEMENTATION_ROADMAP §3), after your review.

## Phase 1 — foundation package
Six-service Compose, API health and error contract, initial taxonomy migration, graph constraints, worker ping, UI shell and test scripts prepared. Runtime gate pending; see PHASE_1_VERIFICATION.md.

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## Phase 6 — GraphRAG explanations
LLM adapter (Gemini via google-genai, fake LLM for tests), versioned prompt `explain_v1`, bounded evidence package with E-ids, a rule-based validator and a deterministic fallback. Migration 0006 `explanation_record`; explain/compare API. Unit 221 passed; live 231 passed. Adversarial evaluation: 256/256 injected claims removed, 37/37 grounded kept. Real Gemini calls unverified here (network blocked); see PHASE_6_VERIFICATION.md. Next: Phase 7 frontend (recommendation + explanation panels), then re-implement optional Google sign-in.

## Phase 7 — Frontend and transport requests
Requester web app (9 routes) and transport requests (migration 0007, D-03 state machine, admin bearer token, masked contact details, evidence note required for acceptance/confirmation). Backend 225 unit / 238 live passed; frontend 20 vitest; build OK; Playwright journeys A/B/C plus error states: 4 passed against the live API. E2E caught and fixed a size-input bug; fallback explanation wording made readable. Not verified: Windows Docker build of the frontend, real Gemini text, Neo4j-backed ranking. Next: Phase 8 minimal admin, then optional Google sign-in.
