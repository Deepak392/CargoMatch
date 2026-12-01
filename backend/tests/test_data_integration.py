"""Opt-in live checks; use only the local development database."""
import os
from pathlib import Path
import pytest
pytestmark=pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS')!='1',reason='requires migrated local database')
def test_repeat_import_and_api():
    from app.ingestion.load import ingest
    from app.main import app
    from fastapi.testclient import TestClient
    root=Path('/app/data')
    ingest(root); result=ingest(root)
    assert result=={'changed':0,'deleted':0,'providers':30}
    client=TestClient(app)
    assert client.get('/api/v1/reference/cargo').status_code==200
    response=client.get('/api/v1/providers?mode=synthetic')
    assert response.status_code==200 and len(response.json())==28
    assert all(p['data_status']=='synthetic' for p in response.json())
    assert client.get('/api/v1/providers/PRV-S-0030').status_code==404
    assert client.get('/api/v1/providers/PRV-S-0001').json()['vehicle']
