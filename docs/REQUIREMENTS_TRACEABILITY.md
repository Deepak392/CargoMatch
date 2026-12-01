# CargoMatch — Requirements Traceability Matrix

Sources: SRS v2.0 (FR / NFR / BR IDs), PRD v1.0 (US / PR IDs). Status key: **Planned** · In progress · Implemented · Tested · Deferred.
Every requirement is currently **Planned**; no code exists. Module paths refer to ARCHITECTURE §3. Test IDs refer to TESTING_STRATEGY §2.

Abbreviations: BE = `backend/app/`, FE = `frontend/`.

---

## 1. Functional requirements (SRS §4)

### 1.1 UI and shipment request
| ID | Requirement | Pri | Backend | Frontend | DB entities | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-UI-01 | NL input + structured form | Must | `api/routes/shipments` | `features/shipment` (ShipInput, ShipForm) | shipment | T-UI-01, T-QU-02 | 3,7 | Implemented |
| FR-UI-02 | Pickup/delivery, date/window, cargo details | Must | `shipments/normalizer` | ShipForm, LocalityPicker | shipment, locality | T-UI-01, T-QU-03 | 3,7 | Implemented |
| FR-UI-03 | Ranked providers with available fields | Must | `recommendation/service` | `features/recommendations` | recommendation_run | T-UI-03, T-E2E-A | 7 | Implemented |
| FR-UI-04 | Distinguish provider facts / system factors / LLM text | Must | `graphrag/service` | ExplanationPanel, FactorList | explanation_record | T-UI-04 | 7 | Implemented |
| FR-UI-05 | Comparison and evidence views | Should | `providers/comparison`, `api/routes/evidence` | `features/comparison`, EvidenceDrawer | – | T-E2E-B | 7 | Implemented |
| FR-UI-06 | Loading / empty / validation / dependency / insufficient-evidence states | Must | `api/errors` | StateViews | – | T-UI-06, T-REC-13 | 7 | Implemented |
| FR-UI-07 | Label indicative/stale/unavailable/unverified quote & availability | Must | `providers/service` | DataStatusBadge | quote_availability | T-UI-07, T-REC-05 | 7 | Partial (data-status + staleness badges; no quote/availability data recorded yet) |

### 1.2 Query understanding
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-QU-01 | Intent classification (recommend, compare, clarify, status) | Must | `shipments/parser_rules`, `parser_llm` | ShipInput routing | shipment | T-QU-01 | 3 | Planned |
| FR-QU-02 | Extract cargo, fragility, value band, dims/weight, handling, locations, window | Must | `shipments/parser_*` | ShipmentSummary | shipment | T-QU-02 | 3 | Planned |
| FR-QU-03 | Normalise to structured representation | Must | `shipments/normalizer`, `schemas/shipment` | – | shipment | T-QU-03 | 3 | Planned |
| FR-QU-04 | Preserve user constraints for eligibility | Must | `shipments/service` → `recommendation/eligibility` | SummaryEditor | shipment | T-QU-04 | 3,4 | Planned |
| FR-QU-05 | Clarify ambiguous / missing info | Should | `shipments/validator` | ClarificationPrompt | – | T-QU-05 | 3 | Planned |
| FR-QU-06 | No inference of value, weight, dims, insurance, handling | Must | `shipments/validator` | Summary shows "Not provided" | – | T-QU-06 | 3 | Planned |

### 1.3 Data pipeline
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-DP-01 | Ingest curated providers, vehicles, areas, capabilities, quotes, docs | Must | `ingestion/*`, `workers/tasks` | Admin import | all provider tables | T-DP-01 | 2 | Planned |
| FR-DP-02 | Handle duplicate/missing/invalid/malformed | Must | `ingestion/validate` | Admin import report | ingestion_job | T-DP-02 | 2 | Planned |
| FR-DP-03 | Normalise names & taxonomies | Must | `ingestion/validate`, reference YAML | – | taxonomy tables | T-DP-03 | 2 | Planned |
| FR-DP-04 | Controlled subset selection | Must | `ingestion/loaders` (`--providers/--limit`) | – | – | T-DP-04 | 2 | Planned |
| FR-DP-05 | Data dictionary | Must | `scripts/gen_data_dictionary` | – | all | T-DP-05 | 2 | Planned |
| FR-DP-06 | Source + timestamp on every claim | Must | ORM constraints | ProviderDetail sources | data_source, fact tables | T-DP-06 | 2 | Planned |
| FR-DP-07 | Admin review before inclusion | Should | `record_status=pending_review` filter | Admin provider list | provider | T-DP-07 | 2,8 | Planned |

