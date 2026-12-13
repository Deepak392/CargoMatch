# CargoMatch — Data Strategy

The current catalogue contains real, source-listed businesses. Active records based on public provider pages appear in the directory as website-listed. Shipment recommendations use active, provider-supplied profiles. The former fictional catalogue and benchmark data have been retired. References to them below describe earlier phases.

---

## 1. Principles
1. **Unknown stays unknown.** Every provider fact is tri-state (`yes` / `no` / `unknown`), and a missing record means unknown.
2. **Every fact carries provenance**: `source_id`, `data_status`, `observed_at`.
3. **Real and synthetic never mix silently.** ID prefixes (`PRV-R-*` / `PRV-S-*`), `data_status=synthetic`, separate folders, a UI badge, and separate evaluation reporting.
4. **Being a logistics company does not imply a capability.** A capability is recorded only when a source states it.
5. **No automated scraping.** Data is transcribed manually, and only where a site's terms permit; otherwise it is provider-supplied with consent.
6. The old **VERIQO / Amazon Reviews'23** data is not used.

---

## 2. Taxonomies (v0.1 — please confirm)

### 2.1 Cargo categories (`cargo_category`)
| Code | Label | In scope |
|---|---|---|
| `LAPTOP_DESKTOP` | Laptops and desktop computers | ✅ |
| `SERVER` | Computer servers (tower / rack units) | ✅ |
| `MONITOR` | Monitors and displays | ✅ |
| `NETWORKING` | Networking equipment (switches, routers, firewalls, access points) | ✅ |
| `PRECISION_ELECTRONICS` | Selected precision/electronic equipment (e.g. test instruments, POS terminals, printers) | ✅ (exact list TBC) |
| `HAZARDOUS`, `BIOMEDICAL`, `HOUSEHOLD_MOVE`, `COLD_CHAIN`, `INTERNATIONAL` | Out of scope | ❌ → rejected by parser (BR-10) |

### 2.2 Handling capabilities (`handling_capability`)
| Code | Meaning (what the source must state) |
|---|---|
| `PROTECTIVE_PACKING` | Provider packs/wraps items (bubble wrap, foam, cartons) |
| `ANTISTATIC_PACKING` | Anti-static bags/material for electronics |
| `CRATING` | Wooden/custom crate building |
| `SHOCK_PROTECTION` | Cushioned/air-ride transport or explicit shock/vibration protection |
| `ENCLOSED_TRANSPORT` | Closed-body vehicle (weather and dust protection) |
| `TRAINED_HANDLERS` | Staff described as trained for IT/fragile equipment |
| `RACK_EQUIPMENT_HANDLING` | De-racking/re-racking or rack-mounted server moves |
| `LOADING_ASSISTANCE` | Loading/unloading labour, stairs, trolleys, tail-lift |
| `SECURE_CUSTODY` | Sealed consignment or documented chain-of-custody |

Insurance is **not** a capability. If a source mentions insurance, it is stored as a document passage and shown only as "provider states…" (NFR-AI-06).

### 2.3 Vehicle categories (`vehicle_category`)
`TWO_WHEELER`, `THREE_WHEELER_CARGO`, `MINI_TRUCK` (≈ 0.75–1 t), `PICKUP` (≈ 1–1.7 t), `LCV_CLOSED` (closed-body light commercial), `TRUCK_14_17FT`, `AIR_SUSPENSION_VAN`.
Category is a label only. Payload, dimensions, enclosed status and air suspension are recorded per vehicle **only if the source states them**.

### 2.4 Reference knowledge: `TYPICALLY_REQUIRES` (suggestions only)
| Cargo | Suggested capabilities |
|---|---|
| SERVER | SHOCK_PROTECTION, PROTECTIVE_PACKING, TRAINED_HANDLERS, (RACK_EQUIPMENT_HANDLING if "rack" mentioned) |
| MONITOR | PROTECTIVE_PACKING, SHOCK_PROTECTION |
| NETWORKING | ANTISTATIC_PACKING, PROTECTIVE_PACKING |
| LAPTOP_DESKTOP | PROTECTIVE_PACKING |
| PRECISION_ELECTRONICS | PROTECTIVE_PACKING, SHOCK_PROTECTION |

