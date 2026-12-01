# CargoMatch — Architecture (Phase 0 proposal)

Status: **Proposed — awaiting review.** Nothing below is implemented yet.
Baseline documents: CargoMatch SRS v2.0 (technical authority), CargoMatch PRD v1.0 (product/MVP authority).

---

## 1. Architectural style

**Modular monolith.** One FastAPI application with strict internal module boundaries, one Celery worker image (same codebase), one Next.js frontend. No microservices.

Why: one developer, ~4 weeks, academic demo. A monolith keeps one deployment unit, one test suite, one config, while module boundaries still satisfy NFR-MNT-01 (separable frontend / backend / pipeline / matching / retrieval / LLM adapter).

### Core guardrail (BR-01, FR-RAG-08, NFR-AI-07)

```
Shipment ──► Eligibility (hard rules) ──► Ranking (deterministic) ──► RankedResult  ◄── authoritative, LLM-free
                                                    │
                                                    ▼ (read-only copy)
                         Graph + Vector retrieval ──► Evidence package ──► LLM ──► Validator ──► Explanation
```
The explanation path receives the ranked list **read-only**. Nothing in `graphrag/` or `llm/` can import from or write to `recommendation/`. Enforced by an import-linter test (T-ARCH-01).

---

## 2. Runtime components (Docker Compose)

| Service | Image | Purpose | Port (local) |
|---|---|---|---|
| `frontend` | node:20 + Next.js | UI | 3000 |
| `api` | python:3.11 + FastAPI/uvicorn | REST API `/api/v1` | 8000 |
| `worker` | same as api, `celery worker` | ingestion, embedding, graph sync, index refresh | – |
| `postgres` | `pgvector/pgvector:pg16` | canonical DB + vectors | 5432 |
| `neo4j` | `neo4j:5-community` | Knowledge Graph | 7474 / 7687 |
| `redis` | `redis:7` | Celery broker + result backend | 6379 |

No other services (SRS App. C: "No new infrastructure service is introduced").

```mermaid
flowchart LR
  U[Browser] --> FE[Next.js frontend]
  FE -->|JSON /api/v1| API[FastAPI api]
  API --> PG[(PostgreSQL + pgvector)]
  API --> NEO[(Neo4j)]
  API --> GEM[Gemini API via LLM adapter]
  API -->|enqueue| R[(Redis)]
  W[Celery worker] --> R
  W --> PG
  W --> NEO
```

---

## 3. Backend module layout