### 1.4 Matching and recommendation
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-REC-01 | Generate candidates | Must | `recommendation/service` | Results | provider* | T-REC-01 | 4 | Planned |
| FR-REC-02 | Hard constraints: capability, cargo, area | Must | `recommendation/eligibility` | UnconfirmedList, EmptyState | provider_capability, provider_cargo_support, provider_service_area | T-REC-02 | 4 | Planned |
| FR-REC-03 | Weighted capability + vehicle fit | Must | `recommendation/factors` | FactorList | vehicle, ranking_config | T-REC-03 | 4 | Planned |
| FR-REC-04 | Pickup/drop coverage + geographic fit | Must | `recommendation/factors` (f_geo) | FactorList | locality, zone | T-REC-04 | 4 | Planned |
| FR-REC-05 | Availability freshness + quotes when available | Should | zero-weight hook | "Not available in current data" | quote_availability | T-REC-05 | 4 | Planned (hook only) |
| FR-REC-06 | Validated feedback signals | Should | – | – | – | – | – | Deferred (no data, D-07) |
| FR-REC-07 | Graph-derived signals | Must | `graph/retrieval` → f_graph | FactorList | (Neo4j) | T-REC-07 | 5 | Planned |
| FR-REC-08 | Merge & dedupe candidates | Must | `recommendation/service` | – | – | T-REC-08 | 4 | Planned |
| FR-REC-09 | Deterministic ordering | Must | `recommendation/ranking` | – | recommendation_run, ranking_config | T-REC-09 | 4 | Planned |
| FR-REC-10 | Documented fallback when signals missing | Must | `recommendation/ranking` (renormalise, `degraded`) | DegradedNotice | recommendation_run | T-REC-10 | 4,5 | Planned |
| FR-REC-11 | Expose match factors / reason codes | Must | `schemas/recommendation` | FactorList | recommendation_run | T-REC-11 | 4 | Planned |
| FR-REC-12 | Evaluate vs ≥ 1 baseline | Must | `evaluation/ranking_metrics` (B0/B1/HYBRID) | Admin eval table | evaluation_run | T-REC-12 | 4,9 | Planned |

### 1.5 Knowledge graph
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-KG-01 | Entities/relations in Neo4j | Must | `graph/sync` | – | Neo4j | T-KG-01 | 5 | Planned |
| FR-KG-02 | Providers, vehicles, cargo, capabilities, areas, documents (+feedback if any) | Must | `graph/sync` | – | Neo4j | T-KG-02 | 5 | Planned |
| FR-KG-03 | Validate ids, no duplicates | Must | `graph/sync` (MERGE + constraints) | – | Neo4j | T-KG-03 | 5 | Planned |
| FR-KG-04 | Query capability/vehicle/cargo/area relations | Must | `graph/queries`, `graph/retrieval` | EvidenceDrawer | Neo4j | T-KG-04 | 5 | Planned |
| FR-KG-05 | Assess graph correctness | Should | `evaluation/graph_checks` | – | evaluation_run | T-KG-05 | 9 | Planned |

### 1.6 Semantic retrieval
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-VEC-01 | Embed descriptions & documents | Must | `retrieval/embeddings`, `workers/tasks` | – | document_chunk | T-VEC-01 | 5 | Planned |
| FR-VEC-02 | Store with ids + metadata in pgvector | Must | `retrieval/vector_store` | – | document_chunk | T-VEC-02 | 5 | Planned |
| FR-VEC-03 | Return relevant passages | Must | `retrieval/semantic` | EvidenceDrawer | document_chunk | T-VEC-03 | 5 | Planned |
| FR-VEC-04 | Filter by provider, doc type, cargo, metadata | Must | `retrieval/semantic` | – | document_chunk | T-VEC-04 | 5 | Planned |
| FR-VEC-05 | Preserve ids, text, provenance | Must | `retrieval/vector_store` | EvidenceChip | document_chunk, service_document, data_source | T-VEC-05 | 5 | Planned |
| FR-VEC-06 | Retrieval evaluation | Should | `evaluation/retrieval_metrics` | – | evaluation_run | T-VEC-06 | 5,9 | Planned |

