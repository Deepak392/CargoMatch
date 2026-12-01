# Upgrade to Phase 6 — Windows

**If you have not finished the Phase 5 upgrade yet:** use this ZIP instead of the Phase 5 one. Follow [WINDOWS_PHASE_5.md](WINDOWS_PHASE_5.md) sections 1–2 exactly as written. `alembic current` will show `0006 (head)` instead of `0005`. Then continue below from section 2.

**If Phase 5 is already running:** do section 1, then the rest.

## 1. Before merging
```powershell
git status --short
docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase6.dump
docker compose cp postgres:/tmp/pre_phase6.dump ../cargomatch-pre-phase6.dump
```
Extract the ZIP separately and copy its `CargoMatch` contents over your project. Keep `.git`, `.env` and volumes. Never run `docker compose down -v`.

## 2. Gemini key and model (optional but needed for AI text)
1. In Google AI Studio, create an API key and copy the id of a current Gemini Flash model exactly as shown.
2. Add the following to `.env` (never commit it):
```
GEMINI_API_KEY=<your key>
GEMINI_MODEL=<model id from AI Studio>
LLM_TIMEOUT_S=20
```
Without these, the app still works and returns the labelled system summary.

## 3. Build and migrate
```powershell
docker compose up --build -d --wait --wait-timeout 1200     # rebuilds api/worker (adds google-genai)
docker compose exec -T api alembic current                   # 0006 (head)
docker compose exec -T api python -c "from app.core.config import settings as s; print(bool(s.gemini_api_key), s.gemini_model)"
```
The last line should print `True <your model id>`. It never prints the key.

## 4. Tests
```powershell
docker compose exec -T api python -m pytest -q                                          # 221 passed, 13 skipped
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 -e CARGOMATCH_DATA_ROOT=/app/data api python -m pytest -q tests/test_phase6_live.py   # 5 passed, 1 skipped
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 -e CARGOMATCH_GEMINI_TESTS=1 api python -m pytest -q -s tests/test_phase6_live.py -k gemini   # 1 real call
```
Paste me the output of the last command. It prints status, model, latency and validation issues, and it is the first real Gemini check.

## 5. Evaluation numbers
```powershell
docker compose exec -T api python -m app.graphrag.evaluate adversarial   # injected_surviving should be 0
docker compose exec -T api python -m app.graphrag.evaluate fallback
docker compose exec -T api python -m app.graphrag.evaluate gemini        # 20 Gemini requests; check your free-tier quota first
```
Save the outputs; the `gemini` one gives the report's grounding numbers (`status_counts`, `claims_in` versus `claims_kept`).

## 6. Try it (Swagger, http://localhost:8000/docs)
1. `POST /api/v1/shipments` with `{"text":"Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required and anti-static packing preferred."}`
2. `POST /api/v1/providers/recommendations` with `{"shipment_id":"<id>","mode":"synthetic"}`
3. `POST /api/v1/graphrag/explain` with `{"run_id":"<run_id>","provider_ids":["<1st>","<2nd>"],"mode":"compare"}`

## 7. Commit
Check that `.env` is not staged. Suggested message: `Phase 6: GraphRAG explanations with evidence validation and fallback`.
Rollback: `alembic downgrade 0005` drops `explanation_record`.