```
backend/
  app/
    main.py                     # app factory, routers, middleware, exception handlers
    api/
      deps.py                   # DB sessions, admin auth dependency
      errors.py                 # error envelope + handlers
      routes/
        health.py  shipments.py  providers.py  recommendations.py
        comparisons.py  evidence.py  graphrag.py  requests.py  admin.py
    core/
      config.py                 # pydantic-settings; all env vars
      logging.py                # JSON logs, correlation-id middleware
      security.py               # admin token check (constant-time)
      timeutil.py               # Asia/Kolkata clock, time-window resolution
    db/
      base.py  session.py
      models/                   # SQLAlchemy ORM (one file per aggregate)
        provider.py vehicle.py taxonomy.py geography.py document.py
        shipment.py request.py quote.py runs.py jobs.py source.py
    migrations/                 # Alembic
    schemas/                    # Pydantic API + domain models
      shipment.py provider.py recommendation.py evidence.py
      explanation.py request.py common.py
    shipments/
      parser_rules.py           # deterministic extractor (no LLM)
      parser_llm.py             # Gemini structured extraction (optional path)
      normalizer.py             # synonyms → taxonomy codes, locality resolution
      validator.py              # missing/ambiguous/out-of-scope detection
      service.py
    recommendation/             # NO LLM IMPORTS ALLOWED
      eligibility.py            # hard constraints → ELIGIBLE / UNCONFIRMED / EXCLUDED
      factors.py                # f_cap, f_veh, f_geo, f_cargo, f_graph
      ranking.py                # weighted score, tie-break, baselines B0/B1
      config.py                 # versioned ranking config loader
      service.py
    providers/
      service.py  comparison.py
    graph/
      client.py                 # neo4j driver, timeouts
      queries.py                # all Cypher, parameterised, named
      sync.py                   # PG → Neo4j idempotent MERGE
      retrieval.py              # evidence subgraph + graph signal
    retrieval/
      embeddings.py             # SentenceTransformer singleton
      chunking.py
      vector_store.py           # pgvector SQL
      semantic.py               # query → filtered top-k chunks
    graphrag/
      context_builder.py        # bounded EvidencePackage
      explanation_service.py
      validator.py              # citation / provider-id / banned-claim checks
      fallback.py               # template explanation when LLM unavailable
    llm/
      base.py                   # LLMClient protocol
      gemini.py                 # Gemini adapter
      fake.py                   # scripted client for tests
      prompts/                  # versioned prompt templates (.md / .j2)
    requests/
      service.py  state_machine.py
    ingestion/
      loaders.py  validate.py  upsert.py
    workers/
      celery_app.py  tasks.py
    evaluation/
      ranking_metrics.py retrieval_metrics.py parsing_metrics.py
      explanation_eval.py runner.py
  tests/  (unit/ integration/ api/ eval/)
  pyproject.toml
frontend/
  app/            # Next.js App Router routes
    page.tsx                    # landing
    ship/page.tsx               # request (NL + form + summary)
    results/[runId]/page.tsx
    providers/[providerId]/page.tsx
    compare/page.tsx
    requests/[requestId]/page.tsx
    admin/(...)
  features/  shipment/ recommendations/ providers/ comparison/ explanation/ requests/ admin/
  components/ui/                # buttons, badges (DataStatusBadge, EvidenceChip)
  lib/api/                      # typed client generated from OpenAPI
  types/
  tests/ (vitest) e2e/ (playwright)
data/
  reference/      # taxonomies, localities, zones (YAML)
  raw/            # source captures (not committed if licence forbids)
  processed/      # validated provider records (JSON)
  synthetic/      # SYN providers, clearly separate
  evaluation/     # queries, gold parses, relevance judgments, qrels
docs/  (these files + api/, decisions/ ADRs, evaluation/)
docker-compose.yml  .env.example  Makefile
```
Changes vs. the master prompt's suggested tree: domain-oriented packages (`shipments/`, `recommendation/`) instead of a flat `services/` folder, so the "no LLM in ranking" rule can be enforced at package level; `llm/fake.py` added for deterministic tests.

---

## 4. Domain models (Pydantic, abridged)

```python
class Tri(str, Enum):           # tri-state used everywhere a fact may be unknown
    YES = "yes"; NO = "no"; UNKNOWN = "unknown"

class DataStatus(str, Enum):
    SOURCE_LISTED = "source_listed"; PROVIDER_SUPPLIED = "provider_supplied"
    VERIFIED = "verified"; SYNTHETIC = "synthetic"; STALE = "stale"

class FieldOrigin(str, Enum):   # where a parsed value came from
    USER_TEXT = "user_text"; USER_FORM = "user_form"; DEFAULT = "default"

class Known[T](BaseModel):      # value + provenance; None == unknown
    value: T | None = None
    origin: FieldOrigin | None = None
    confidence: Literal["explicit", "ambiguous"] | None = None

class ShipmentSpec(BaseModel):
    cargo_category: Known[CargoCategoryCode]
    item_description: str | None
    quantity: Known[conint(ge=1, le=500)]
    fragile: Known[bool]
    handling_required: list[CapabilityCode]        # mandatory → hard constraints
    handling_preferred: list[CapabilityCode]       # soft → ranking only
    weight_kg: Known[confloat(gt=0, le=10000)]
    dimensions_cm: Known[Dimensions]               # l, w, h per unit
    value_band: Known[ValueBand]                   # LT_50K | 50K_2L | 2L_10L | GT_10L (INR)
    pickup: Known[LocalityRef]
    delivery: Known[LocalityRef]
    preferred_date: Known[date]
    time_window: Known[TimeWindow]                 # MORNING | AFTERNOON | EVENING | CUSTOM(start,end)
    notes: str | None

class ParseResult(BaseModel):
    intent: Literal["recommend", "compare", "clarify", "request_status", "out_of_scope"]
    shipment: ShipmentSpec
    missing_required: list[str]                    # e.g. ["pickup"]
    ambiguities: list[Ambiguity]                   # field, candidates, question
    suggested_handling: list[Suggestion]           # from graph TYPICALLY_REQUIRES — never auto-applied
    out_of_scope_reason: str | None
    parser: Literal["rules", "llm+rules"]; parser_version: str
```