### 1.7 GraphRAG / LLM
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-RAG-01 | Structured context from records + graph + passages | Must | `graphrag/context` | – | explanation_record | T-RAG-01 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-02 | Submit via provider abstraction | Must | `llm/base`, `llm/gemini` | – | – | T-RAG-02 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-03 | Explain each provider's match | Must | `graphrag/service` | ExplanationPanel | explanation_record | T-RAG-03 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-04 | NL comparison / summarisation | Should | `graphrag/service` (compare mode) | CompareExplain | explanation_record | T-RAG-04 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-05 | Prompt contract: claims from evidence | Must | `llm/prompts/explain_v1` | – | – | T-RAG-05 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-06 | Validate provider & source ids | Must | `graphrag/validator` | – | explanation_record | T-RAG-06 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-07 | Qualify/omit missing, stale, conflicting claims | Must | `graphrag/validator`, `graphrag/context` | MissingEvidence list | – | T-RAG-07 | 6 | Implemented (API; UI in Phase 7) |
| FR-RAG-08 | LLM cannot change ranking | Must | package boundary + validator | Rank from run only | recommendation_run | T-RAG-08, T-ARCH-01 | 6 | Implemented (API; UI in Phase 7) |

### 1.8 Request / booking intent
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-BKG-01 | Create request from selected provider | Must | `requests/service` | `features/requests` | shipment_request | T-BKG-01 | 7 | Implemented (table transport_request) |
| FR-BKG-02 | Store summary, provider, timestamp, status | Must | `requests/service` | Confirmation page | shipment_request | T-BKG-02 | 7 | Implemented |
| FR-BKG-03 | Bounded admin-updated statuses | Should | `requests/state_machine` | Admin request view | request_status_event | T-BKG-03 | 8 | Implemented (API; admin UI Phase 8) |
| FR-BKG-04 | Submitted ≠ confirmed booking | Must | state machine guards | Confirmation copy | shipment_request | T-BKG-04, T-E2E-C | 7 | Implemented |
| FR-BKG-05 | Status history | Should | `requests/service` | StatusTimeline | request_status_event | T-BKG-05 | 8 | Implemented (history JSON + StatusTimeline) |

### 1.9 Auth, persistence, admin
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-AUTH-01 | Admin ops restricted | Must | `core/security`, `api/deps` | Admin login | – | T-AUTH-01 | 1,8 | Planned |
| FR-AUTH-02 | Requester auth if profiles enabled | Should | – | – | – | – | – | Deferred (no accounts) |
| FR-DB-01 | Persist workflow records in PG | Must | `db/*`, Alembic | – | all | T-DB-01 | 1,2 | Planned |
| FR-DB-02 | Log errors/job metadata without secrets | Must | `core/logging` | – | ingestion_job | T-DB-02 | 1 | Planned |
| FR-ADM-01 | Trigger refresh/index jobs | Should | `api/routes/admin`, `workers/tasks` | Admin jobs | ingestion_job | T-ADM-01 | 8 | Planned |
| FR-ADM-02 | Mark provider active/inactive/pending/verified | Should | `api/routes/admin` | Admin provider edit | provider | T-ADM-02 | 8 | Planned |

### 1.10 Evaluation
| ID | Requirement | Pri | Backend | Frontend | DB | Test | Ph | Status |
|---|---|---|---|---|---|---|---|---|
| FR-EVAL-01 | Ranking metrics | Must | `evaluation/ranking_metrics` | – | evaluation_run | T-REC-12 | 4,9 | Planned |
| FR-EVAL-02 | Retrieval metrics | Must | `evaluation/retrieval_metrics` | – | evaluation_run | T-VEC-06 | 5,9 | Planned |
| FR-EVAL-03 | Explanation quality assessment | Must | `evaluation/explanation_eval` | – | evaluation_run | rubric review | 9 | Planned |
| FR-EVAL-04 | Measured vs target vs subjective separated | Must | report template | – | – | report review | 9 | Planned |
| FR-EVAL-05 | Evaluation summaries for admin | Should | `api/routes/admin` | Admin eval table | evaluation_run | T-ADM-01 | 8 | Planned (minimal) |

---

## 2. Non-functional requirements (SRS §7)

