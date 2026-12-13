"""Phase 7: transport request state machine (D-03), privacy masking, admin auth; API tests opt-in (live DB)."""
import os

import pytest

from app.requests.service import ALPHABET, LABELS, NEEDS_EVIDENCE, TRANSITIONS, mask, new_reference

live = pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires migrated local database')


def test_state_machine_is_closed_and_terminal():
    assert set(TRANSITIONS) == set(LABELS)
    assert all(t <= set(TRANSITIONS) for t in TRANSITIONS.values())
    assert TRANSITIONS['CLOSED'] == set()
    assert 'BOOKING_CONFIRMED' not in TRANSITIONS['SUBMITTED'] | TRANSITIONS['UNDER_REVIEW']  # must be accepted first
    assert NEEDS_EVIDENCE == {'PROVIDER_ACCEPTED', 'BOOKING_CONFIRMED'}


def test_every_status_reachable_from_submitted():
    seen, todo = set(), ['SUBMITTED']
    while todo:
        s = todo.pop()
        if s not in seen:
            seen.add(s); todo += list(TRANSITIONS[s])
    assert seen == set(TRANSITIONS)


def test_reference_format():
    refs = {new_reference() for _ in range(500)}
    assert len(refs) == 500 and all(r.startswith('CM-') and len(r) == 11 and set(r[3:]) <= set(ALPHABET) for r in refs)


def test_contact_is_masked():
    m = mask({'name': 'Deepak', 'email': 'deepak@example.com', 'phone': '+91 98765 43210'})
    assert m == {'name': 'D…', 'email': 'd…@example.com', 'phone': '…210'}
    assert mask(None) is None


# ---------------- API ----------------
@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.config import settings
    from app.main import app
    monkeypatch.setattr(settings, 'admin_token', 'test-admin-token')
    with TestClient(app) as c:
        yield c


def run(c, min_eligible=1):
    sid = c.post('/api/v1/shipments', json={'text': 'Move 2 servers from Guindy to Adyar. Each weighs 25 kg. '
                                                    '60 x 45 x 20 cm. Shock protection required.'}).json()['shipment_id']
    result = c.post('/api/v1/providers/recommendations', json={'shipment_id': sid}).json()
    if len(result['eligible']) < min_eligible:
        pytest.skip('requires a published provider eligible for this shipment')
    return result


ADMIN = {'Authorization': 'Bearer test-admin-token'}


@live
def test_request_lifecycle(client):
    r = run(client)
    pid = r['eligible'][0]['provider_id']
    created = client.post('/api/v1/requests', json={'run_id': r['run_id'], 'provider_id': pid, 'consent': True,
                                                    'contact': {'name': 'Deepak', 'email': 'd@example.com'}})
    assert created.status_code == 201
    ref = created.json()['reference']
    assert created.json()['status'] == 'SUBMITTED' and created.json()['contact'] == {'name': 'D…', 'email': 'd…@example.com'}
    lookup = f'/api/v1/admin/requests/{ref.lower()}'
    assert client.get(lookup).status_code == 401
    assert client.get(lookup, headers=ADMIN).json() == created.json()
    status = lambda s, note=None, h=ADMIN: client.post(f'/api/v1/requests/{ref}/status', json={'status': s, 'note': note}, headers=h)
    assert status('UNDER_REVIEW', h={}).status_code == 401
    assert status('UNDER_REVIEW', h={'Authorization': 'Bearer wrong'}).status_code == 401
    assert status('BOOKING_CONFIRMED').json()['error']['code'] == 'INVALID_TRANSITION'
    assert status('UNDER_REVIEW').status_code == 200
    assert status('PROVIDER_ACCEPTED', 'ok').json()['error']['code'] == 'EVIDENCE_NOTE_REQUIRED'
    assert status('PROVIDER_ACCEPTED', 'Confirmed by phone with dispatcher, 1 Dec').status_code == 200
    got = client.get(f'/api/v1/requests/{ref.lower()}').json()
    assert [h['status'] for h in got['history']] == ['SUBMITTED', 'UNDER_REVIEW', 'PROVIDER_ACCEPTED']
    assert got['next_statuses'] == ['BOOKING_CONFIRMED', 'CLOSED']


@live
def test_request_rules(client):
    r = run(client)
    post = lambda body: client.post('/api/v1/requests', json={'run_id': r['run_id'], **body})
    if r['excluded']:
        assert post({'provider_id': r['excluded'][0]['provider_id']}).json()['error']['code'] == 'PROVIDER_EXCLUDED'
    assert post({'provider_id': 'PRV-S-9999'}).json()['error']['code'] == 'PROVIDER_NOT_IN_RUN'
    if r['unconfirmed']:
        u = r['unconfirmed'][0]['provider_id']
        assert post({'provider_id': u}).json()['error']['code'] == 'UNCONFIRMED_NOT_ACKNOWLEDGED'
        assert post({'provider_id': u, 'acknowledge_unconfirmed': True}).json()['provider_outcome'] == 'unconfirmed'
    pid = r['eligible'][0]['provider_id']
    assert post({'provider_id': pid, 'contact': {'email': 'a@b.co'}}).status_code == 422      # no consent
    assert post({'provider_id': pid, 'contact': {'email': 'not-an-email'}, 'consent': True}).status_code == 422
    assert client.post('/api/v1/requests', json={'run_id': 'nope', 'provider_id': pid}).status_code == 404
    assert client.get('/api/v1/requests/CM-XXXXXXXX').status_code == 404


@live
def test_admin_disabled_without_token(client, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, 'admin_token', '')
    assert client.post('/api/v1/requests/CM-XXXXXXXX/status', json={'status': 'CLOSED'}, headers=ADMIN).status_code == 503