Required before recommendation (SRS §9.1): `cargo_category`, `pickup`, `delivery`. Everything else may stay unknown. Unknown is never defaulted (FR-QU-06).

---

## 5. PostgreSQL schema (initial)

Conventions: `snake_case`; human-readable stable text IDs for curated entities (`PRV-R-0001` real, `PRV-S-0001` synthetic); UUIDs for app-generated rows; every curated fact row has `data_status`, `source_id`, `observed_at`.

### Reference / taxonomy
| Table | Key columns |
|---|---|
| `data_source` | `source_id` PK, `source_type` (provider_website, public_listing, provider_submission, manual_research, synthetic), `title`, `url`, `collected_at`, `collected_by`, `usage_basis`, `notes` |
| `cargo_category` | `code` PK, `label`, `description`, `in_scope` bool |
| `handling_capability` | `code` PK, `label`, `description` |
| `vehicle_category` | `code` PK, `label`, `typical_enclosed` (doc only — never used as a fact about a provider's vehicle) |
| `zone` | `zone_id` PK, `name` |
| `locality` | `locality_id` PK, `name`, `aliases text[]`, `zone_id` FK, `lat`, `lon`, `source_id` FK |

### Providers and facts
| Table | Key columns / constraints |
|---|---|
| `provider` | `provider_id` PK, `name`, `normalized_name` UNIQUE, `description`, `contact_phone`, `contact_email`, `website`, `base_locality_id` FK null, `record_status` (active, inactive, pending_review), `data_status`, `source_id` FK, `last_updated_at`, `last_verified_at` null, `stale_after` |
| `provider_cargo_support` | PK(`provider_id`,`cargo_code`), `supported` Tri, `data_status`, `source_id`, `evidence_note`, `observed_at` |
| `provider_capability` | `id` PK, `provider_id`, `capability_code`, `available` Tri, `data_status`, `source_id`, `chunk_id` FK null, `observed_at`, `valid_until` null; UNIQUE(`provider_id`,`capability_code`,`source_id`) |
| `provider_service_area` | PK(`provider_id`,`area_type`,`area_id`), `area_type` (zone, locality), `data_status`, `source_id`, `observed_at` |
| `vehicle` | `vehicle_id` PK, `provider_id` FK, `vehicle_category`, `enclosed` Tri, `air_suspension` Tri, `payload_kg` null, `cargo_len_cm`/`cargo_wid_cm`/`cargo_hgt_cm` null, `data_status`, `source_id` |
| `quote_availability` | `record_id` PK, `provider_id`, `kind` (quote, availability), `amount_inr` null, `scope` jsonb, `window_start`/`window_end` null, `data_status`, `source_id`, `observed_at`, `expires_at` — **empty unless genuine data exists** |
| `service_document` | `document_id` PK, `provider_id` null (null = general handling guide), `title`, `document_type`, `data_status`, `source_id`, `collected_at`, `content_hash` UNIQUE |
| `document_chunk` | `chunk_id` PK (`{document_id}#c{n}`), `document_id` FK, `chunk_index`, `text`, `embedding vector(384)`, `embedding_model`, `metadata jsonb` (provider_id, document_type, cargo codes, capability codes); HNSW index `vector_cosine_ops`; btree on `(metadata->>'provider_id')` |

### Workflow / runs
| Table | Key columns |
|---|---|
| `shipment` | `shipment_id` UUID PK, `raw_text`, `spec jsonb` (validated ShipmentSpec), denormalised `cargo_code`, `pickup_locality_id`, `delivery_locality_id`, `parser_version`, `created_at` |
| `recommendation_run` | `run_id` UUID, `shipment_id`, `ranking_config_version`, `strategy` (B0, B1, HYBRID), `results jsonb` (ordered list + factors + eligibility outcomes), `degraded text[]`, `latency_ms jsonb`, `created_at` |
| `explanation_record` | `explanation_id`, `run_id`, `provider_ids text[]`, `question`, `prompt_version`, `model_id`, `evidence_package jsonb`, `raw_output jsonb`, `validated_output jsonb`, `validation_report jsonb`, `status` (grounded, partially_grounded, fallback, failed), `latency_ms` |
| `shipment_request` | `request_id` PK (`REQ-YYYYMMDD-XXXX`), `shipment_id`, `provider_id`, `run_id`, `contact_name`/`contact_phone`/`contact_email` null, `status`, `created_at` |
| `request_status_event` | `event_id`, `request_id`, `from_status`, `to_status`, `actor` (system, admin), `evidence_note`, `created_at` |
| `ranking_config` | `version` PK, `weights jsonb`, `params jsonb`, `is_active`, `created_at`, `notes` |
| `ingestion_job` | `job_id`, `job_type`, `status` (queued, running, succeeded, failed), `attempts`, `stats jsonb`, `error`, timestamps |
| `evaluation_run` | `eval_id`, `kind` (parsing, eligibility, ranking, retrieval, graph, explanation, latency), `dataset_version`, `config jsonb`, `metrics jsonb`, `created_at` |

`Feedback` (SRS §6.2) is **not created** in MVP unless a legitimate source is found (SRS: "if available"). Logged as decision D-07.

Request statuses (see D-03): `SUBMITTED → UNDER_REVIEW → PROVIDER_ACCEPTED | PROVIDER_DECLINED → BOOKING_CONFIRMED → CLOSED`; `CLOSED` reachable from any state. `PROVIDER_ACCEPTED` and `BOOKING_CONFIRMED` require an admin actor **and** a non-empty `evidence_note` (BR-08).

---

## 6. Neo4j graph schema

PostgreSQL is canonical. Neo4j is a **derived, rebuildable projection** synced by an idempotent `MERGE` job keyed on the same IDs (FR-KG-03, NFR-SCL-03).

### Nodes (unique constraint on id)
`Provider{provider_id}`, `Vehicle{vehicle_id}`, `VehicleCategory{code}`, `CargoCategory{code}`, `HandlingCapability{code}`, `Zone{zone_id}`, `Locality{locality_id}`, `ServiceDocument{document_id}`, `Chunk{chunk_id}`, `EvidenceSource{source_id}`

### Relationships (all fact edges carry `data_status`, `source_id`, `observed_at`)
```
(Provider)-[:OPERATES]->(Vehicle)-[:OF_CATEGORY]->(VehicleCategory)
(Provider)-[:SUPPORTS_CARGO {supported}]->(CargoCategory)
(Provider)-[:HAS_CAPABILITY {available}]->(HandlingCapability)
(Provider)-[:SERVES_AREA]->(Zone|Locality)
(Provider)-[:BASED_IN]->(Locality)
(Locality)-[:IN_ZONE]->(Zone)
(Provider)-[:HAS_DOCUMENT]->(ServiceDocument)-[:HAS_CHUNK]->(Chunk)
(Chunk)-[:DESCRIBES]->(HandlingCapability)        // only when a curator tagged the chunk
(Chunk)-[:MENTIONS_CARGO]->(CargoCategory)         // curator-tagged
(CargoCategory)-[:TYPICALLY_REQUIRES]->(HandlingCapability)   // reference knowledge, suggestion only
(any fact node/edge source) -[:SOURCED_FROM]->(EvidenceSource)
```

Deliberately **dropped** from the prompt's proposal:
- `Shipment` node and `MATCHED_TO`: shipments are per-query and already in PostgreSQL; writing them to the graph creates sync work with no retrieval benefit. Shipment requirements are passed to Cypher as parameters.
- `Quote` node: no quote data expected; add only if real data appears.

### How the graph is used (FR-KG-04, FR-REC-07, PR-05)
1. **Graph ranking signal `f_graph`** — document corroboration: for each required/preferred capability, does a path `Provider→ServiceDocument→Chunk→DESCRIBES→Capability` exist? A capability backed by a document passage is stronger than a bare listing.
2. **Evidence subgraph** for GraphRAG — the provider's relevant capability/cargo/area/vehicle facts plus the chunks that describe them, with sources.
3. **Clarification suggestions** — `TYPICALLY_REQUIRES` lets the parser ask "Servers usually need shock protection — do you need it?" It never adds a requirement silently.
4. **Graph quality checks** — referential parity with PostgreSQL.

---

## 7. Deterministic recommendation algorithm

### 7.1 Eligibility (hard constraints; NFR-AI-07, BR-02)
Each active provider gets one outcome:

| Outcome | Meaning | Shown as |
|---|---|---|
| `ELIGIBLE` | Every hard check has a known positive fact | Ranked list |
| `UNCONFIRMED` | No known failure, but ≥1 hard check is unknown | Separate, unranked "Could not be confirmed — verify directly" list with the reasons |
| `EXCLUDED` | ≥1 hard check has a known failure | Hidden; counted in the empty-state explanation |

Hard checks (apply only when the shipment gives that requirement):
| Check | Pass | Unknown | Fail | Reason codes |
|---|---|---|---|---|
| Provider active | `record_status=active` | – | otherwise | `PROVIDER_INACTIVE` |
| Cargo supported | `supported=YES`, not stale | no record / stale | `NO` | `CARGO_UNSUPPORTED`, `CARGO_UNDOCUMENTED` |
| Each required capability | `available=YES`, not stale | no record / stale | `NO` | `CAPABILITY_MISSING:<code>`, `CAPABILITY_UNDOCUMENTED:<code>` |
| Pickup and delivery served | locality listed, or its zone listed | provider has no area data | areas known, neither matches | `AREA_NOT_SERVED`, `AREA_UNDOCUMENTED` |
| Vehicle capacity (only if weight or dims given) | some vehicle with known payload ≥ weight and known cargo dims ≥ item dims (×quantity, simple stacking rule) | all specs unknown | every vehicle known too small | `VEHICLE_TOO_SMALL`, `VEHICLE_SPEC_UNKNOWN` |

Out-of-scope cargo (BR-10) is stopped earlier, at parsing.

### 7.2 Factors (each normalised to [0,1])
Status weight `s(status)`: verified 1.0, provider_supplied 0.85, source_listed 0.7, synthetic 0.7 (demo only), stale 0.3. All values are config, not claims of optimality.

| Factor | Definition |
|---|---|
| `f_cap` capability fit | mean over (required ∪ preferred) capabilities of `s(best record)`; preferred-but-absent = 0. If none stated → 1 for all (no effect on order). |
| `f_veh` vehicle suitability | best vehicle's mean over applicable soft checks: enclosed (YES 1 / UNKNOWN u / NO 0), air suspension when shock protection is needed (same), cargo×vehicle-category suitability matrix value. `u` = 0.25 (config). |
| `f_geo` geographic fit | 0.5 × coverage specificity (locality-level 1.0, zone-level 0.8) + 0.5 × proximity `1 − min(d/30 km, 1)`, d = straight-line base→pickup distance (unknown base → 0). Labelled an approximation; no routing. |
| `f_cargo` cargo compatibility | `s(cargo support record)` |
| `f_graph` graph corroboration | share of (required ∪ preferred ∪ cargo) facts with a document path in Neo4j |

### 7.3 Score and ordering
`score = Σ wₖ·fₖ / Σ wₖ` over the factors available in this run.
Initial weights (hypothesis, to be evaluated): cap 0.35, veh 0.20, geo 0.20, cargo 0.10, graph 0.15.
- Factor unavailable for **all** candidates (e.g. Neo4j down) → dropped, weights renormalised, run flagged `degraded:["graph"]` (FR-REC-10).
- Ordering: `round(score, 6)` desc → `f_cap` desc → `provider_id` asc. Pure function of (data snapshot, config version) → deterministic (FR-REC-09).
- Quotes / availability / feedback: **not scored** until genuine data exists (FR-REC-05/06 are Should). The hook exists as a zero-weight factor.

### 7.4 Strategies for evaluation (FR-REC-12)
- **B0 baseline**: hard filter + order by count of matched capabilities, then `provider_id`.
- **B1**: weighted structured factors without `f_graph` (ablation).
- **HYBRID**: B1 + `f_graph`.

### 7.5 Output per provider
`rank, provider_id, score (0–100, labelled "relative within this search"), band (Strong / Good / Partial), factors{name: value, contribution, reason_codes[], fact_refs[]}, data_status summary, unknowns[]`.

---

## 8. Semantic retrieval (pgvector)

- Model: `sentence-transformers/all-MiniLM-L6-v2`, 384-dim, cosine; inputs above 256 word-pieces are truncated, so chunks are ≤ ~180 words with 30-word overlap.
- Indexed text: provider descriptions, service descriptions, provider handling documents, general handling guides (`provider_id = null`).
- Query: built from shipment fields, e.g. `"careful handling and shock protection for computer servers"`, one query per required capability plus one general query.
- SQL: `ORDER BY embedding <=> :q` with `WHERE metadata->>'provider_id' = ANY(:ids)` and optional `document_type` / cargo filters (FR-VEC-04); top-k per provider (default 3), similarity floor (config).
- Every hit returns `chunk_id, document_id, provider_id, source_id, data_status, collected_at, text, similarity`.
- Embeddings are generated in the worker only; the API process loads the model once for query embedding (~90 MB).

---

## 9. GraphRAG pipeline (end to end)

```
POST /api/v1/graphrag/explain {run_id, provider_ids[1..3], question?}
 1. Load run (authoritative order + factors) and shipment from PG. Validate provider_ids ∈ run.
 2. Graph retrieval   → facts F (capability/cargo/area/vehicle edges + sources) for those providers,
                        restricted to the shipment's cargo, capabilities and localities.
 3. Semantic retrieval→ passages P (pgvector, filtered to those provider_ids).
 4. Context builder   → EvidencePackage:
       items E1..En = {evidence_id, kind: fact|passage, provider_id, source_id, data_status,
                       observed_at, is_stale, text}
       + match factors and rank (read-only) + known unknowns + detected conflicts
       (same provider+capability with YES and NO from different sources)
       bounded: ≤ 12 items per provider, ≤ ~3k tokens total (NFR-PERF-03, BR-05)
 5. Prompt (versioned file) → Gemini, temperature 0, JSON response schema:
       {claims:[{provider_id, text, evidence_ids[], kind: supported|missing|conflict|stale}],
        missing_information:[...], summary}
 6. Validator:
       - JSON schema valid
       - every provider_id ∈ request; every evidence_id ∈ package AND same provider
       - claims with no evidence → rewritten as "not documented" or dropped
       - banned unsupported terms (insured, guaranteed, verified, available now, cheapest, safest)
         allowed only when backed by evidence of the matching type/status
       - no ordering/ranking language that contradicts the run order
       → status: grounded | partially_grounded | failed
 7. On LLM timeout/error/failed validation → deterministic template explanation from factors + facts,
    labelled "System summary (AI explanation unavailable)" (NFR-REL-03).
 8. Persist explanation_record (package, raw, validated, report, latency).
```
The UI always shows the structured factors next to the prose, and labels which is which (FR-UI-04).

### LLM adapter
```python
class LLMClient(Protocol):
    def generate_json(self, *, system: str, prompt: str, schema: type[BaseModel],
                      timeout_s: float, temperature: float = 0.0) -> LLMResult: ...
```
`GeminiClient` uses the `google-genai` SDK; the model ID comes from `GEMINI_MODEL` (set and recorded in Phase 6; not hard-coded). `FakeLLMClient` replays scripted outputs, including deliberate hallucinations, for tests.

LLM use is limited to: (a) optional NL shipment extraction, always re-validated by Pydantic and the rule normaliser; (b) explanations/comparisons. It never decides eligibility or order.

---

## 10. API design (`/api/v1`)

| Method | Path | Purpose | Source |
|---|---|---|---|
| GET | `/health` (alias `/api/v1/health`) | dependency status: postgres, neo4j, redis, embedder, llm_configured | SRS §5.3 |
| POST | `/api/v1/shipments/parse` | NL (+ optional partial form) → ParseResult | SRS |
| POST | `/api/v1/shipments` | store confirmed ShipmentSpec → `shipment_id` | added (needed to reference confirmed shipment) |
| POST | `/api/v1/providers/recommendations` | `{shipment_id, strategy?}` → run | SRS (prompt used `/recommendations`) |
| GET | `/api/v1/providers` | paginated list, filters | prompt |
| GET | `/api/v1/providers/{provider_id}` | profile, vehicles, capabilities, areas, sources, unknowns | prompt |
| POST | `/api/v1/providers/compare` | `{provider_ids[2..4], shipment_id}` → aligned fields + unknown markers | SRS |
| POST | `/api/v1/evidence/retrieve` | graph + vector evidence, no LLM | SRS |
| POST | `/api/v1/graphrag/explain` | validated explanation / comparison / follow-up Q | prompt (fulfils FR-RAG-03/04) |
| POST | `/api/v1/requests` | create booking-intent | SRS |
| GET | `/api/v1/requests/{request_id}` | status + history | SRS |
| POST | `/api/v1/admin/providers/import` | queue import job | SRS |
| POST | `/api/v1/admin/index/refresh` | queue graph+vector refresh | SRS |
| GET | `/api/v1/admin/jobs/{job_id}` | job state | NFR-REL-02 |
| PATCH | `/api/v1/admin/providers/{id}` | record_status / data_status | FR-ADM-02 |
| POST | `/api/v1/admin/requests/{id}/status` | prototype status transition + evidence note | FR-BKG-03 |
| GET | `/api/v1/admin/evaluation/runs` | evaluation summaries | FR-EVAL-05 |

Error envelope (all non-2xx):
```json
{"error": {"code": "VALIDATION_ERROR", "message": "...", "details": [...], "correlation_id": "..."}}
```
Codes: 400/422 validation, 401/403 admin, 404, 409 invalid status transition, 503 `DEPENDENCY_UNAVAILABLE` (with which dependency), 504 upstream timeout.
Admin auth: `Authorization: Bearer <ADMIN_TOKEN>` from env, constant-time compare (SRS §3.4 decision).
Timeouts: Neo4j 3 s, vector query 2 s, Gemini 20 s with 1 retry on 429/5xx.

---

## 11. Cross-cutting
- **Config**: `pydantic-settings`; `.env.example` lists every variable; secrets never logged.
- **Logging**: JSON, `correlation_id` per request (header `X-Correlation-ID`), stage timings (`parse`, `eligibility`, `ranking`, `graph`, `vector`, `llm`).
- **CORS**: allow only `FRONTEND_ORIGIN`.
- **Time**: all "tomorrow / morning" resolved in `Asia/Kolkata` against request time; windows from config (MORNING 08–12, AFTERNOON 12–16, EVENING 16–20).
- **Idempotency**: imports upsert by stable ID; graph sync uses `MERGE`; embeddings skip unchanged `content_hash`.

---

## 12. Open decisions needing your / supervisor sign-off
See IMPLEMENTATION_ROADMAP.md §5 (D-01 … D-08).

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## Phase 4 implementation update
Eligibility, factors and ranking implemented as specified in §7, with documented deviations: no distance (null coordinates; a base-zone proxy is used instead), graph factor unavailable until Phase 5 (HYBRID == B1, run marked degraded), and ranking config versioned in code (`rank-v1`). See PHASE_4_VERIFICATION.md.

## Phase 5 implementation update
Graph projection, graph signal, chunking/embeddings/pgvector search and the evidence API implemented (PHASE_5_VERIFICATION.md). Neo4j label names follow the Phase 1 bootstrap (CargoClass, Capability, ServiceArea) rather than §6's draft names; Chunk and EvidenceSource were added. Shipments stay out of the graph (D-06).
