# Phase 5 — Knowledge graph and semantic retrieval: implementation and verification

App 0.5.0 · migration `0005` · also contains synthetic dataset v2 and the Phase 4 ranking evaluation.

## A. Synthetic dataset v2 (decided by the student, 1 Dec)
`scripts/generate_data_v2.py` (fixed seed) adds **60 fictional providers, PRV-S-0031…0090**. PRV-S-0001…0030 are unchanged (byte-identical), as is the taxonomy.
- Five profiles (IT specialist, general mover, light courier, precision mover, budget), ten per zone across all six zones.
- Multi-zone or locality-level coverage; mostly known fictional vehicle specs.
- Deliberate hard cases: explicit `no`, unknowns, stale facts (2025-03-01), a conflicting second source, a document-only capability claim, 2 pending review, 2 inactive.
- Each provider has a multi-paragraph service document with `chunk_tags` per paragraph and varied phrasing.
- Scenario notes per provider: `data/synthetic/SCENARIOS_V2.md`.

Measured: validate 90; seed 933 then 0 changes; 90 providers (84 active), 186 vehicles, 429 capability facts, 90 documents, 320 passages.
Two existing tests that hard-coded the v1 counts were updated, keeping their v1 assertions.

## B. Phase 4 ranking evaluation (labels by Claude, as requested by the student)
- 20 evaluation queries (`data/evaluation/ranking_queries_v1.json`); candidate pools are now 1–11 eligible providers per query (were 0–2).
- **Labels:** `app/evaluation/rubric_labeller.py` applies the DATA_STRATEGY §7 rubric to the raw JSON records. It shares no code with the ranker.
  - 2 = all hard needs met by fresh facts and (a preferred capability documented, or a passage describing a requested capability; with no handling requested, a passage about the cargo)
  - 1 = hard needs met only
  - 0 = otherwise
- **Checks of the labels:**
  - The labeller and the eligibility engine agree on every query (0 disagreements over 1,800 pairs; also a unit test).
  - Manual spot-check of 8 pairs covering every grade and failure type: all 8 correct.
  - One rubric fix during labelling: cargo paragraphs had made almost every eligible provider grade 2. Corroboration now means a passage about a *requested capability* (grades went from 107×2 / 8×1 to 88×2 / 27×1).

Measured (k = 3, 20 queries, as_of 2026-12-01; graph signal = offline equivalent of the Neo4j query):

| Strategy | P@3 | R@3 | NDCG@3 | MRR | Hit@3 |
|---|---|---|---|---|---|
| B0 capability count | 0.900 | 0.623 | 0.918 | 1.000 | 1.000 |
| B1 weighted, no graph | 0.900 | 0.623 | 0.951 | 1.000 | 1.000 |
| HYBRID (B1 + graph) | 0.900 | 0.623 | 0.992 | 1.000 | 1.000 |

**How to read this honestly:**
- P@3, R@3, MRR and Hit@3 are identical across strategies, because all three rank the same eligible set and every eligible provider is relevant (grade ≥ 1). Only the *order* among relevant providers differs, and NDCG shows it.
- The NDCG gain from HYBRID is **partly built in**: grade 2 rewards passages describing requested capabilities, which is exactly what the graph factor measures.
- Labels are developer-applied rules on synthetic data. These numbers show the ranker is consistent with the stated rubric; they are **not** evidence of real-world relevance. Present them that way in the report. An independent human labeller (the CSV workflow still exists) would strengthen this.

## C. Phase 5 implementation
| Part | Module | Notes |
|---|---|---|
| Chunks | `app/retrieval/chunking.py`, `document_chunk` (0005) | paragraph = passage, ≤180 words (windowed, 30 overlap), curator tags carried over; ids `{document_id}#c{n}` |
| Embeddings | `app/retrieval/embedding.py` | `sentence-transformers/all-MiniLM-L6-v2`, normalised, 384-dim; weights baked into the image at build time; `hashing-384-v1` exists only for tests and as a lexical baseline; **no silent fallback** |
| Vector store | `app/retrieval/store.py` | idempotent chunk sync (changed text clears the embedding), embed pending, cosine top-k with provider / document type / capability filters; parameterised SQL; never mixes models |
| Graph projection | `app/graph/sync.py` | full rebuild in one transaction: Provider, Vehicle, CargoClass, Capability, ServiceArea (zone + locality, IN_ZONE), ServiceDocument, Chunk, EvidenceSource; fact relationships carry source_id, data_status, observed_at; parity check against PostgreSQL |
| Graph signal | `app/graph/signals.py` | corroboration = Provider→ServiceDocument→Chunk-[:DESCRIBES]→Capability (or MENTIONS_CARGO); used by HYBRID's `graph_corroboration` factor. If Neo4j is down that factor is dropped and the run says `degraded`. |
| Evidence API | `POST /api/v1/evidence/retrieve` | per provider: shipment-relevant facts (Neo4j; PostgreSQL fallback stated as `facts_source`) plus top-k passages with similarity and provenance; no LLM |
| Index ops | `python -m app.retrieval.index chunks\|embed\|graph\|all\|status`, Celery `cargomatch.reindex` | |
| Retrieval eval | `python -m app.retrieval.evaluate` | provider-filtered (product setting) and global; labels = curator tags |

Graph signals never change eligibility (tested); they only reorder eligible providers under HYBRID.

## D. Measured in Claude's environment
Linux, Python 3.12.3, PostgreSQL 16 + pgvector 0.6.0, Redis. **No Docker, no Neo4j server, no model download** (HuggingFace and download.pytorch.org are blocked here).

| Check | Result |
|---|---|
| Migration 0004 → 0005 → 0004 → 0005 | clean |
| Full pytest | **191 passed, 7 skipped** (the skips are opt-in live tests) |
| Opt-in live tests (`CARGOMATCH_LIVE_TESTS=1`) | **5 passed**; 2 Neo4j tests skipped (need `CARGOMATCH_NEO4J_TESTS=1`) |
| Chunk sync | 320 inserted, then 0 changes; embedding re-run embeds 0 |
| Graph sync | PostgreSQL read verified (all 14 entity sets); **writing to Neo4j not run here** |
| Evidence API without Neo4j | 200, `facts_source: postgres`, `degraded: ["graph"]` |
| Retrieval, **hashing lexical baseline** (not the model) | provider-filtered R@1 0.559, R@3 0.929, MRR 0.725 (170 queries); global R@10 0.311, P@5 0.711, MRR 0.778 (9 queries) |

## E. Not verified yet (needs your machine)
1. The Docker image builds with CPU torch 2.15.0 + sentence-transformers 6.3.0 and downloads the model at build time. If the CPU wheel index fails, remove `--index-url …/cpu` from `backend/Dockerfile` (a larger image, same behaviour).
2. Neo4j: graph sync, parity, idempotency, and the graph signal equalling the chunk tags (`CARGOMATCH_NEO4J_TESTS=1`).
3. Retrieval metrics with the real model (`python -m app.retrieval.evaluate`). These are the numbers for the report, compared against the hashing baseline above.

## F. Limitations
- Relevance labels for both ranking and retrieval come from the synthetic data's own design (rubric/tags), not independent annotation.
- The graph is a full rebuild each sync (fine at 90 providers; incremental sync is future work).
- Evidence queries are templated from capability descriptions.
- No admin endpoint yet to trigger `reindex` (Phase 8); use the CLI or the Celery task.
