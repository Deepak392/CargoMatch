# Phase 2 data dictionary
Generated from SQLAlchemy Core metadata. Nullable values are unknown, never inferred. Provider names are case-folded, punctuation and legal suffixes stripped; codes uppercased; locality aliases resolved. Tri-state values yes/no/unknown. Staleness helper: >180 days or expired validity; ranking enforcement deferred. Synthetic status and source retained. Coordinates null pending OSM. Chunking/embedding deferred.

## cargo_category
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| code | TEXT | False | PK  |
| label | TEXT | False |  |
| description | TEXT | True |  |
| in_scope | BOOLEAN | False |  |

## data_source
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| source_id | TEXT | False | PK  |
| source_type | TEXT | False |  |
| title | TEXT | False |  |
| url | TEXT | True |  |
| collected_at | DATETIME | False |  |
| usage_basis | TEXT | False |  |

## handling_capability
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| code | TEXT | False | PK  |
| label | TEXT | False |  |
| description | TEXT | True |  |

## ingestion_job
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| job_id | TEXT | False | PK  |
| job_type | TEXT | False |  |
| status | TEXT | False |  |
| attempts | INTEGER | False |  |
| stats | JSON | False |  |
| error | TEXT | True |  |
| created_at | DATETIME | False |  |
| finished_at | DATETIME | False |  |

## vehicle_category
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| code | TEXT | False | PK  |
| label | TEXT | False |  |
| description | TEXT | True |  |

## zone
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| zone_id | TEXT | False | PK  |
| name | TEXT | False |  |

## cargo_handling_guidance
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| cargo_code | TEXT | False | PK cargo_category.code |
| capability_code | TEXT | False | PK handling_capability.code |
| source_id | TEXT | False | data_source.source_id |

## locality
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| locality_id | TEXT | False | PK  |
| name | TEXT | False |  |
| aliases | JSON | False |  |
| zone_id | TEXT | False | zone.zone_id |
| lat | FLOAT | True |  |
| lon | FLOAT | True |  |
| source_id | TEXT | False | data_source.source_id |

## provider
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| provider_id | TEXT | False | PK  |
| name | TEXT | False |  |
| normalized_name | TEXT | False |  |
| description | TEXT | False |  |
| base_locality_id | TEXT | True | locality.locality_id |
| record_status | TEXT | False |  |
| data_status | TEXT | False |  |
| source_id | TEXT | False | data_source.source_id |
| last_updated_at | DATETIME | False |  |
| last_verified_at | DATETIME | True |  |
| contact_phone | TEXT | True |  |
| contact_email | TEXT | True |  |
| website | TEXT | True |  |

## provider_capability
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| id | TEXT | False | PK  |
| provider_id | TEXT | False | provider.provider_id |
| capability_code | TEXT | False | handling_capability.code |
| available | TEXT | False |  |
| valid_until | DATETIME | True |  |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## provider_cargo_support
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| provider_id | TEXT | False | PK provider.provider_id |
| cargo_code | TEXT | False | PK cargo_category.code |
| supported | TEXT | False |  |
| evidence_note | TEXT | True |  |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## provider_service_area
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| provider_id | TEXT | False | PK provider.provider_id |
| area_type | TEXT | False | PK  |
| area_id | TEXT | False | PK  |
| zone_id | TEXT | True | zone.zone_id |
| locality_id | TEXT | True | locality.locality_id |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## provider_source
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| provider_id | TEXT | False | PK provider.provider_id |
| source_id | TEXT | False | PK data_source.source_id |

## quote_availability
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| record_id | TEXT | False | PK  |
| provider_id | TEXT | False | provider.provider_id |
| kind | TEXT | False |  |
| amount_inr | NUMERIC(12, 2) | True |  |
| scope | JSON | False |  |
| window_start | DATETIME | True |  |
| window_end | DATETIME | True |  |
| expires_at | DATETIME | False |  |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## service_document
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| document_id | TEXT | False | PK  |
| provider_id | TEXT | False | provider.provider_id |
| title | TEXT | False |  |
| document_type | TEXT | False |  |
| text | TEXT | False |  |
| chunk_tags | JSON | False |  |
| content_hash | TEXT | False |  |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## vehicle
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| vehicle_id | TEXT | False | PK  |
| provider_id | TEXT | False | provider.provider_id |
| vehicle_category | TEXT | False | vehicle_category.code |
| enclosed | TEXT | False |  |
| air_suspension | TEXT | False |  |
| payload_kg | FLOAT | True |  |
| cargo_len_cm | FLOAT | True |  |
| cargo_wid_cm | FLOAT | True |  |
| cargo_hgt_cm | FLOAT | True |  |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False |  |
| observed_at | DATETIME | False |  |

## Phase 3 implementation update
Shipment preview, validation and JSON snapshot persistence added via migration 0003; rules-only extraction and reference guidance implemented. See PHASE_3_VERIFICATION.md and WINDOWS_PHASE_3.md for scope, limitations and acceptance commands. Live verification pending.

## shipment_request (Phase 3, migration 0003)
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| shipment_id | TEXT (UUID) | False | PK |
| created_at | DATETIME | False | |
| result | JSON | False | parser output snapshot (status, shipment fields, clarifications, parser_version) |

## recommendation_run (Phase 4, migration 0004)
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| run_id | TEXT (UUID) | False | PK |
| shipment_id | TEXT | False | shipment_request.shipment_id |
| created_at | DATETIME | False | |
| strategy | TEXT | False | B0 / B1 / HYBRID |
| config_version | TEXT | False | e.g. rank-v1 |
| mode | TEXT | False | real / synthetic |
| as_of | DATE | False | staleness evaluation date |
| result | JSON | False | eligible (ranked, factors, checks), unconfirmed, excluded, counts, degraded |
| latency_ms | JSON | False | load / graph / rank timings |

## document_chunk (Phase 5, migration 0005)
| Field | Type | Nullable | Key / reference |
|---|---|---|---|
| chunk_id | TEXT | False | PK, `{document_id}#c{n}` (the citation id) |
| document_id | TEXT | False | service_document.document_id (cascade) |
| provider_id | TEXT | False | provider.provider_id (cascade) |
| chunk_index | INTEGER | False | |
| text | TEXT | False | paragraph (≤180 words; longer ones windowed with 30-word overlap) |
| capabilities | JSON | False | curator tags from chunk_tags |
| cargo | JSON | False | curator tags from chunk_tags |
| document_type | TEXT | False | |
| source_id | TEXT | False | data_source.source_id |
| data_status | TEXT | False | |
| observed_at | DATETIME | False | |
| content_hash | TEXT | False | SHA-256 of text; a change clears the embedding |
| embedding | vector(384) | True | HNSW cosine index; NULL until embedded |
| embedding_model | TEXT | True | search only compares vectors from the same model |
| embedded_at | DATETIME | True | |
