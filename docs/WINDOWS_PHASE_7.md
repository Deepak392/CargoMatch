# Upgrade to Phase 7 — Windows

This ZIP contains every phase so far (3.1–7).
- **Still on Phase 3:** follow [WINDOWS_PHASE_5.md](WINDOWS_PHASE_5.md) sections 1–2 using this ZIP; `alembic current` will show `0007 (head)`. Optionally add Gemini settings ([WINDOWS_PHASE_6.md](WINDOWS_PHASE_6.md) §2). Then continue from section 3 here.
- **Already on Phase 5 or 6:** start at section 1.

## 1. Before merging
```powershell
git status --short
docker compose exec -T postgres pg_dump -U cargo -d cargomatch -Fc -f /tmp/pre_phase7.dump
docker compose cp postgres:/tmp/pre_phase7.dump ../cargomatch-pre-phase7.dump
```
Extract the ZIP separately and copy its `CargoMatch` contents over your project. Keep `.git`, `.env` and volumes. Never run `docker compose down -v`.

## 2. Build and migrate
```powershell
docker compose up --build -d --wait --wait-timeout 1200
docker compose exec -T api alembic current          # 0007 (head)
```
In `.env`, set `ADMIN_TOKEN` to a long random value: `[guid]::NewGuid().ToString("N")`, then `docker compose up -d api`. Never commit it.

## 3. Tests
```powershell
docker compose exec -T api python -m pytest -q                                   # 225 passed, 16 skipped
docker compose exec -T -e CARGOMATCH_LIVE_TESTS=1 -e CARGOMATCH_DATA_ROOT=/app/data api python -m pytest -q tests/test_requests.py tests/test_phase6_live.py   # 8 passed, 1 skipped
docker compose exec -T frontend npm test                                           # 20 passed
docker compose exec -T frontend npm run typecheck
```

## 4. Browser journeys (needs Node.js 22 on Windows; optional)
```powershell
cd frontend
npm ci
npx playwright install chromium
$env:ADMIN_TOKEN = "<same value as .env>"
npx playwright test          # 4 passed (A, B, C, error states)
cd ..
```
If you don't have Node, check the same steps by hand at http://localhost:3000. Use the example text on the home page, then Find providers → Why this provider? → click an E-number → Provider details → back, tick 2 → Compare → Request contact → Submit. Paste the result either way.

## 5. Try the admin status change (until Phase 8 adds a screen)
```powershell
$h = @{Authorization = "Bearer $env:ADMIN_TOKEN"}
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/requests/CM-XXXXXXXX/status -Headers $h -ContentType "application/json" -Body '{"status":"UNDER_REVIEW"}'
```
Refresh the status page to see the change.

## 6. Commit
Check that `.env` is not staged. Suggested message: `Phase 7: requester web app (ship, results, evidence, explanation, compare, request, status) and transport requests`.
Rollback: `alembic downgrade 0006` drops `transport_request`.
