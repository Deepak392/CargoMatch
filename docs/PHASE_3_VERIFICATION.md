# Phase 3 implementation and limitations
Rules-only bounded English parser; explicit form values override extracted values. PostgreSQL reference tables supply locality aliases and guidance. Fuzzy locality suggestions require confirmation. Raw query text is not persisted. Shipment results stored as JSON snapshots with UUID and UTC timestamp. No recommendation or booking is executed. Intent classification is limited to simple keywords; comparison/status workflows deferred. Time phrases are preserved as text, not resolved to absolute dates. Mixed cargo, mixed constraints, negation and complex measurement phrasing require manual confirmation; parser is not general language understanding. No Gemini extraction or rules+LLM metrics yet. Fifty templated gold cases are a development fixture, not an independent benchmark. Audit reports provider enclosure claims lacking a confirmed enclosed vehicle; it does not fix records or establish eligibility. Existing Phase 2 data and migrations unchanged. Docker/live API and regression acceptance pending. Real provider collection and coordinate sourcing remain outstanding. Authentication, retention and deletion policy required before deployment.

## Phase 3 build verification (Claude, 1 Dec 2026)
Environment: Linux, Python 3.12.3, PostgreSQL 16 + pgvector 0.6.0, Redis 7, the repository's pinned `requirements.txt`. **Not Docker, no Neo4j, no Celery worker.** This verifies the code paths; it is not the Windows Docker acceptance.

Phase 3 as delivered, measured before any change:
- `alembic upgrade head` → `0003 (head)`, 18 public tables.
- `ingestion.load`: validate 30; seed 481 then 0 changes; counts identical to the user's Windows Phase 2 log.
- pytest 97 passed / 1 skipped; opt-in live test passed; Vitest 1 passed; `tsc --noEmit` clean.
- evaluate: 50 queries / 300 fields, precision 1.0, recall 1.0 (templated fixtures only).
- audit: `{"enclosure_not_confirmed": ["PRV-S-0001"]}`.
- Live API: preview validated (50 kg); create 201; retrieve returns an identical snapshot; missing dimensions → `clarification_required`; create of an incomplete request → 422; hazardous → `out_of_scope`.

**Defects found** (26 hand-written cases written before the fix: 16/26 passed):
1. The PRD headline query ("two computer servers from Taramani to Guindy tomorrow morning … protection from physical shocks") gave no cargo, no quantity, no destination and no shock requirement.
2. Number words ("two", "three") and adjectives before the noun ("2 fragile monitors") were not counted as quantity.
3. The destination was taken from the first "to" anywhere (e.g. "need **to** transport"), and trailing words ("Guindy tomorrow morning") blocked an exact match; "to X from Y" order was not handled.
4. "computer servers" matched two cargo categories.
5. A handling requirement in unrecognised wording ("Shock-absorbing transport required") was **silently dropped** and the request was marked `validated`.
6. "requires" did not count as mandatory; "X required and Y preferred" in one clause was rejected as mixed.
7. A rejected create returned 422 with no reason.

## Phase 3.1 patch (parser `rules-1.1`, app 0.3.1)
No migrations, tables, data or response-field changes. Stored snapshots keep the `parser_version` they were created with.
- Compound nouns rewritten before matching (`computer servers` → server, `network switches` → switches, `laptop computers` → laptops).
- Quantity: digits or one–twenty, with up to two adjectives before the cargo noun. "a server" still asks for the quantity.
- Route: `from X to Y`, then `to Y from X`, then single phrases; the locality is the longest exact alias match on the leading words (max 4). Fuzzy matches still only suggest (no auto-select). Initials such as "T." or "K.K." are not treated as sentence ends.
- Time text keeps the day and part of day ("tomorrow morning", "friday"). Still text, not resolved to a date.
- More explicit handling phrases (e.g. "protection from physical shocks", "anti-static bags", "closed-body van"). Modality is decided per sub-clause (split on and/but), inheriting the clause's modality. Negation still asks.
- **No silent drops:** a clause with handling cue words but no recognised capability now returns a clarification.
- `POST /shipments` rejection: `error.code = SHIPMENT_NOT_VALIDATED`, with `details[0]` = status, clarifications, out_of_scope_codes. Unknown id: `SHIPMENT_NOT_FOUND`.
- evaluate prints both fixture sets plus status accuracy.

Measured after the patch (same environment): pytest **137 passed, 2 skipped**; opt-in live tests **2 passed** (with `CARGOMATCH_DATA_ROOT`); templated 50/50 and hand-written 26/26, field precision/recall 1.0 and status accuracy 1.0 on both; audit unchanged.

**Caveats:** both fixture sets were written by the developers of the parser (the 26 cases by Claude, before the fix). They are regression tests, not an independent benchmark. An independent set written by someone else is still needed for the Phase 9 report. Still out of scope: mixed cargo in one request, multiple quantities, date resolution, comparison/status workflows, Gemini extraction.

Windows Docker acceptance of 3.1: pending (see WINDOWS_PHASE_3_1.md).
