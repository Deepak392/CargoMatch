# Phase 7 verification — Frontend and transport requests

## Scope delivered
| Area | Files |
|---|---|
| Transport requests (backend) | migration `0007` `transport_request`; `app/requests/service.py` (D-03 state machine, CM-XXXXXXXX references, contact masking); `app/core/security.py` (admin bearer token, constant-time compare, 503 when unset); `app/api/routes/requests.py` |
| Request rules | an excluded provider can't be requested; an unconfirmed provider needs an explicit acknowledgement; contact details need consent; only an admin can change status; a request can be accepted or confirmed only with an evidence note of at least 10 characters; a booking can't be confirmed before the provider accepts |
| API client | `frontend/lib/api/client.ts` (typed, error envelope → `ApiError`, timeouts) |
| Pages | `/` landing · `/ship` (description + editable form, required/preferred handling, demo/real data) · `/results/[runId]` (ranked + factors + hard checks, unconfirmed, excluded, compare selection) · `/providers/[id]` (facts with source, data status, age, stale flag; documents) · `/compare` · `/request` · `/requests` · `/requests/[ref]` (progress, history) |
| Explanation panel | `components/ExplanationPanel.tsx`: AI or system label, per-claim kind badges, clickable evidence ids show the item, its type (system result / provider fact / document passage), source, status and age; follow-up question box |
| States (FR-UI-06) | loading, error with code and next step, empty eligible list, clarification list, out-of-scope cargo, degraded ranking notice, synthetic-data banner |

## Verified here (Linux container; API via uvicorn on PostgreSQL + pgvector, hashing embedder, no Neo4j, no Gemini key)
| Check | Result |
|---|---|
| `alembic upgrade head` → `0007`, `downgrade 0006`, `upgrade head` | passed |
| Backend `pytest -q` | 225 passed, 16 skipped (opt-in) |
| Backend with `CARGOMATCH_LIVE_TESTS=1` | 238 passed, 3 skipped (Neo4j ×2, real Gemini ×1) |
| Frontend `npm test` (vitest) | 20 passed |
| `npm run typecheck`, `npm run build` | passed (9 routes) |
| Playwright journeys A, B, C plus error states (`npm run e2e`, system Chrome) | 4 passed |
| Manual screenshot review | landing, ship form, results with explanation, provider detail, compare, request status, results at 390 px width |

Playwright journeys:
- **A:** incomplete description → the "Needs details" message → fill weight and size → ready → ranked results with Unconfirmed and Excluded sections → select 2 → compare → explanation.
- **B:** "Why this provider?" → labelled explanation → open an evidence id → provider details with sources.
- **C:** request with contact details (button blocked until consent) → CM reference → "not a booking" text → masked contact. Then, through the admin API: under review; acceptance without a note gives 422; acceptance with a note works; the status page shows "Provider accepted" and the note.

The E2E run caught a real bug: the size inputs dropped partial entries, so dimensions could not be typed. It is fixed, and journey A covers it.

## Not verified here
- The Docker-built frontend on Windows, and Playwright on Windows.
- Explanations with real Gemini text. Here, every explanation was the labelled system summary.
- The ranking with Neo4j corroboration. Here the factor shows "n/a" with a degraded notice.
- Accessibility was not audited with a tool. The pages use labels, `aria-live` messages and keyboard-reachable controls; a WCAG check is planned for Phase 9.

## Known limitations
- Anyone who has the request reference can view the status. No accounts (SRS default); contact details are masked.
- Status changes happen through the API with `ADMIN_TOKEN`. The admin screen comes in Phase 8.
- Quote and availability fields are not shown because no such data is recorded (FR-UI-07 partial).
- Nothing is sent to providers, by design.
