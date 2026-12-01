# Phase 4 upgrade and verification (Windows)

Adds migration **0004** (`recommendation_run`). It needs the Phase 3.1 files too; this ZIP includes them.

## 1. Before merging
From `C:\Users\<user>\Desktop\Projects\CargoMatch`:
```powershell
git rev-parse --show-toplevel          # must end in \CargoMatch
git status --short                     # commit your own changes first
docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase4.dump
docker compose cp postgres:/tmp/pre_phase4.dump ../cargomatch-pre-phase4.dump
```
Extract the ZIP to a separate folder and copy its `CargoMatch` contents over your project. Keep `.git`, `.env` and your volumes. Never run `docker compose down -v`. Check `git diff --stat` (file list in §5).

## 2. Rebuild and verify
```powershell
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 600
docker compose ps                                        # six healthy services
docker compose exec -T api alembic current               # 0004 (head)
docker compose exec -T postgres psql -U cargo -d cargomatch -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';"   # 19
docker compose exec -T api python -m app.ingestion.load check    # same counts as before (30 providers, 90 vehicles)
docker compose exec -T api python -m pytest -v           # expect 175 passed, 3 skipped
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 api python -m pytest -v tests/test_data_integration.py   # expect 3 passed
docker compose exec -T api python -m app.shipment.evaluate
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 smoke
```

## 3. Try a recommendation
```powershell
$api = 'http://localhost:8000/api/v1'
$text = 'Move 2 laptops from Adyar to Guindy. Each weighs 20 kg. 40 x 40 x 50 cm. Protective packing preferred.'
$s = Invoke-RestMethod -Method Post -Uri "$api/shipments" -ContentType 'application/json' -Body (@{text=$text} | ConvertTo-Json)
$r = Invoke-RestMethod -Method Post -Uri "$api/providers/recommendations" -ContentType 'application/json' `
     -Body (@{shipment_id=$s.shipment_id; mode='synthetic'; as_of='2026-12-01'} | ConvertTo-Json)
$r.counts | ConvertTo-Json
$r.eligible | Select-Object rank, provider_id, score, band
$r.unconfirmed | Select-Object provider_id, reasons
Invoke-RestMethod "$api/recommendations/$($r.run_id)" | Select-Object run_id, strategy, config_version, degraded
```
Expected:
- PRV-S-0023 ranked above PRV-S-0025
- `degraded: graph_corroboration`
- unconfirmed providers listed with reasons
- without `mode='synthetic'` the result is empty (no real providers yet)

Enclosure rule: repeat with `'Move 2 servers from Egmore to T Nagar. Each weighs 25 kg. 30 x 40 x 50 cm. Enclosed transport required.'`. PRV-S-0001 must be in `excluded` with `ENCLOSED_VEHICLE_UNAVAILABLE`.

## 4. Ranking evaluation: your labelling task
Metrics need **your** blind judgments. Work through the sheet without looking at any scores.
```powershell
docker compose exec -T api python -m app.recommendation.evaluate sheet
docker compose cp api:/tmp/relevance_sheet_v1.csv data/evaluation/relevance_sheet_v1.csv
```
Open the CSV in Excel and fill `grade_0_1_2` using DATA_STRATEGY.md §7:
- 2 = satisfies all needs with documented facts, plus a preferred capability or corroboration
- 1 = satisfies the needs
- 0 = not relevant or can't judge

Then:
```powershell
docker compose cp data/evaluation/relevance_sheet_v1.csv api:/tmp/relevance_sheet_v1.csv
docker compose exec -T api python -m app.recommendation.evaluate import --labeller "Deepak Kumar Patro"
docker compose cp api:/tmp/relevance_judgments_v1.json data/evaluation/relevance_judgments_v1.json
docker compose exec -T api python -m app.recommendation.evaluate run
```
`run` prints B0 / B1 / HYBRID metrics. See PHASE_4_VERIFICATION.md for why the current synthetic data makes these numbers weak.

## 5. Changed files
New:
- `backend/app/recommendation/{model,eligibility,factors,ranking,config,service,offline,evaluate}.py`
- `backend/app/evaluation/ranking_metrics.py`
- `backend/app/api/routes/recommendations.py`
- `backend/app/db/recommendation_models.py`
- `backend/app/db/migrations/versions/0004_recommendation_runs.py`
- `backend/tests/test_recommendation.py`
- `data/evaluation/ranking_queries_v1.json`
- `docs/PHASE_4_VERIFICATION.md`, `docs/WINDOWS_PHASE_4.md`

Modified:
- `backend/app/main.py`, `backend/app/db/migrations/env.py`
- `backend/tests/test_foundation.py` (phase 3 → 4), `backend/tests/test_data_integration.py`
- README and docs logs

Plus the Phase 3.1 files.

Commit message suggestion: `Phase 4: deterministic eligibility and ranking, recommendation runs (0004)`. Rollback: `alembic downgrade 0003` drops only `recommendation_run`. Take a backup first.
