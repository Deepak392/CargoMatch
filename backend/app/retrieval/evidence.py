"""Evidence retrieval for one shipment and selected providers (FR-KG-04, FR-VEC-03..05). No LLM.

Graph facts come from Neo4j; if it is unavailable, structured facts are read from PostgreSQL and the response
says so. Passages come from pgvector; if the embedding model is unavailable, passages are omitted and the
response says so. Every item carries provider_id, source_id, data_status and observed_at.
"""
from sqlalchemy import select

from app.db import data_models as m
from app.recommendation.service import load_shipment, locality_zones
from app.providers.catalogue import route_details
from app.retrieval import store

CAP_TEXT = {
    'PROTECTIVE_PACKING': 'protective packing with bubble wrap, foam and cartons',
    'ANTISTATIC_PACKING': 'anti-static packing for sensitive electronics',
    'CRATING': 'custom wooden crates for delicate instruments',
    'SHOCK_PROTECTION': 'protection from shocks and vibration during transport',
    'ENCLOSED_TRANSPORT': 'closed covered vehicle protecting from rain and dust',
    'TRAINED_HANDLERS': 'staff trained to handle fragile cargo',
    'RACK_EQUIPMENT_HANDLING': 'de-racking and re-racking servers',
    'LOADING_ASSISTANCE': 'help with loading, unloading and stairs',
    'SECURE_CUSTODY': 'sealed consignment and chain of custody',
    'UPRIGHT_TRANSPORT': 'secured upright position for transport without laying the item flat',
    'CONDITION_PHOTOS': 'photographs documenting the condition of the item at pickup before packing',
}
CARGO_TEXT = {'LAPTOP_DESKTOP': 'laptops and desktop computers', 'SERVER': 'servers and storage units',
              'MONITOR': 'monitors and displays', 'NETWORKING': 'network switches and routers',
              'PRECISION_ELECTRONICS': 'precision instruments and electronics',
              'FRAMED_ARTWORK': 'framed paintings and prints',
              'PORTABLE_INSTRUMENT': 'portable musical instruments such as veenas and guitars'}


def queries_for(s) -> list[tuple[str, str | None]]:
    """(query text, capability) pairs: one per requested capability plus one about the cargo."""
    cargo = CARGO_TEXT.get(s.cargo_category, s.cargo_category.lower())
    caps = sorted(set(s.required_capabilities) | set(s.preferred_capabilities))
    return [(f'{CAP_TEXT[c]} for {cargo}', c) for c in caps] + [(f'moving {cargo} carefully', None)]


def _pg_facts(conn, pid, s, zones):
    caps = sorted(set(s.required_capabilities) | set(s.preferred_capabilities))
    areas = {s.pickup_locality_id, s.destination_locality_id, zones.get(s.pickup_locality_id), zones.get(s.destination_locality_id)}
    facts = []
    for r in conn.execute(select(m.capability).where(m.capability.c.provider_id == pid, m.capability.c.capability_code.in_(caps))).mappings():
        facts.append({'kind': 'capability', 'code': r['capability_code'], 'value': r['available'], 'fact_id': r['id'],
                      'source_id': r['source_id'], 'data_status': r['data_status'], 'observed_at': r['observed_at'].isoformat()})
    for r in conn.execute(select(m.cargo).where(m.cargo.c.provider_id == pid, m.cargo.c.cargo_code == s.cargo_category)).mappings():
        facts.append({'kind': 'cargo', 'code': r['cargo_code'], 'value': r['supported'], 'source_id': r['source_id'],
                      'data_status': r['data_status'], 'observed_at': r['observed_at'].isoformat()})
    for r in conn.execute(select(m.area).where(m.area.c.provider_id == pid, m.area.c.area_id.in_([a for a in areas if a]))).mappings():
        facts.append({'kind': 'area', 'code': r['area_id'], 'value': r['area_type'], 'source_id': r['source_id'],
                      'data_status': r['data_status'], 'observed_at': r['observed_at'].isoformat()})
    for r in conn.execute(select(m.vehicle).where(m.vehicle.c.provider_id == pid)).mappings():
        facts.append({'kind': 'vehicle', 'code': r['vehicle_id'], 'category': r['vehicle_category'], 'enclosed': r['enclosed'],
                      'payload_kg': r['payload_kg'], 'source_id': r['source_id'], 'data_status': r['data_status'],
                      'observed_at': r['observed_at'].isoformat()})
    return facts


