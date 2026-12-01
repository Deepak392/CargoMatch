"""Opt-in live checks; use only the local development database."""
import os
from pathlib import Path
import pytest
pytestmark=pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS')!='1',reason='requires migrated local database')
def test_repeat_import_and_api():
    from app.ingestion.load import ingest
    from app.main import app
    from fastapi.testclient import TestClient
    root=Path(os.getenv('CARGOMATCH_DATA_ROOT','/app/data'))
    ingest(root); result=ingest(root)
    assert result=={'changed':0,'deleted':0,'providers':90}  # 30 v1 + 60 v2 synthetic providers
    client=TestClient(app)
    assert client.get('/api/v1/reference/cargo').status_code==200
    response=client.get('/api/v1/providers?mode=synthetic&limit=100')
    assert response.status_code==200 and len(response.json())==84  # 90 minus 3 inactive, 3 pending review
    assert all(p['data_status']=='synthetic' for p in response.json())
    assert client.get('/api/v1/providers/PRV-S-0030').status_code==404
    assert client.get('/api/v1/providers/PRV-S-0001').json()['vehicle']


def test_shipment_api_contract():
    """Phase 3.1: create/retrieve round trip and structured rejection details."""
    from app.main import app
    from fastapi.testclient import TestClient
    client=TestClient(app); base='/api/v1/shipments'
    ok='Transport 2 servers from Guindy to Adyar. Each weighs 25 kg. 30 x 40 x 50 cm. Protective packing required.'
    preview=client.post(base+'/parse',json={'text':ok}).json()
    assert preview['status']=='validated' and preview['shipment']['total_weight_kg']==50
    created=client.post(base,json={'text':ok})
    assert created.status_code==201
    got=client.get(base+'/'+created.json()['shipment_id'])
    assert got.status_code==200 and got.json()['result']==created.json()['result']
    rejected=client.post(base,json={'text':'Move 3 monitors from Velachery to Anna Nagar'})
    err=rejected.json()['error']
    assert rejected.status_code==422 and err['code']=='SHIPMENT_NOT_VALIDATED'
    assert err['details'][0]['status']=='clarification_required' and err['details'][0]['clarifications']
    missing=client.get(base+'/does-not-exist')
    assert missing.status_code==404 and missing.json()['error']['code']=='SHIPMENT_NOT_FOUND'
    assert client.post(base+'/parse',json={'text':'x','fields':{'quantity':-1}}).status_code==422


def test_recommendation_api_contract():
    """Phase 4: ranked run is persisted, retrievable, deterministic for a fixed as_of, and explains exclusions."""
    from app.main import app
    from fastapi.testclient import TestClient
    client=TestClient(app)
    text='Move 2 servers from Egmore to T Nagar. Each weighs 25 kg. 30 x 40 x 50 cm. Enclosed transport required.'
    sid=client.post('/api/v1/shipments',json={'text':text}).json()['shipment_id']
    body={'shipment_id':sid,'mode':'synthetic','as_of':'2026-12-01'}
    first=client.post('/api/v1/providers/recommendations',json=body)
    assert first.status_code==201
    run=first.json()
    excluded={e['provider_id']:e['reasons'] for e in run['excluded']}
    assert excluded['PRV-S-0001']==['ENCLOSED_VEHICLE_UNAVAILABLE']
    assert all(e['provider_id']!='PRV-S-0001' for e in run['eligible'])
    again=client.post('/api/v1/providers/recommendations',json=body).json()
    strip=lambda r:{k:v for k,v in r.items() if k not in ('run_id','created_at','latency_ms')}
    assert strip(again)==strip(run)
    stored=client.get('/api/v1/recommendations/'+run['run_id'])
    assert stored.status_code==200 and strip(stored.json())==strip(run)
    real=client.post('/api/v1/providers/recommendations',json={'shipment_id':sid}).json()
    assert real['mode']=='real' and real['counts']['eligible']==0 and real['empty_state']
    assert client.post('/api/v1/providers/recommendations',json={'shipment_id':'nope'}).json()['error']['code']=='SHIPMENT_NOT_FOUND'
    assert client.get('/api/v1/recommendations/nope').json()['error']['code']=='RUN_NOT_FOUND'
    assert client.post('/api/v1/providers/recommendations',json={'shipment_id':sid,'strategy':'MAGIC'}).status_code==422
