# CargoMatch — Testing Strategy

Status: **Proposed.** No tests exist yet.

---

## 1. Levels and tools

| Level | Tool | Scope | Runs |
|---|---|---|---|
| Unit | pytest (+ hypothesis for property tests) | parser, normaliser, eligibility, factors, ranking, chunking, validator, state machine | every change, < 30 s |
| Integration | pytest + Docker Compose test profile (real Postgres/pgvector, Neo4j, Redis) | migrations, ingestion, graph sync, vector search, Celery tasks | `make test-int` |
| API | pytest + httpx `AsyncClient` | every endpoint: success, validation, auth, error envelope, dependency failure | `make test-api` |
| Frontend | Vitest + React Testing Library | components: summary editor, status badges, evidence chips, empty/error states | `make test-fe` |
| E2E smoke | Playwright | Journeys A, B, C against the running stack (NFR-REL-04) | before demo |
| Evaluation | `python -m app.evaluation.runner` | parsing, eligibility, ranking, retrieval, graph, explanation, latency | Phases 4–9 |
| Architecture | import-linter | `recommendation/` cannot import `llm/` or `graphrag/` | every change |

LLM calls in automated tests use `FakeLLMClient` (scripted). Live Gemini is used only in the explanation evaluation and one opt-in smoke test (`-m live_llm`).

---

## 2. Test catalogue (IDs used in REQUIREMENTS_TRACEABILITY.md)

### Shipment / query understanding — `tests/unit/shipments/`, `tests/api/test_shipments.py`
| ID | Test |
|---|---|
| T-QU-01 | Intent classification on labelled examples (recommend / compare / clarify / status / out_of_scope) |
| T-QU-02 | Extraction of each field from the example query ("two computer servers from Taramani to Guindy tomorrow morning…") |
| T-QU-03 | Normalisation: synonyms → codes; locality aliases; "tomorrow morning" → date + MORNING in Asia/Kolkata |
| T-QU-04 | Confirmed user values preserved through to the eligibility input |
| T-QU-05 | Missing pickup/delivery → `missing_required`; ambiguous locality → clarification question |
| T-QU-06 | No inference: text without weight/dims/value/handling → those fields stay `None`; LLM output adding them is rejected |
| T-QU-07 | Out-of-scope cargo (hazardous, biomedical, household) → `out_of_scope` with no recommendation |
| T-QU-08 | Pydantic rejects contradictions (quantity 0, negative weight, pickup == delivery with a flag) |

### Data pipeline — `tests/integration/ingestion/`
| ID | Test |
|---|---|
| T-DP-01 | Import synthetic + sample real fixtures → expected row counts |
| T-DP-02 | Duplicate names, missing required fields, unknown codes, malformed JSON → rejected with report |
| T-DP-03 | Taxonomy normalisation of vehicle/cargo/capability/locality values |
| T-DP-04 | Subset import (`--providers`, `--limit`) |
| T-DP-05 | Data dictionary generated and lists every column |
| T-DP-06 | Every fact row has `source_id` + `data_status` (+ `observed_at` where applicable) |
| T-DP-07 | Provider `pending_review` excluded from recommendations until set `active` |
| T-DP-08 | Re-import is idempotent (0 inserts, 0 updates) |

### Recommendation — `tests/unit/recommendation/`
| ID | Test |
|---|---|
| T-REC-01 | Candidates returned for a valid shipment |
| T-REC-02 | Hard constraints: explicit `no` → EXCLUDED; unknown/stale → UNCONFIRMED, never ELIGIBLE (property test over random providers) |
| T-REC-03 | `f_cap`, `f_veh` values match hand-computed fixtures |
| T-REC-04 | `f_geo`: locality vs zone coverage; distance; unknown base → 0 |
| T-REC-05 | Quote/availability hook has zero weight and is not displayed as live |
| T-REC-07 | `f_graph` from Neo4j fixture; changes order only where corroboration differs |
| T-REC-08 | No duplicate providers in output |
| T-REC-09 | Determinism: 100 runs × shuffled input order → identical output; tie-break by provider_id |
| T-REC-10 | Fallback: Neo4j down → `degraded:["graph"]`, weights renormalised, still 200 |
| T-REC-11 | Every result has factors, contributions, reason codes, fact refs |
| T-REC-12 | B0, B1, HYBRID all run on the same eval set and produce a metrics record |
| T-REC-13 | Empty state: all EXCLUDED → 200 with counts by reason code |

### Knowledge graph — `tests/integration/graph/`
| ID | Test |
|---|---|
| T-KG-01 | Sync creates expected nodes/relationships for fixtures |
| T-KG-02 | All node labels and relationship types in ARCHITECTURE §6 are present; no unlisted types |
| T-KG-03 | Re-sync is idempotent; uniqueness constraints hold; parity with PG ids |
| T-KG-04 | Evidence-subgraph query returns only shipment-relevant facts, with sources |
| T-KG-05 | Graph quality check script on a labelled sample (precision of edges) |

