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

## Phase 2 — Data Foundation
See [Windows upgrade](docs/WINDOWS_PHASE_2.md), [verification](docs/PHASE_2_VERIFICATION.md), and [data dictionary](docs/DATA_DICTIONARY.md). Run `python scripts/generate_data.py` to reproduce fictional fixtures. Reference coordinates are intentionally null; no real providers are bundled. The frontend remains the Phase 1 shell. Do not use this prototype for commercial decisions.

## Phase 3
See [Windows upgrade](docs/WINDOWS_PHASE_3.md) and [verification and limitations](docs/PHASE_3_VERIFICATION.md). Shipment preview and creation are available in Swagger UI. Existing Phase 2 data must be seeded. Phase 3 is a local prototype, not a production service.

## Phase 3.1
Parser fixes (PRD example, number words, routes, no silently dropped handling needs) and structured create errors. No migration. See [Windows upgrade](docs/WINDOWS_PHASE_3_1.md) and the Phase 3.1 section of [verification](docs/PHASE_3_VERIFICATION.md).

## Phase 4
Deterministic recommendation engine: hard eligibility with reasons, weighted ranking (B0/B1/HYBRID), persisted runs (migration 0004). Try `POST /api/v1/providers/recommendations` in Swagger with a saved `shipment_id` and `"mode": "synthetic"`. See [Windows upgrade](docs/WINDOWS_PHASE_4.md) and [verification](docs/PHASE_4_VERIFICATION.md). No ranking-quality metrics are claimed until human relevance judgments exist.

## Phase 5
Knowledge graph (Neo4j projection with parity check), pgvector passage retrieval with all-MiniLM-L6-v2, graph-corroboration ranking signal, and `POST /api/v1/evidence/retrieve`. Includes synthetic dataset v2 (90 providers) and the first ranking evaluation (developer-applied rubric labels; see caveats). Upgrade from Phase 3: [docs/WINDOWS_PHASE_5.md](docs/WINDOWS_PHASE_5.md). Verification: [docs/PHASE_5_VERIFICATION.md](docs/PHASE_5_VERIFICATION.md). `scripts/dev.ps1 reindex` rebuilds chunks, embeddings and the graph.

## Phase 6
GraphRAG explanations: `POST /api/v1/graphrag/explain` (explain 1–3 providers, or compare 2–3) and `GET /api/v1/explanations/{id}`. Gemini receives only a bounded, id-tagged evidence package; every claim is checked against it, and unsupported, insurance, price or ranking claims are removed. Without a key, or when Gemini fails, a labelled deterministic summary is returned. The ranking is never changed. Upgrade: [docs/WINDOWS_PHASE_6.md](docs/WINDOWS_PHASE_6.md). Verification: [docs/PHASE_6_VERIFICATION.md](docs/PHASE_6_VERIFICATION.md).

## Phase 7
The web app at http://localhost:3000 covers the full requester journey: describe the shipment → review/edit the details → ranked, unconfirmed and excluded providers → provider evidence → explanation → compare → request contact → status page. The backend adds transport requests (migration `0007`, `POST /api/v1/requests`, `GET /api/v1/requests/{reference}`, and admin-only `POST /api/v1/requests/{reference}/status`). Playwright journeys are in `frontend/e2e`. Upgrade: [docs/WINDOWS_PHASE_7.md](docs/WINDOWS_PHASE_7.md). Verification: [docs/PHASE_7_VERIFICATION.md](docs/PHASE_7_VERIFICATION.md).