def retrieve(engine, shipment_id, provider_ids, k=3, graph_driver_factory=None, embedder_factory=None) -> dict:
    degraded = []
    with engine.connect() as conn:
        s = load_shipment(conn, shipment_id)
        zones = locality_zones(conn)
        known = {r[0] for r in conn.execute(select(m.provider.c.provider_id).where(
            m.provider.c.provider_id.in_(provider_ids), m.listed_provider()))}
    unknown = sorted(set(provider_ids) - known)
    if unknown:
        raise LookupError(unknown)

    # Structured facts: graph first, PostgreSQL fallback (stated in the response).
    facts, facts_source = {}, 'neo4j'
    try:
        if graph_driver_factory is None:
            from app.graph.client import driver as graph_driver_factory
        from app.graph.signals import provider_facts
        caps = sorted(set(s.required_capabilities) | set(s.preferred_capabilities))
        areas = [a for a in {s.pickup_locality_id, s.destination_locality_id, zones.get(s.pickup_locality_id),
                             zones.get(s.destination_locality_id)} if a]
        with graph_driver_factory() as d:
            for pid in provider_ids:
                facts[pid] = provider_facts(d, pid, caps, s.cargo_category, areas)
    except Exception:  # noqa: BLE001
        degraded.append('graph')
        facts_source = 'postgres'
        with engine.connect() as conn:
            facts = {pid: _pg_facts(conn, pid, s, zones) for pid in provider_ids}

    with engine.connect() as conn:
        cities = dict(conn.execute(select(m.locality.c.locality_id, m.locality.c.city_id).where(
            m.locality.c.locality_id.in_([s.pickup_locality_id, s.destination_locality_id]))).all())
        origin, destination = cities.get(s.pickup_locality_id), cities.get(s.destination_locality_id)
        if origin and destination and origin != destination:
            for route in route_details(conn, provider_ids, origin, destination):
                if route['data_status'] not in ('source_listed', 'provider_supplied') or route['cargo_code'] not in (None, s.cargo_category):
                    continue
                facts.setdefault(route['provider_id'], []).append({
                    'kind': 'route', 'code': route['route_id'], 'origin': route['origin_name'],
                    'destination': route['destination_name'], 'scope': route['scope'], 'cargo_code': route['cargo_code'],
                    'source_id': route['source_id'], 'data_status': route['data_status'],
                    'observed_at': route['observed_at'].isoformat(),
                })

    # Passages: semantic search per query, filtered to each provider.
    passages = {pid: [] for pid in provider_ids}
    try:
        if embedder_factory is None:
            from app.retrieval.embedding import get_embedder as embedder_factory
        emb = embedder_factory()
        qs = queries_for(s)
        vecs = emb.encode([q for q, _ in qs])
        with engine.connect() as conn:
            for pid in provider_ids:
                best = {}
                for (qtext, cap), v in zip(qs, vecs):
                    for hit in store.search(conn, v, emb.name, k=k, provider_ids=[pid]):
                        hit['observed_at'] = hit['observed_at'].isoformat()
                        prev = best.get(hit['chunk_id'])
                        if prev is None or hit['similarity'] > prev['similarity']:
                            best[hit['chunk_id']] = hit | {'matched_query': qtext}
                passages[pid] = sorted(best.values(), key=lambda h: (-h['similarity'], h['chunk_id']))[:k]
    except Exception:  # noqa: BLE001
        degraded.append('semantic')

    return {'shipment_id': shipment_id, 'facts_source': facts_source, 'degraded': degraded,
            'providers': [{'provider_id': pid, 'facts': facts.get(pid, []), 'passages': passages[pid]} for pid in provider_ids],
            'note': 'Evidence only; no generated text. Passage similarity is cosine similarity, not a quality score.'}