| ID | Requirement (short) | Pri | Implementation | Test | Ph | Status |
|---|---|---|---|---|---|---|
| NFR-PERF-01 | p95 ≤ 5 s (excl. slow LLM) — target | Should | stage timing, HNSW, caps | T-PERF-01 | 9 | Planned |
| NFR-PERF-02 | Ingestion/indexing async | Must | Celery tasks | T-ADM-01 | 1,5 | Planned |
| NFR-PERF-03 | Bounded results & context | Must | pagination, k, token budget | T-PERF-03 | 4,6 | Planned |
| NFR-PERF-04 | Record latency by stage | Must | `core/logging`, run.latency_ms | T-PERF-01 | 4 | Planned |
| NFR-REL-01 | Controlled error on dependency failure | Must | `api/errors`, health | T-REL-01 | 1 | Planned |
| NFR-REL-02 | Job state + bounded retries | Must | Celery `autoretry_for`, ingestion_job | T-REL-02 | 1,5 | Planned |
| NFR-REL-03 | No success shown when generation fails | Must | `graphrag/fallback` | T-RAG-09 | 6 | Planned |
| NFR-REL-04 | E2E smoke tests | Must | Playwright | T-E2E-A/B/C | 9 | Planned |
| NFR-SEC-01 | Secrets via env, not committed | Must | `.env.example`, `.gitignore` | T-SEC-01 | 1 | Planned |
| NFR-SEC-02 | Admin authN/authZ | Must | bearer token | T-AUTH-01 | 1 | Planned |
| NFR-SEC-03 | Parameterised queries | Must | SQLAlchemy, Cypher params | T-SEC-03 | 1–5 | Planned |
| NFR-SEC-04 | HTTPS when deployed | Must | deployment note (local = HTTP) | config review | 10 | Planned (deployed only) |
| NFR-SEC-05 | No secrets in logs | Must | log redaction filter | T-SEC-05 | 1 | Planned |
| NFR-SEC-06 | Contact data minimised | Must | response schemas | T-SEC-06 | 4,7 | Planned |
| NFR-AI-01 | Claims tied to evidence or qualified | Must | validator | T-RAG-06/07 | 6 | Planned |
| NFR-AI-02 | Cited ids belong to retrieved records | Must | validator | T-RAG-06 | 6 | Planned |
| NFR-AI-03 | Communicate missing/conflicting/stale | Must | context builder + UI | T-RAG-07 | 6 | Planned |
| NFR-AI-04 | LLM never source of truth | Must | facts only from PG/Neo4j | T-QU-06, T-RAG-08 | 3,6 | Planned |
| NFR-AI-05 | Measure citation correctness | Must | explanation eval | rubric review | 9 | Planned |
| NFR-AI-06 | No insured/certified/available claims without evidence | Must | banned-term rule | T-RAG-08 | 6 | Planned |
| NFR-AI-07 | Hard constraints before weights | Must | eligibility → ranking | T-REC-02 | 4 | Planned |
| NFR-USE-01 | Understandable without ML knowledge | Must | plain-language UI | usability check | 7 | Planned |
| NFR-USE-02 | Readable states | Must | StateViews | T-UI-06 | 7 | Planned |
| NFR-USE-03 | Responsive | Should | Tailwind breakpoints | manual + Playwright mobile viewport | 7 | Planned |
| NFR-USE-04 | Not colour-only | Should | text badges | T-USE-04 | 7 | Planned |
| NFR-MNT-01 | Separated modules | Must | package layout | T-ARCH-01 | 1 | Planned |
| NFR-MNT-02 | Document config/setup/transforms/eval | Must | docs/ | review | 10 | Planned |
| NFR-MNT-03 | LLM abstraction | Should | `llm/base` | T-RAG-02 | 6 | Planned |
| NFR-MNT-04 | Containerised | Must | Docker Compose | smoke | 1 | Planned |
| NFR-MNT-05 | Tests for core areas | Must | test suite | CI `make test` | all | Planned |
| NFR-SCL-01 | Subset processing, streamed | Must | per-file loader | T-DP-04 | 2 | Planned |
| NFR-SCL-02 | Record dataset size & resources | Should | evaluation_run.config | report | 9 | Planned |
| NFR-SCL-03 | Re-index without duplicates | Must | upsert/MERGE/hash | T-DP-08, T-KG-03 | 2,5 | Planned |
| NFR-OBS-01 | Logs with correlation ids | Must | middleware | T-DB-02 | 1 | Planned |
| NFR-OBS-02 | Reproducible eval outputs | Must | evaluation_run | report | 9 | Planned |
| NFR-OBS-03 | Ops logs separate from UI/eval | Should | separate stores | review | 1 | Planned |

---

## 3. Business rules (SRS §9)

