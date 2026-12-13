"""PostgreSQL -> Neo4j projection (FR-KG-01..03). PostgreSQL stays canonical; the graph is rebuilt, not edited.

One write transaction: replace provider nodes, vehicles, documents, chunks, and evidence sources, MERGE reference
nodes, then recreate providers and relationships. Re-running gives the same graph (idempotent).
Every fact relationship carries source_id, data_status and observed_at.
"""
from datetime import datetime

from sqlalchemy import select

from app.db import data_models as m
from app.db.retrieval_models import document_chunk as dc

OWNED = ('Provider', 'Vehicle', 'ServiceDocument', 'Chunk', 'EvidenceSource')


def _iso(v):
    return v.isoformat() if isinstance(v, datetime) else v


def _rows(conn, table):
    return [{k: _iso(v) for k, v in r.items()} for r in conn.execute(select(table)).mappings()]


def read_postgres(conn) -> dict:
    tables = {'cargo_class': m.metadata.tables['cargo_category'], 'capability': m.metadata.tables['handling_capability'],
              'source': m.metadata.tables['data_source'], 'zone': m.zone, 'locality': m.locality, 'guidance': m.guidance, 'provider': m.provider,
              'provider_source': m.provider_source, 'cargo': m.cargo, 'cap': m.capability, 'area': m.area,
              'vehicle': m.vehicle, 'document': m.document, 'chunk': dc}
    data = {k: _rows(conn, t) for k, t in tables.items()}
    for d in data['document']:
        d.pop('text', None); d.pop('chunk_tags', None)  # text lives in chunks
    for c in data['chunk']:
        c.pop('embedding', None)
    return data


STATEMENTS = [
    ("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $owned) DETACH DELETE n", None),
    ("UNWIND $rows AS r MERGE (n:CargoClass {code: r.code}) SET n.label = r.label, n.in_scope = r.in_scope", 'cargo_class'),
    ("UNWIND $rows AS r MERGE (n:Capability {code: r.code}) SET n.label = r.label", 'capability'),
    ("UNWIND $rows AS r MERGE (n:EvidenceSource {source_id: r.source_id}) SET n.title = r.title, n.source_type = r.source_type",
     'source'),
    ("UNWIND $rows AS r MERGE (n:ServiceArea {area_id: r.zone_id}) SET n.kind = 'zone', n.name = r.name", 'zone'),
    ("UNWIND $rows AS r MERGE (n:ServiceArea {area_id: r.locality_id}) SET n.kind = 'locality', n.name = r.name "
     "WITH n, r MATCH (z:ServiceArea {area_id: r.zone_id}) MERGE (n)-[:IN_ZONE]->(z)", 'locality'),
    ("UNWIND $rows AS r MATCH (c:CargoClass {code: r.cargo_code}), (k:Capability {code: r.capability_code}) "
     "MERGE (c)-[t:TYPICALLY_REQUIRES]->(k) SET t.source_id = r.source_id", 'guidance'),
    ("UNWIND $rows AS r CREATE (p:Provider {provider_id: r.provider_id}) SET p.name = r.name, "
     "p.record_status = r.record_status, p.data_status = r.data_status, p.last_updated_at = r.last_updated_at "
     "WITH p, r OPTIONAL MATCH (b:ServiceArea {area_id: r.base_locality_id}) "
     "FOREACH (_ IN CASE WHEN b IS NULL THEN [] ELSE [1] END | CREATE (p)-[:BASED_IN]->(b))", 'provider'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}), (s:EvidenceSource {source_id: r.source_id}) "
     "CREATE (p)-[:SOURCED_FROM]->(s)", 'provider_source'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}), (c:CargoClass {code: r.cargo_code}) "
     "CREATE (p)-[:SUPPORTS_CARGO {supported: r.supported, source_id: r.source_id, data_status: r.data_status, "
     "observed_at: r.observed_at}]->(c)", 'cargo'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}), (k:Capability {code: r.capability_code}) "
     "CREATE (p)-[:HAS_CAPABILITY {fact_id: r.id, available: r.available, source_id: r.source_id, "
     "data_status: r.data_status, observed_at: r.observed_at, valid_until: r.valid_until}]->(k)", 'cap'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}), (a:ServiceArea {area_id: r.area_id}) "
     "CREATE (p)-[:SERVES_AREA {area_type: r.area_type, source_id: r.source_id, data_status: r.data_status, "
     "observed_at: r.observed_at}]->(a)", 'area'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}) CREATE (v:Vehicle {vehicle_id: r.vehicle_id}) "
     "SET v += {category: r.vehicle_category, enclosed: r.enclosed, air_suspension: r.air_suspension, "
     "payload_kg: r.payload_kg, cargo_len_cm: r.cargo_len_cm, cargo_wid_cm: r.cargo_wid_cm, cargo_hgt_cm: r.cargo_hgt_cm} "
     "CREATE (p)-[:OPERATES {source_id: r.source_id, data_status: r.data_status, observed_at: r.observed_at}]->(v)",
     'vehicle'),
    ("UNWIND $rows AS r MATCH (p:Provider {provider_id: r.provider_id}) "
     "CREATE (d:ServiceDocument {document_id: r.document_id}) SET d += {title: r.title, document_type: r.document_type, "
     "content_hash: r.content_hash} CREATE (p)-[:HAS_DOCUMENT {source_id: r.source_id, data_status: r.data_status, "
     "observed_at: r.observed_at}]->(d)", 'document'),
    ("UNWIND $rows AS r MATCH (d:ServiceDocument {document_id: r.document_id}) CREATE (c:Chunk {chunk_id: r.chunk_id}) "
     "SET c += {chunk_index: r.chunk_index, provider_id: r.provider_id, content_hash: r.content_hash} "
     "CREATE (d)-[:HAS_CHUNK]->(c) "
     "WITH c, r UNWIND r.capabilities AS code MATCH (k:Capability {code: code}) CREATE (c)-[:DESCRIBES]->(k)", 'chunk'),
    ("UNWIND $rows AS r MATCH (c:Chunk {chunk_id: r.chunk_id}) "
     "WITH c, r UNWIND r.cargo AS code MATCH (k:CargoClass {code: code}) CREATE (c)-[:MENTIONS_CARGO]->(k)", 'chunk'),
]

