# CargoMatch — Phase 1
Academic prototype for evidence-grounded specialised logistics in Chennai. No real bookings or provider recommendations are enabled yet.

## Windows / VS Code
Install Git, VS Code, Docker Desktop with WSL 2. Start Docker Desktop in Linux container mode. Open this folder in VS Code. Node 22 and Python 3.12 are inside containers; host installations are optional.

In PowerShell at repository root:
```powershell
Copy-Item .env.example .env
# Edit .env: replace local passwords/token before sharing the machine.
docker compose config --quiet
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1 up
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1 smoke
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1 test
```
Open http://localhost:3000, http://localhost:8000/docs, http://localhost:8000/health, and http://localhost:7474 (neo4j / password in .env). Gemini key not needed. Ports bind to loopback; this is not a production deployment. Do not expose Redis or development credentials to a network.

After editing source, rebuild with `docker compose up --build -d --wait`. VS Code Tasks offers equivalent commands. `docker compose logs --tail=100 api worker frontend` diagnoses failures. `docker compose down` preserves data. Never use `down -v` unless intentionally deleting all local database volumes. Changing database passwords after first startup requires changing credentials inside the databases or resetting disposable volumes.

## Git
If already using Phase 0, copy these files into your existing repository without replacing .git or your .env. Review `git status`, then commit. Never commit .env or private provider data.

## Phase boundary
Initial migration creates provenance and taxonomy tables plus pgvector. Remaining provider and geography schema, data ingestion and seed records are Phase 2. UI is a status-enabled shell, not the final reference design. No fake recommendation endpoints. Worker health uses control ping; smoke performs a real queued task. See docs/PHASE_1_VERIFICATION.md for evidence and outstanding gates.
