# Phase 6 verification — GraphRAG explanations

## Scope delivered
| Area | Files |
|---|---|
| LLM adapter (vendor SDK isolated) | `app/llm/base.py`, `gemini.py` (google-genai 3.6.1, JSON schema, temperature 0, timeout, 1 retry on 429/5xx), `fake.py`, `factory.py` |
| Prompt contract | `app/llm/prompts/explain_v1.md` (version = name + SHA-256 prefix, stored with each explanation) |
| Evidence package | `app/graphrag/context.py`: match facts from the stored run, Neo4j/PostgreSQL facts, retrieved passages; ids E1..En; stale (>180 days) and conflict flags; ≤12 items per provider, ≤12,000 characters |
| Validator | `app/graphrag/validator.py`: schema; provider must be requested; citations must exist and belong to the same provider; uncited claims removed; banned terms (insurance, guarantee, certified, safest, best, …), ranking language and price claims removed; stale evidence qualified; summary replaced if it breaks the rules |
| Fallback | `app/graphrag/fallback.py`: deterministic, labelled "System summary (AI explanation unavailable)", built only from the package |
| Persistence | migration `0006` `explanation_record` (package, raw output, validated output, validation report, timings, prompt version, model) |
| API | `POST /api/v1/graphrag/explain` (1–3 providers; compare needs 2–3; optional question), `GET /api/v1/explanations/{id}` |
| Evaluation | `python -m app.graphrag.evaluate adversarial | fallback | gemini` |

The ranking engine is not imported by the explanation path except to read the stored run; provider order in the response is the run's order. Test `test_grounded_explanation_persisted_and_ranking_unchanged` checks the run is identical after explaining.

## Verified here (Linux container, PostgreSQL 16 + pgvector, hashing embedder, Neo4j not available)
| Check | Result |
|---|---|
| `alembic upgrade head` → `0006`; `downgrade 0005`; `upgrade head` | passed |
| Unit tests `pytest -q` | 221 passed, 13 skipped (opt-in) |
| With `CARGOMATCH_LIVE_TESTS=1` | 231 passed, 3 skipped (Neo4j ×2, real Gemini ×1) |
| Adversarial evaluation, 20 queries, top-2 eligible providers (37 provider explanations) | 256/256 injected unsupported claims removed; 37/37 grounded claims kept; all kept citations belong to the right provider |
| Fallback evaluation, 20 queries | 20/20 fallback, all citations valid; fallback output also passes the validator (unit test) |
| Evidence package size | max 20 items, 1,845 characters per explanation (2 providers) |
| Pipeline time excluding the LLM | median ≈15 ms |

Injected claim types (7 per provider): insurance wording, price, "better than", fabricated id `E999`, a citation to the other provider's evidence, an unknown provider id and an uncited claim. The adversarial claims are scripted by me, so this measures the validator against known patterns, not against whatever Gemini actually writes.

## Not verified here
- **Real Gemini calls.** The API is blocked from this environment (HTTP 403 at the proxy). The adapter was exercised with the real SDK up to the network call. You need to run `test_real_gemini_output_passes_validator` and `python -m app.graphrag.evaluate gemini`. No Gemini quality, grounding-rate or latency numbers are claimed.
- **Model id.** `GEMINI_MODEL` is deliberately empty. Copy a current id from Google AI Studio. With it empty, every explanation is the fallback.
- Neo4j-backed facts: here, facts came from the PostgreSQL path (`facts_source: postgres`, `degraded: graph_corroboration`).
- The real embedding model (the hashing embedder was used here).

## Known limitations
- Rule-based validation: paraphrased claims that cite valid evidence but overstate it (e.g. "handles any fragile item") are not detected. Phase 9 should add a human review of a sample of real Gemini outputs.
- The banned-word list is conservative: "best effort" or "rank" in a legitimate sentence is also removed.
- The question field is passed as delimited data; prompt injection is mitigated by the system prompt and by the validator (which removes rule-breaking claims), not prevented.
- Explanations are not cached; each POST makes a new Gemini call.
- Gemini receives a lenient copy of the output schema (`LLMExplanation`, without `additionalProperties`). Strict validation (`ExplanationOut`) happens afterwards in the validator.
