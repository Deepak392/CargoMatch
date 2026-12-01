# CargoMatch — Development Log

Format: newest first. Each entry records what was done, decisions, test results (measured only), and next step.
Feature status vocabulary: Implemented · Partially implemented · Planned · Simulated · Requires real-world integration.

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
