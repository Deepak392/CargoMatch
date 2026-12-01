# Phase 3.1 upgrade and verification (Windows)

Phase 3.1 changes only Python source, tests, one evaluation fixture and docs. **No database migration and no data change.** The current head stays `0003`.

## 1. Before merging
In `C:\Users\<user>\Desktop\Projects\CargoMatch`:
```powershell
git rev-parse --show-toplevel          # must end in \CargoMatch
git status --short                     # commit or stash your own changes first
docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase3_1.dump
docker compose cp postgres:/tmp/pre_phase3_1.dump ../cargomatch-pre-phase3_1.dump
```
Extract the ZIP to a separate folder. Copy the contents of its `CargoMatch` folder over your project, keeping your `.git`, `.env` and Docker volumes. Changed files:
```
backend/app/shipment/parser.py
backend/app/shipment/evaluate.py
backend/app/api/routes/shipments.py
backend/app/main.py
backend/tests/test_shipments.py
backend/tests/test_data_integration.py
data/evaluation/parse_regression_v1.json   (new)
docs/PHASE_3_VERIFICATION.md, docs/WINDOWS_PHASE_3_1.md (new), docs/DEVELOPMENT_LOG.md, README.md
```
Run `git diff --stat`. It should list only these files.

## 2. Rebuild and verify
```powershell
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 600
docker compose ps                                   # six healthy services
docker compose exec -T api alembic current          # 0003 (head)
docker compose exec -T api python -m pytest -v      # expect 137 passed, 2 skipped
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 api python -m pytest -v tests/test_data_integration.py   # expect 2 passed
docker compose exec -T api python -m app.shipment.evaluate
docker compose exec -T api python -m app.shipment.audit                   # ["PRV-S-0001"]
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 smoke
```
`evaluate` should print `"parser_version": "rules-1.1"`, with 50 templated and 26 hand-written queries and status_accuracy 1.0 for both.

## 3. PRD example through the API
```powershell
$b = @{ text = 'I need to transport two computer servers from Taramani to Guindy tomorrow morning. Both require careful handling and protection from physical shocks.' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/shipments/parse -ContentType 'application/json' -Body $b | ConvertTo-Json -Depth 10
```
Expected:
- `cargo_category` SERVER, `quantity` 2, taramani → guindy
- `time_window_text` "tomorrow morning", `required_capabilities` ["SHOCK_PROTECTION"]
- weight and dimensions null
- status `clarification_required`, asking for weight and dimensions

Rejected create (shows the reason):
```powershell
try { Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/shipments -ContentType 'application/json' -Body (@{text='Move 3 monitors from Velachery to Anna Nagar'} | ConvertTo-Json) }
catch { $_.ErrorDetails.Message }      # error.code = SHIPMENT_NOT_VALIDATED, details[0].clarifications listed
```

## 4. Commit
Review `git status` and make sure `.env` is not staged. Suggested message: `Phase 3.1: parser fixes for PRD example, no silent handling drops, structured 422`. Rollback: restore the previous files from Git. No database rollback is needed.
