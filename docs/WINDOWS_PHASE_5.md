# Upgrade to Phase 5 (includes Phase 3.1 and Phase 4) — Windows

This single upgrade takes you from Phase 3 to Phase 5:
- migrations `0004` (recommendation_run) and `0005` (document_chunk)
- 60 new synthetic providers
- a larger API image, because it now contains the embedding model: allow about 1.5 GB and several minutes for the first build

Plan about 30–40 minutes.

## 1. Before merging
In `C:\Users\<user>\Desktop\Projects\CargoMatch`:
```powershell
git rev-parse --show-toplevel          # must end in \CargoMatch
git status --short                     # commit your own changes first
docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase5.dump
docker compose cp postgres:/tmp/pre_phase5.dump ../cargomatch-pre-phase5.dump
```
Extract the ZIP separately and copy its `CargoMatch` contents over your project. Keep `.git`, `.env` and volumes. Never run `docker compose down -v`.

## 2. Build, migrate, load data, index
```powershell
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 1200
docker compose ps                                              # six healthy services
docker compose exec -T api alembic current                     # 0005 (head)
docker compose exec -T api python -m app.ingestion.load validate   # {"valid": 90}
docker compose exec -T api python -m app.ingestion.load seed       # first time: changed > 0, providers 90
docker compose exec -T api python -m app.ingestion.load seed       # {"changed": 0, "deleted": 0, "providers": 90}
docker compose exec -T api python -m app.retrieval.index all       # chunks 320, embedded 320, graph parity true
docker compose exec -T api python -m app.retrieval.index all       # chunks unchanged 320, embedded 0, parity true
```
If the build fails at the `torch` line, open `backend/Dockerfile`, delete ` --index-url https://download.pytorch.org/whl/cpu` and build again.

## 3. Tests
```powershell
docker compose exec -T api python -m pytest -q                                   # 191 passed, 7 skipped (opt-in live tests)
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 -e CARGOMATCH_DATA_ROOT=/app/data api python -m pytest -q tests/test_data_integration.py tests/test_phase5_live.py
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 -e CARGOMATCH_NEO4J_TESTS=1 api python -m pytest -q tests/test_phase5_live.py
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 smoke
```
Expected:
- The first live run: 5 passed, 2 skipped.
- The Neo4j run: 4 passed. These Neo4j checks have never run before, so paste me the output either way.
- One live test re-embeds with the hashing model. Afterwards, run `docker compose exec -T api python -m app.retrieval.index embed` once more to restore the real model's vectors.

## 4. Evaluation numbers for the report
```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 evaluate
```
This prints parser, ranking and retrieval metrics. The retrieval block must show `"embedding_model": "sentence-transformers/all-MiniLM-L6-v2"`, and those are the first real-model retrieval numbers. Save the output.

## 5. Try it
In Swagger (http://localhost:8000/docs):
1. `POST /api/v1/shipments` with `{"text":"Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required."}`
2. `POST /api/v1/providers/recommendations` with `{"shipment_id":"<id>","mode":"synthetic"}`. `degraded` should be `[]` once the graph is synced.
3. `POST /api/v1/evidence/retrieve` with `{"shipment_id":"<id>","provider_ids":["<top provider>"],"k":3}`. This returns facts from Neo4j plus the passages most similar to the shipment's needs.

## 6. Commit
Review `git status`; `.env` must not be staged. Suggested message: `Phase 5: knowledge graph, pgvector retrieval, evidence API; dataset v2; Phase 4 evaluation`.
Rollback: `alembic downgrade 0004` drops `document_chunk`; `0003` also drops `recommendation_run`. Restore the dump if needed.
