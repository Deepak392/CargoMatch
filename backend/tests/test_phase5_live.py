"""Opt-in Phase 5 integration tests.
  CARGOMATCH_LIVE_TESTS=1   - PostgreSQL/pgvector: chunk sync, embedding, filtered search, evidence + recommendation API
  CARGOMATCH_NEO4J_TESTS=1  - Neo4j: graph sync parity, idempotency, graph signal == chunk tags, HYBRID not degraded
Run only against the local development database (it re-indexes chunks)."""
import os

import pytest

live = pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires migrated local database')
neo4j = pytest.mark.skipif(os.getenv('CARGOMATCH_NEO4J_TESTS') != '1', reason='requires running Neo4j')


@pytest.fixture
def hashing(monkeypatch):
    from app.retrieval import embedding
    embedding.get_embedder.cache_clear()
    monkeypatch.setenv('CARGOMATCH_EMBEDDER', 'hashing')
    yield embedding.get_embedder()
    embedding.get_embedder.cache_clear()


@live
def test_chunk_sync_embed_and_filtered_search(hashing):
    from sqlalchemy import text
    from app.db.session import engine
    from app.retrieval import store
    with engine.begin() as c:
        store.sync_chunks(c)
        again = store.sync_chunks(c)
        store.embed_pending(c, hashing)
        assert store.embed_pending(c, hashing)['embedded'] == 0          # idempotent
        assert again['inserted'] == again['updated'] == again['deleted'] == 0
        n_docs = c.execute(text('SELECT count(*) FROM service_document')).scalar_one()
        assert c.execute(text('SELECT count(DISTINCT document_id) FROM document_chunk')).scalar_one() == n_docs
        q = hashing.encode(['anti-static packing for sensitive electronics'])[0]
        hits = store.search(c, q, hashing.name, k=5, provider_ids=['PRV-S-0031'])
        assert hits and all(h['provider_id'] == 'PRV-S-0031' for h in hits)
        assert [h['similarity'] for h in hits] == sorted((h['similarity'] for h in hits), reverse=True)
        tagged = store.search(c, q, hashing.name, k=50, capability='ANTISTATIC_PACKING')
        assert tagged and all('ANTISTATIC_PACKING' in h['capabilities'] for h in tagged)
        assert all({'source_id', 'data_status', 'observed_at', 'document_id'} <= set(h) for h in hits)


@live
def test_evidence_and_recommendation_api(hashing):
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    text_ = 'Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm. Shock protection required.'
    sid = client.post('/api/v1/shipments', json={'text': text_}).json()['shipment_id']
    run = client.post('/api/v1/providers/recommendations', json={'shipment_id': sid, 'mode': 'synthetic',
                                                                 'as_of': '2026-12-01'}).json()
    top = [e['provider_id'] for e in run['eligible'][:2]]
    assert top
    ev = client.post('/api/v1/evidence/retrieve', json={'shipment_id': sid, 'provider_ids': top, 'k': 3})
    assert ev.status_code == 200
    body = ev.json()
    assert [p['provider_id'] for p in body['providers']] == top
    assert body['facts_source'] in ('neo4j', 'postgres') and ('graph' in body['degraded']) == (body['facts_source'] == 'postgres')
    for p in body['providers']:
        assert any(f['kind'] == 'capability' and f['code'] == 'SHOCK_PROTECTION' for f in p['facts'])
        assert len(p['passages']) <= 3 and all(x['provider_id'] == p['provider_id'] for x in p['passages'])
    bad = client.post('/api/v1/evidence/retrieve', json={'shipment_id': sid, 'provider_ids': ['PRV-S-9999']})
    assert bad.status_code == 404 and bad.json()['error']['code'] == 'PROVIDER_NOT_FOUND'
    assert client.post('/api/v1/evidence/retrieve', json={'shipment_id': sid, 'provider_ids': []}).status_code == 422


@live
@neo4j
def test_graph_sync_parity_idempotency_and_signal():
    from sqlalchemy import select
    from app.db.retrieval_models import document_chunk
    from app.db.session import engine
    from app.graph.client import driver
    from app.graph.signals import corroboration_from_chunks, corroboration_from_graph
    from app.graph.sync import sync
    from app.retrieval import store
    with engine.begin() as c:
        store.sync_chunks(c)
    with driver() as d:
        first = sync(engine, d)
        second = sync(engine, d)
        assert first['parity'] and second['parity'], (first['mismatches'], second['mismatches'])
        assert first['counts'] == second['counts']
        with engine.connect() as c:
            rows = [dict(r) for r in c.execute(select(document_chunk)).mappings()]
        ids = sorted({r['provider_id'] for r in rows})
        assert corroboration_from_graph(d, ids) == corroboration_from_chunks(rows)


@live
@neo4j
def test_hybrid_not_degraded_when_graph_available():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    sid = client.post('/api/v1/shipments', json={'text': 'Move 2 servers from Guindy to Adyar. Each weighs 25 kg. '
                                                         '60 x 45 x 20 cm. Shock protection required.'}).json()['shipment_id']
    run = client.post('/api/v1/providers/recommendations', json={'shipment_id': sid, 'mode': 'synthetic'}).json()
    assert run['degraded'] == []
    assert all(e['factors']['graph_corroboration']['value'] is not None for e in run['eligible'])