EXTRA_CONSTRAINTS = {'Chunk': 'chunk_id', 'EvidenceSource': 'source_id'}


def write_graph(driver, data: dict) -> None:
    with driver.session() as s:
        for label, key in EXTRA_CONSTRAINTS.items():
            s.run(f'CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE').consume()

        def tx(t):
            for cypher, key in STATEMENTS:
                t.run(cypher, owned=list(OWNED)) if key is None else t.run(cypher, rows=data[key])
        s.execute_write(tx)


EXPECTED_LABELS = {'Provider': 'provider', 'Vehicle': 'vehicle', 'ServiceDocument': 'document', 'Chunk': 'chunk',
                   'CargoClass': 'cargo_class', 'Capability': 'capability', 'EvidenceSource': 'source'}
EXPECTED_RELS = {'SUPPORTS_CARGO': 'cargo', 'HAS_CAPABILITY': 'cap', 'SERVES_AREA': 'area', 'OPERATES': 'vehicle',
                 'HAS_DOCUMENT': 'document', 'HAS_CHUNK': 'chunk', 'SOURCED_FROM': 'provider_source'}


def parity(driver, data: dict) -> dict:
    """Graph counts must equal PostgreSQL counts for every projected entity and relationship (FR-KG-03)."""
    out = {}
    with driver.session() as s:
        for label, key in EXPECTED_LABELS.items():
            out[label] = (s.run(f'MATCH (n:{label}) RETURN count(n) AS c').single()['c'], len(data[key]))
        for rel, key in EXPECTED_RELS.items():
            out[rel] = (s.run(f'MATCH ()-[r:{rel}]->() RETURN count(r) AS c').single()['c'], len(data[key]))
        out['DESCRIBES'] = (s.run('MATCH ()-[r:DESCRIBES]->() RETURN count(r) AS c').single()['c'],
                            sum(len(c['capabilities']) for c in data['chunk']))
        out['ServiceArea'] = (s.run('MATCH (n:ServiceArea) RETURN count(n) AS c').single()['c'],
                              len(data['zone']) + len(data['locality']))
    mismatches = {k: v for k, v in out.items() if v[0] != v[1]}
    return {'counts': {k: {'graph': g, 'postgres': p} for k, (g, p) in out.items()}, 'parity': not mismatches,
            'mismatches': sorted(mismatches)}


def sync(engine, driver) -> dict:
    with engine.connect() as conn:
        data = read_postgres(conn)
    write_graph(driver, data)
    return parity(driver, data)
