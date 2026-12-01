"""Graph-derived ranking signal (FR-REC-07) and evidence facts (FR-KG-04). Deterministic Cypher, no LLM.

Corroboration = a provider has a document passage (Chunk) that DESCRIBES a capability, or MENTIONS_CARGO the
cargo class. A capability backed by a passage is stronger evidence than a bare listing.
"""
CORROBORATION = """
MATCH (p:Provider)-[:HAS_DOCUMENT]->(:ServiceDocument)-[:HAS_CHUNK]->(c:Chunk)
WHERE p.provider_id IN $ids
OPTIONAL MATCH (c)-[:DESCRIBES]->(k:Capability)
OPTIONAL MATCH (c)-[:MENTIONS_CARGO]->(g:CargoClass)
RETURN p.provider_id AS provider_id, c.chunk_id AS chunk_id, k.code AS capability, g.code AS cargo
"""


def collect(rows) -> dict:
    """rows of (provider_id, chunk_id, capability, cargo) -> {pid: {'capabilities': {code: [chunk_ids]}, 'cargo': {...}}}"""
    out = {}
    for pid, chunk, cap, cargo in rows:
        d = out.setdefault(pid, {'capabilities': {}, 'cargo': {}})
        if cap:
            d['capabilities'].setdefault(cap, []).append(chunk)
        if cargo:
            d['cargo'].setdefault(cargo, []).append(chunk)
    for d in out.values():
        for part in d.values():
            for k in part:
                part[k] = sorted(set(part[k]))
    return out


def corroboration_from_graph(driver, provider_ids) -> dict:
    with driver.session() as s:
        rows = [(r['provider_id'], r['chunk_id'], r['capability'], r['cargo'])
                for r in s.run(CORROBORATION, ids=list(provider_ids))]
    return collect(rows)


def corroboration_from_chunks(chunks) -> dict:
    """Same definition computed from document_chunk rows. Used offline (evaluation) and to check graph parity;
    never substituted for the graph in live ranking."""
    rows = []
    for c in chunks:
        for cap in c['capabilities'] or [None]:
            for cargo in c['cargo'] or [None]:
                rows.append((c['provider_id'], c['chunk_id'], cap, cargo))
    return collect(rows)


PROVIDER_FACTS = """
MATCH (p:Provider {provider_id: $pid})
OPTIONAL MATCH (p)-[r1:HAS_CAPABILITY]->(k:Capability) WHERE k.code IN $caps
OPTIONAL MATCH (p)-[r2:SUPPORTS_CARGO]->(g:CargoClass {code: $cargo})
OPTIONAL MATCH (p)-[r3:SERVES_AREA]->(a:ServiceArea) WHERE a.area_id IN $areas
OPTIONAL MATCH (p)-[r4:OPERATES]->(v:Vehicle)
RETURN collect(DISTINCT {kind: 'capability', code: k.code, value: r1.available, fact_id: r1.fact_id,
                         source_id: r1.source_id, data_status: r1.data_status, observed_at: r1.observed_at}) AS caps,
       collect(DISTINCT {kind: 'cargo', code: g.code, value: r2.supported, source_id: r2.source_id,
                         data_status: r2.data_status, observed_at: r2.observed_at}) AS cargo,
       collect(DISTINCT {kind: 'area', code: a.area_id, value: r3.area_type, source_id: r3.source_id,
                         data_status: r3.data_status, observed_at: r3.observed_at}) AS areas,
       collect(DISTINCT {kind: 'vehicle', code: v.vehicle_id, category: v.category, enclosed: v.enclosed,
                         payload_kg: v.payload_kg, source_id: r4.source_id, data_status: r4.data_status,
                         observed_at: r4.observed_at}) AS vehicles
"""


def provider_facts(driver, pid, capabilities, cargo, areas) -> list[dict]:
    """Shipment-relevant facts for one provider, with provenance (FR-KG-04)."""
    with driver.session() as s:
        rec = s.run(PROVIDER_FACTS, pid=pid, caps=list(capabilities), cargo=cargo, areas=list(areas)).single()
    if rec is None:
        return []
    return [f for key in ('caps', 'cargo', 'areas', 'vehicles') for f in rec[key] if f.get('code')]