### Semantic retrieval — `tests/integration/retrieval/`
| ID | Test |
|---|---|
| T-VEC-01 | Embeddings generated (dim 384, model name recorded) |
| T-VEC-02 | Rows stored with source/provider metadata; unchanged hash is skipped |
| T-VEC-03 | Query about shock protection ranks the tagged chunk in the top-k |
| T-VEC-04 | Filters by provider_id, document_type, cargo honoured |
| T-VEC-05 | Each hit traces to document → source |
| T-VEC-06 | Retrieval metrics computed on qrels |

### GraphRAG / LLM — `tests/unit/graphrag/` (FakeLLM)
| ID | Test |
|---|---|
| T-RAG-01 | Context builder output: only requested providers, budget respected, stale flags set, conflicts detected |
| T-RAG-02 | Adapter interface: Gemini and Fake both satisfy `LLMClient`; timeout and retry behaviour |
| T-RAG-03 | Grounded explanation for a well-documented provider: every claim cites valid evidence |
| T-RAG-04 | Comparison of 2 providers: claims attributed to the right provider |
| T-RAG-05 | Prompt file contains the grounding rules; prompt version recorded |
| T-RAG-06 | Fabricated evidence_id / provider_id / cross-provider citation → removed or qualified; status `partially_grounded` |
| T-RAG-07 | Missing evidence → "not documented" message; stale → labelled; conflict → both sources shown |
| T-RAG-08 | LLM output that reorders or says "best/cheapest/insured" without evidence → flagged; ranking untouched |
| T-RAG-09 | LLM timeout / 5xx / invalid JSON → fallback template, status `fallback`, no fabricated text |

### Requests — `tests/unit/requests/`, `tests/api/test_requests.py`
| ID | Test |
|---|---|
| T-BKG-01 | Create request from a run + provider → 201, id `REQ-…` |
| T-BKG-02 | Stored fields: shipment, provider, timestamps, status SUBMITTED |
| T-BKG-03 | Allowed transitions only; invalid → 409 |
| T-BKG-04 | PROVIDER_ACCEPTED / BOOKING_CONFIRMED require admin + evidence note; API/UI text never says "booked" before that |
| T-BKG-05 | Status history recorded in order |

### Security, admin, persistence
| ID | Test |
|---|---|
| T-AUTH-01 | Admin endpoints: no token 401, wrong token 403, right token 2xx |
| T-DB-01 | Migrations up/down on empty DB; core records persisted |
| T-DB-02 / T-SEC-05 | Log capture contains no API key, admin token, or requester contact |
| T-ADM-01 | Import and refresh queue jobs; job status visible |
| T-ADM-02 | Provider status change affects recommendation eligibility |
| T-SEC-01 | Repo scan (gitleaks or a simple regex) finds no secrets; `.env` git-ignored |
| T-SEC-03 | SQL/Cypher built only with parameters (static check + injection-string test) |
| T-SEC-06 | Provider contact hidden from list endpoints; requester contact never returned publicly |

### Reliability, performance, UI
| ID | Test |
|---|---|
| T-REL-01 | Postgres / Neo4j / Redis / Gemini down → controlled 503 envelope or degraded result |
| T-REL-02 | Celery task retries transient error up to the limit, then marks job failed |
| T-PERF-01 | Latency benchmark: 200 recommendation calls → p50/p95 per stage (report, not pass/fail) |
| T-PERF-03 | Result and evidence caps enforced (pagination, k, token budget) |
| T-UI-01…07 | Vitest: NL + form input, summary edit, results list with labels, AI vs factor labelling, loading/empty/error/insufficient-evidence states, stale/unverified badges |
| T-USE-04 | Status badges have text, not colour alone (RTL + axe check) |
| T-E2E-A/B/C | Playwright journeys A (find), B (inspect evidence), C (submit request + "not a booking" text) |
| T-ARCH-01 | import-linter contract |

---

## 3. Evaluation methodology (Phase 9)

All runs record `dataset_version`, `ranking_config_version`, `prompt_version`, `model_id`, git commit, and machine spec in `evaluation_run`.

| Area | Metrics | Data |
|---|---|---|
| Parsing | field-level precision/recall/F1, exact-match per field, missing-field detection rate, invalid-extraction rate; rules vs rules+LLM | 50 gold parses |
| Eligibility | false exclusions, false inclusions, hard-constraint violations in ranked output (must be 0) | 60 cases |
| Ranking | P@3, R@5, NDCG@5, MRR, HitRate@3 for B0 / B1 / HYBRID; paired bootstrap 95% CI | 40 queries, graded judgments |
| Retrieval | Recall@5, MRR, evidence coverage (share of required capabilities with ≥ 1 retrieved passage) | 30 qrels |
| Graph | node/edge correctness on a 50-edge manual sample, referential parity (must be 100%), f_graph ablation effect | sync + sample |
| Explanation | factual correctness, citation correctness, unsupported-claim rate, missing/stale/conflict handling (human rubric 0–2); automatic citation-validity rate | 20 cases |
| Performance | p50/p95 end-to-end and per stage; LLM latency reported separately; dataset size and hardware | benchmark script |

Rules: report only measured numbers; the 5 s p95 is a target, not a result; synthetic and real subsets are reported separately; limitations are listed.

---

## 4. Definition of done (per feature)
Code + type hints · unit tests · API test if exposed · traceability row updated · DEVELOPMENT_LOG entry · `make test` green · no new lint errors.

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.
