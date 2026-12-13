# CargoMatch

CargoMatch helps people and businesses in India find specialist packing and transport providers for fragile, high-value, and hard-to-handle shipments. Describe what you need to move, compare providers against the shipment requirements, and open the evidence behind each match before requesting contact.

**Sai University Capstone Project** · Built in Chennai, India by **Deepak Kumar Patro**, founder and CTO.

## What you can do

| Workflow | What CargoMatch provides |
| --- | --- |
| Find and compare providers | Review a shipment description, confirm the structured details, and compare ranked matches, potential matches, and exclusions. |
| Browse route coverage | Explore direction-specific services advertised by providers across Chennai, Bengaluru, Hyderabad, Mumbai, Pune, and New Delhi. |
| Inspect the evidence | Open cited service pages and review provider facts, handling capabilities, and details that still need confirmation. |
| Request provider contact | Submit a contact request, track it by reference, and use Google sign-in to see recent searches and requests in one place. |
| Coordinate a pilot shipment | Review requests, record provider replies, check in drivers, compare dispatch assignments, and share the accepted trip's position and estimated drive time. |

The [public-source catalogue](data/processed/providers) records real businesses and their source references. The directory labels advertised information as **Website-listed**. Eligibility checks consider cargo, route, handling, and vehicle fit, so an advertised service can appear in the directory even when key shipment details remain unconfirmed. Contact requests start a provider conversation. The dispatch desk is configured separately for a controlled pilot.

## Run locally

You need [Git](https://git-scm.com/) and [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine with the Compose plugin. Use Linux containers on Windows. The containers provide Node.js and Python.

```powershell
git clone https://github.com/Deepak392/CargoMatch.git
cd CargoMatch
Copy-Item .env.example .env
```

On macOS or Linux, use `cp .env.example .env` for the last command. Set your local database passwords and admin token in `.env` before starting. Keep `.env` outside version control.

```sh
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 600
docker compose exec -T api python -m app.ingestion.load seed
docker compose exec -T api python -m app.retrieval.index all
```

Compose applies the database migrations at startup. The seed command loads the provider catalogue and geography. The indexing command builds the searchable evidence and synchronizes the graph. The first indexing run can take longer if the embedding model needs to download.

| Local service | Address |
| --- | --- |
| CargoMatch | [localhost:3000](http://localhost:3000/) |
| Provider directory | [localhost:3000/providers](http://localhost:3000/providers) |
| Customer dashboard | [localhost:3000/dashboard](http://localhost:3000/dashboard) |
| Tracking demo | [localhost:3000/requests/tracking-demo](http://localhost:3000/requests/tracking-demo) |
| API documentation | [localhost:8000/docs](http://localhost:8000/docs) |
| Admin sign-in | [localhost:3000/admin/login](http://localhost:3000/admin/login) |

For a quick walkthrough, open the directory, filter by a route, and open a provider profile to see its sources. Then try **New search** to enter an example shipment and review the eligibility checks. The tracking demo replays a sample Chennai trip and sends no driver location updates.

## Optional integrations

| Feature | Configuration |
| --- | --- |
| Google sign-in | Create a Google OAuth **Web application** client. Register `http://localhost:8000/api/v1/auth/google/callback` as an authorized redirect URI and set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`. Recreate the API with `docker compose up -d --wait api`. If the consent screen is in Testing, add your account as a test user. |
| Evidence explanations | Set `GEMINI_API_KEY` for Gemini-assisted explanations. A deterministic evidence summary is available when the model is unavailable. |
| Google Maps | Set `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` and rebuild the frontend. Set `NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID` for a custom map ID. Live tracking can fall back to a position view. The sample trip draws its stored road route locally. |
| Dispatch and browser notifications | Follow the [pilot setup](docs/PILOT_SETUP.md) for OSRM routing, private driver check-in, the iPhone app, and Web Push configuration. |

For a deployed OAuth setup, configure the HTTPS frontend origin, public API URL, and exact registered callback using `FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`, and `GOOGLE_REDIRECT_URI`. Keep the OAuth secret in the API environment.

### Driver-only HTTPS gateway

The optional `driver-https` Compose profile publishes the driver check-in page and its API from a single origin. For a preview on the same computer, set `DRIVER_PORTAL_ORIGIN=https://localhost:3443` in `.env` before starting the gateway.

```sh
docker compose --profile driver-https up -d --wait api frontend driver-portal
```

On a second device, use a trusted HTTPS origin the driver can reach. For example, a private Tailscale HTTPS origin can proxy the gateway on `127.0.0.1:3444`. Set `DRIVER_PORTAL_ORIGIN` to that HTTPS address and recreate the API before generating links. The [pilot guide](docs/PILOT_SETUP.md) covers the Chennai–Bengaluru corridor and the native iPhone tracking workflow.

## How matching works

1. **Structure the shipment.** Extract cargo, route, dimensions, weight, and handling needs from the description. The user can review and edit the details before searching.
2. **Check and rank providers.** Evaluate the mandatory requirements before applying weighted ranking. Missing evidence is surfaced as unconfirmed so the user can see what to verify.
3. **Retrieve the supporting sources.** PostgreSQL and pgvector store provider records and searchable evidence. Neo4j represents the relationships between providers, services, locations, and sources.
4. **Explain the result.** GraphRAG assembles the evidence for an explanation. Model-assisted claims are checked against the supplied sources, and explanations leave the ranking unchanged.

The dispatch pilot uses OSRM road estimates and checks vehicle fit, handling, and driver availability. It compares batch assignments with a fastest-eligible-driver baseline before the coordinator acts.

## Repository guide

| Path | Contents |
| --- | --- |
| [`frontend/`](frontend/) | Next.js, React, and TypeScript app with Playwright browser tests |
| [`backend/`](backend/) | FastAPI, PostgreSQL and Neo4j integrations, eligibility, ranking, GraphRAG, and dispatch |
| [`data/`](data/) | Public-source provider catalogue, source references, and reference taxonomy |
| [`ios/`](ios/) | Swift driver app for background location sharing in the pilot |
| [`deploy/`](deploy/) and [`scripts/`](scripts/) | Driver gateway and local development utilities |

See the [architecture](docs/ARCHITECTURE.md), [data strategy](docs/DATA_STRATEGY.md), and [pilot setup](docs/PILOT_SETUP.md) for implementation details.

The [public cloud demo](docs/PUBLIC_CLOUD_DEMO.md) runs live guest recommendations with a separate database.

## Development checks

Run the checks with Compose running.

```sh
docker compose exec -T api python -m app.ingestion.load validate
docker compose exec -T api python -m pytest -q
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run typecheck
```

To run the browser tests from the host, use Node.js 22, then run `npm ci`, `npx playwright install chromium`, and `npm run e2e` from `frontend/`. Keep the app and API running during the tests.

After changing application code, rebuild with `docker compose up --build -d --wait`. To stop the stack and retain local database volumes, run `docker compose down`.
