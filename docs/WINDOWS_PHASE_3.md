# Phase 3 upgrade and verification
Use the existing repository at C:\Users\Hp\Desktop\Projects\CargoMatch. Confirm `git rev-parse --show-toplevel`, clean status, and correct remote. Back up PostgreSQL with `docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase3.dump` then `docker compose cp postgres:/tmp/pre_phase3.dump ../cargomatch-pre-phase3.dump`. Extract ZIP separately and merge CargoMatch contents, preserving .git, .env and Docker volumes. Never use down -v. Review git diff before rebuilding.

```powershell
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 600
docker compose ps
docker compose exec -T api alembic current
docker compose exec -T api python -m pytest -v
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 api python -m pytest -v tests/test_data_integration.py
docker compose exec -T api python -m app.shipment.evaluate
docker compose exec -T api python -m app.shipment.audit
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 smoke
```
Expected migration 0003. Open http://localhost:8000/docs and POST /api/v1/shipments/parse with:
```json
{"text":"Transport 2 servers from Guindy to Adyar. Each weighs 25 kg. 30 x 40 x 50 cm. Protective packing required."}
```
Expected validated, 50 kg. POST the same body to /api/v1/shipments and retrieve returned shipment_id with GET /api/v1/shipments/{shipment_id}. Missing dimensions should return clarification_required in preview; create rejects unvalidated requests. Use fields object to correct extracted values. No authentication yet: local fictional data only, no personal details. Dimensions are a single packed dimension tuple, not a multi-package packing calculation. Do not expose service publicly.