| ID | Rule (short) | Enforced in | Test | Status |
|---|---|---|---|---|
| BR-01 | Engine ranks; LLM doesn't reorder | package boundary, validator | T-RAG-08, T-ARCH-01 | Planned |
| BR-02 | Unknown ≠ satisfies hard constraint | `eligibility` | T-REC-02 | Planned |
| BR-03 | No "suitable for X handling" without evidence | validator, UI copy | T-RAG-07 | Planned |
| BR-04 | Citations map to real records | validator | T-RAG-06 | Planned |
| BR-05 | LLM gets only needed context | context builder budget | T-RAG-01 | Planned |
| BR-06 | Qualify/decline unsupported claims | validator | T-RAG-07 | Planned |
| BR-07 | No fabricated quotes | quote table only; validator | T-REC-05, T-RAG-08 | Planned |
| BR-08 | Submitted ≠ booked | state machine | T-BKG-04 | Planned |
| BR-09 | Verification status visible | DataStatusBadge | T-UI-07 | Planned |
| BR-10 | Reject out-of-scope cargo | parser validator | T-QU-07 | Planned |

---

## 4. PRD → SRS mapping

| PRD | Maps to | Notes |
|---|---|---|
| US-01 / PR-01 | FR-UI-01, FR-QU-02 | |
| US-02 | FR-UI-02 | |
| US-03 | FR-QU-02, FR-REC-02 | |
| US-04 | FR-REC-03/04/11, FR-UI-03 | |
| US-05 | FR-UI-05, FR-VEC-05, FR-RAG-06 | PRD Must vs SRS FR-UI-05 Should → treat evidence view as **Must** (PRD prioritisation wins for UX) |
| US-06 / PR-09 | FR-UI-05, FR-RAG-04 | Should |
| US-07 / PR-10 | FR-BKG-01/02/04 | |
| US-08 / PR-11 | FR-ADM-01/02, FR-DP-07 | Should |
| US-09 / PR-12 | FR-REC-11/12, FR-EVAL-01..04 | |
| PR-02 | FR-QU-03/06 | |
| PR-03 | FR-REC-02, NFR-AI-07 | |
| PR-04 | FR-REC-09 | |
| PR-05 | FR-REC-07, FR-KG-04 | |
| PR-06 | FR-VEC-03/05 | |
| PR-07 | FR-RAG-03/05/06/07 | |
| PR-08 | FR-RAG-08, BR-01 | |

---

## 5. Coverage summary
- SRS Must requirements listed: **all**, each with a planned module and test ID.
- Deferred: FR-REC-06 (no feedback data), FR-AUTH-02 (no accounts). Both are **Should**.
- Hook only: FR-REC-05 (Should).
- Priority difference resolved: evidence inspection (US-05) raised to Must.

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## Phase 4 implementation update
Eligibility, factors and ranking implemented as specified in §7, with documented deviations: no distance (null coordinates; a base-zone proxy is used instead), graph factor unavailable until Phase 5 (HYBRID == B1, run marked degraded), and ranking config versioned in code (`rank-v1`). See PHASE_4_VERIFICATION.md.
Status after Phase 4 (measured in Claude's environment; Windows acceptance pending): FR-REC-01/02/03/04/08/09/10/11 implemented and tested; FR-REC-05/06 not scored (no data); FR-REC-07 hook only (Phase 5); FR-REC-12 baselines implemented, metrics pending human judgments; NFR-AI-07 tested (oracle, 0 violations); NFR-PERF-04 stage latency stored per run; T-ARCH-01 test added.

## Phase 5 implementation update
Graph projection, graph signal, chunking/embeddings/pgvector search and the evidence API implemented (PHASE_5_VERIFICATION.md). Neo4j label names follow the Phase 1 bootstrap (CargoClass, Capability, ServiceArea) rather than §6's draft names; Chunk and EvidenceSource were added. Shipments stay out of the graph (D-06).
Status after Phase 5 (Claude's environment; Neo4j and real-model runs pending on Windows): FR-KG-01..04 implemented (parity and signal tests written, run pending); FR-KG-05 parity check automated, labelled-sample assessment pending; FR-VEC-01..05 implemented and tested on pgvector; FR-VEC-06 evaluation implemented (real-model numbers pending); FR-REC-07 implemented (HYBRID graph factor); FR-REC-12 / FR-EVAL-01 measured with developer-applied labels (caveated); NFR-SCL-03 idempotent chunk sync and graph rebuild.