These are curated by us and labelled as CargoMatch reference guidance (source `SRC-REF-001`). They are used to **ask** the user; they are never added as requirements automatically.

### 2.5 Service-area representation
- **Two levels: zone → locality.** About 6 zones (Central, North, West, South, OMR/IT Corridor, GST/South-West) and about 40 localities (e.g. Taramani, Guindy, Velachery, Adyar, T. Nagar, Anna Nagar, Perungudi, Sholinganallur, Porur, Ambattur, Tambaram, Egmore…), each with aliases.
- Locality centroid coordinates are taken from OpenStreetMap (ODbL; attribution recorded as `SRC-OSM-001`) and used only for the approximate straight-line proximity factor.
- A provider serves a locality if the locality is listed, or if its zone is listed.
- No polygons and no routing (route optimisation is out of scope).

### 2.6 Value bands (INR, only when the user supplies them)
`LT_50K`, `50K_2L`, `2L_10L`, `GT_10L`. Not used for filtering, since there is no insurance data. Shown in the request, and a high band triggers a prompt to verify cover with the provider.

---

## 3. Provider record schema (import format)

One JSON file per real provider in `data/processed/providers/`:
```json
{
  "provider_id": "PRV-R-0001",
  "name": "…",
  "description": "…",
  "record_status": "pending_review",
  "data_status": "source_listed",
  "source_ids": ["SRC-0003"],
  "contact": {"phone": null, "email": null, "website": "https://…"},
  "base_locality": "guindy",
  "service_areas": [{"type": "zone", "id": "south", "source_id": "SRC-0003"}],
  "cargo_support": [{"code": "SERVER", "supported": "yes", "source_id": "SRC-0003", "evidence_note": "Services page lists 'server relocation'"}],
  "capabilities": [{"code": "PROTECTIVE_PACKING", "available": "yes", "source_id": "SRC-0003", "observed_at": "2026-11-28"}],
  "vehicles": [{"vehicle_id": "VEH-R-0001-01", "category": "LCV_CLOSED", "enclosed": "yes", "air_suspension": "unknown",
                "payload_kg": null, "cargo_dims_cm": null, "source_id": "SRC-0003"}],
  "documents": [{"document_id": "DOC-R-0001-01", "title": "Services page", "document_type": "service_description",
                 "source_id": "SRC-0003", "text": "…transcribed excerpt…",
                 "chunk_tags": [{"chunk_hint": "packing", "capabilities": ["PROTECTIVE_PACKING"], "cargo": ["SERVER"]}]}],
  "last_updated_at": "2026-11-28T10:00:00+05:30"
}
```
Sources are listed in `data/sources.yaml`: `source_id, source_type, title, url, collected_at, collected_by, usage_basis, notes`.

### ID rules
- IDs are assigned once, never reused or renumbered. Child IDs embed the parent (`VEH-R-0001-01`, `DOC-R-0001-01`, chunk `DOC-R-0001-01#c3`).
- `normalized_name` (lower-case, punctuation and suffixes like "pvt ltd" stripped) is unique. A collision fails validation (duplicate rule, FR-DP-02).

---

## 4. Collection workflow

| Step | Output |
|---|---|
| 1. Fix taxonomies (§2) | `data/reference/*.yaml` v0.1 |
| 2. Identify candidate sources: provider's own website, publicly listed business pages (manual reading only, check terms), direct provider conversation with consent → `provider_supplied` | `data/sources.yaml` with `usage_basis` |
| 3. Transcribe facts into the record schema, quoting the evidence location in `evidence_note`. If unsure, mark `unknown`. | JSON per provider |
| 4. Validate: `make validate-data` (schema, codes, duplicates, orphan IDs, stale dates) | validation report |
| 5. Import: `make seed` (idempotent upsert, job record) | PG rows |
| 6. Sync graph + embed: `make index` | Neo4j + pgvector |
| 7. Integrity checks: PG↔Neo4j parity, every chunk has an embedding, no orphan facts | check report |

