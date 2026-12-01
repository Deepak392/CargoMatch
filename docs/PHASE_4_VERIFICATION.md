# Phase 4 — Recommendation engine: implementation and verification

App 0.4.0 · migration `0004` · ranking config `rank-v1`.

## What was built
| Part | Module | Notes |
|---|---|---|
| Hard eligibility | `app/recommendation/eligibility.py` | ELIGIBLE / UNCONFIRMED / EXCLUDED with reason codes; unknown, stale (>180 days or past `valid_until`) and conflicting evidence never establish eligibility |
| Vehicle-level enclosure | same | If `ENCLOSED_TRANSPORT` is required, one fresh vehicle must both fit the shipment **and** have `enclosed='yes'`. A provider-level claim cannot override its vehicle records (`ENCLOSED_VEHICLE_UNAVAILABLE`). PRV-S-0001 is excluded by this rule. |
| Capacity | same | Known payload ≥ total weight; packed item fits the cargo space in some orientation; quantity × item volume ≤ cargo volume. A necessary-condition approximation, not a loading plan. |
| Soft factors | `factors.py` | capability fit (evidence strength), vehicle suitability (enclosure, plus air suspension when shock protection is requested), geographic fit, cargo compatibility, graph corroboration (Phase 5) |
| Ranking | `ranking.py` | Weighted sum, renormalised over available factors; ordered by score, then capability fit, then provider_id. Strategies B0 / B1 / HYBRID. |
| Config | `config.py` | Weights 0.35 / 0.20 / 0.20 / 0.10 / 0.15. These are hypotheses, not tuned values. |
| Persistence | `recommendation_run` (migration 0004) | Full result snapshot, strategy, config version, mode, as_of, stage latency |
| API | `POST /api/v1/providers/recommendations`, `GET /api/v1/recommendations/{run_id}` | `mode` defaults to `real`; synthetic must be requested explicitly. `as_of` fixes the staleness date for reproducible runs. |
| Evaluation | `app/evaluation/ranking_metrics.py`, `app/recommendation/evaluate.py` | P@K, R@K, NDCG@K, MRR, Hit@K; a blind labelling sheet with no scores and hash-shuffled rows; CSV import with grade validation |

## Deviations from ARCHITECTURE §7 (deliberate, honest)
- **No distance.** All locality coordinates are null, so instead of straight-line proximity, geographic fit = 0.5 × coverage specificity (locality 1.0 / zone 0.8) + 0.5 × "provider base is in the pickup zone". The response says distance was not computed.
- **Graph factor unavailable.** `graph_corroboration` returns *unavailable* until Phase 5. Its weight is redistributed and the run lists `degraded: ["graph_corroboration"]` (FR-REC-10). **HYBRID currently orders exactly like B1**, so the B1-vs-HYBRID comparison is a Phase 5 result.
- **Quotes / availability / feedback:** not scored (no data; Should requirements).
- The ranking config lives in versioned code, not a `ranking_config` table. Each run stores its version and weights.

## Measured (Claude's environment: Linux, Python 3.12.3, PostgreSQL 16 + pgvector, Redis; no Docker/Neo4j)
| Check | Result |
|---|---|
| Migration 0003 → 0004 → 0003 → 0004 | clean; 19 tables; Phase 2 data counts unchanged |
| Full pytest | **175 passed, 3 skipped** (the skips are opt-in live tests) |
| Opt-in live tests (`CARGOMATCH_LIVE_TESTS=1`) | **3 passed** (data import, shipment API, recommendation API) |
| Independent oracle vs engine on 2,000 random shipments | identical ELIGIBLE sets; **0 hard-constraint violations** in ranked output |
| Determinism | identical output across 100 shuffled input orders; identical repeated API runs for a fixed `as_of` |
| PRV-S-0001, enclosed request (Egmore → T Nagar) | EXCLUDED, `ENCLOSED_VEHICLE_UNAVAILABLE`; ELIGIBLE without the enclosure requirement |
| `mode=real` | 0 providers, with an empty-state message (no real data yet) |
| Latency, 200 in-process API calls | p50 16.3 ms, p95 19.0 ms (load 8.0 ms, rank 0.7 ms at p50). Indicative only, not your hardware or Docker. |

## Not measured yet: ranking quality
**No P@K / NDCG / MRR numbers exist yet, and none should be reported.** These metrics need human relevance judgments made blind to scores (DATA_STRATEGY §7). The workflow is ready; see WINDOWS_PHASE_4.md §4.

**Dataset limitation found:** with the Phase 2 synthetic set, each of the 12 evaluation queries has at most **2 eligible providers**, and 2 queries have none. Most synthetic providers serve one zone or one locality, and capabilities follow a fixed rotation. Ranking metrics over 0–2 candidates would say almost nothing. Before Phase 9, either add real providers or extend the synthetic set with richer, scenario-designed providers. This needs your decision; it is not done here.

## Known limitations
- The capacity model ignores stacking orientation limits, multiple package sizes and vehicle door sizes.
- Base-zone matching is a coarse proxy for proximity.
- Status weights treat `synthetic` like `source_listed` (0.7), so synthetic scores are demonstrations only.
- No requester auth on these endpoints; a local prototype only.
- Windows Docker acceptance pending.

## Update (Phase 5 delivery)
The dataset limitation above was addressed with synthetic dataset v2, and ranking metrics now exist using developer-applied rubric labels. See PHASE_5_VERIFICATION.md §A–B, including why those numbers must not be presented as real-world relevance.