**Staleness rule:** a fact is stale when `observed_at` is more than 180 days old (config), or past its `valid_until`. For hard constraints, stale counts as unknown. Quotes/availability go stale after 7 days.

**Verified:** not used until you and your supervisor define a verification checklist (PRD open decision). Until then, the highest real status is `provider_supplied`.

---

## 5. Synthetic dataset (development + controlled evaluation)

About 30 providers (`PRV-S-0001…0030`), `data_status=synthetic`, with obviously fictional names (e.g. "Synthetic Carrier 07") so nobody can mistake them for real businesses. They are designed to cover:
- full-capability, partial-capability, and explicit-`no` providers
- providers with no area data, zone-only coverage, and locality-level coverage
- vehicles with known vs. unknown payload/dimensions
- stale facts; conflicting sources (same capability yes/no); documents that corroborate vs. bare listings
- providers that are inactive or pending review

Role: unit/integration fixtures, ranking/retrieval/explanation evaluation with known ground truth, and demo fallback. Synthetic results are **never** reported as real-world performance.

---

## 6. Evaluation datasets (`data/evaluation/`, versioned `v1`)

| File | Content | Size (target) |
|---|---|---|
| `shipment_queries.jsonl` | NL queries + gold `ShipmentSpec` (incl. unknowns, ambiguous, out-of-scope) | 50 |
| `eligibility_cases.jsonl` | shipment + provider + expected outcome + reason codes | 60 |
| `relevance_judgments.jsonl` | query × provider graded 0/1/2 using rubric §7 | 40 queries |
| `retrieval_qrels.jsonl` | query (+provider filter) → relevant chunk_ids | 30 |
| `explanation_cases.jsonl` | run + provider + expected supported/missing/conflict facts | 20 |

---

## 7. Relevance rubric (written before tuning, R-03)
- **2 — Highly relevant:** satisfies all hard needs with documented facts, and documents ≥ 1 preferred capability or corroborating passage.
- **1 — Relevant:** satisfies hard needs; little extra evidence.
- **0 — Not relevant:** fails a hard need, or relevance can't be judged from the record.

The labeller sees provider records and the shipment, **not** system scores. If possible, a second labeller does 20% of the queries to measure agreement (Cohen's κ).

---

## 8. Data dictionary
Generated from SQLAlchemy models plus field descriptions into `docs/DATA_DICTIONARY.md` (FR-DP-05), including transformations: name normalisation, alias → locality resolution, tri-state mapping, staleness computation, chunking parameters, embedding model and version.

## 9. Privacy
- Provider contact data: business channels only; shown on the provider page, never in logs.
- Requester contact: optional on the request form, stored only on `shipment_request`, and deletable via admin. Retention: deleted at project end (to confirm).

## Phase 2 implementation update
Phase 1 runtime checks passed on Windows (user logs). Phase 2 adds migration 0002, SQLAlchemy Core tables, strict provider validation, transactional snapshot import, job audit, reference and provider read APIs. PostgreSQL host port removed; existing volumes and 0001 retained. 30 fictional providers, 90 vehicles, 40 provisional localities, 10 cargo codes, 9 capabilities, 7 vehicle categories. Coordinates null pending OSM sourcing; real dataset empty. FR-DP-01 partial (quote import deferred), FR-DP-02/03 implemented for provider records, FR-DP-04 deterministic limit, FR-DP-05 generated dictionary, FR-DP-06 source and observation fields for provider facts, FR-DP-07 pending admin UI. Runtime acceptance pending. See PHASE_2_VERIFICATION.md and WINDOWS_PHASE_2.md for limitations and checks.

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## Synthetic dataset v2 and relevance labels (1 Dec 2026)
60 additional fictional providers (PRV-S-0031..0090) from `scripts/generate_data_v2.py`; scenarios in `data/synthetic/SCENARIOS_V2.md`. Documents now have per-paragraph `chunk_tags` (capabilities, cargo) used for passages, graph DESCRIBES edges and retrieval labels. Relevance judgments `data/evaluation/relevance_judgments_v1.json` were produced by applying §7 with `app/evaluation/rubric_labeller.py` (developer-applied; see PHASE_5_VERIFICATION.md §B).
