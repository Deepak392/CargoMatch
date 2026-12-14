"""Account access and the Google callback with the external exchange mocked."""
import os
import secrets
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.api.routes import accounts
from app.core.config import settings
from app.db.account_models import account
from app.db.data_models import provider
from app.db.recommendation_models import recommendation_run
from app.db.request_models import transport_request
from app.db.session import engine
from app.db.shipment_models import shipment
from app.main import app

LIVE = pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires migrated PostgreSQL and Redis')
SHIPMENT = {'text': 'Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 60 x 45 x 20 cm.'}
ORIGIN = {'Origin': settings.frontend_origin.rstrip('/')}


def test_guest_dashboard_and_unconfigured_google(monkeypatch):
    monkeypatch.setattr(settings, 'google_client_id', '')
    with TestClient(app) as client:
        assert client.get('/api/v1/auth/session').json() == {'google_enabled': False, 'user': None}
        assert client.get('/api/v1/dashboard').status_code == 401
        start = client.get('/api/v1/auth/google/start', follow_redirects=False)
        assert start.status_code == 303 and start.headers['location'].endswith('/dashboard?sign_in=unavailable')


def test_google_identity_requires_verified_email_and_matching_nonce(monkeypatch):
    nonce = 'expected-nonce'
    monkeypatch.setattr(accounts.httpx, 'post', lambda *args, **kwargs: TokenResponse())
    claims = {'sub': 'stable-subject', 'email': 'user@example.com', 'email_verified': True, 'nonce': nonce}
    def verify(*args, audience, clock_skew_in_seconds):
        assert audience == settings.google_client_id
        assert clock_skew_in_seconds == 5
        return claims

    monkeypatch.setattr(accounts.id_token, 'verify_oauth2_token', verify)
    assert accounts.verify_google('dummy-code', {'nonce': nonce, 'verifier': 'test'})['google_subject'] == 'stable-subject'
    with pytest.raises(ValueError):
        accounts.verify_google('dummy-code', {'nonce': 'different', 'verifier': 'test'})
    claims['email_verified'] = False
    with pytest.raises(ValueError):
        accounts.verify_google('dummy-code', {'nonce': nonce, 'verifier': 'test'})


class TokenResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {'id_token': 'mock-token'}


@LIVE
@pytest.mark.parametrize(('google_error', 'outcome'), [('invalid_grant', 'expired'), ('invalid_client', 'unavailable')])
def test_google_exchange_error_has_a_retryable_outcome(monkeypatch, google_error, outcome):
    monkeypatch.setattr(settings, 'google_client_id', 'test-client')
    monkeypatch.setattr(settings, 'google_client_secret', 'test-secret')
    monkeypatch.setattr(accounts.httpx, 'post', lambda *args, **kwargs: httpx.Response(
        400, request=httpx.Request('POST', accounts.GOOGLE_TOKEN), json={'error': google_error}))
    with TestClient(app) as client:
        start = client.get('/api/v1/auth/google/start', follow_redirects=False)
        state = parse_qs(urlparse(start.headers['location']).query)['state'][0]
        response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test'},
                              follow_redirects=False)
        assert response.headers['location'].endswith('/dashboard?sign_in=' + outcome)
        assert accounts.SESSION_COOKIE not in client.cookies


@LIVE
def test_account_activity_is_private_and_sign_out_revokes_session(monkeypatch):
    monkeypatch.setattr(settings, 'google_client_id', 'test-client')
    monkeypatch.setattr(settings, 'google_client_secret', 'test-secret')
    admin_token = secrets.token_urlsafe(32)
    monkeypatch.setattr(settings, 'admin_token', admin_token)
    owners = [f'account-test-{uuid4()}' for _ in range(2)]
    monkeypatch.setattr(accounts, 'verify_google', lambda code, attempt: {
        'google_subject': code, 'email': f'{code}@example.com', 'name': 'Test account',
    })

    def sign_in(client, subject):
        start = client.get('/api/v1/auth/google/start', follow_redirects=False)
        params = parse_qs(urlparse(start.headers['location']).query)
        state = params['state'][0]
        assert params['code_challenge_method'] == ['S256']
        assert params['nonce'][0]
        bad = client.get('/api/v1/auth/google/callback', params={'state': 'bad', 'code': subject}, follow_redirects=False)
        assert bad.headers['location'].endswith('sign_in=expired')
        start = client.get('/api/v1/auth/google/start', follow_redirects=False)
        state = parse_qs(urlparse(start.headers['location']).query)['state'][0]
        callback = {'state': state, 'code': subject}
        good = client.get('/api/v1/auth/google/callback', params=callback, follow_redirects=False)
        assert good.headers['location'].endswith('/dashboard')
        replay = client.get('/api/v1/auth/google/callback', params=callback,
                            headers={'Cookie': f'{accounts.AUTH_COOKIE}={state}'}, follow_redirects=False)
        assert replay.headers['location'].endswith('sign_in=expired')
        assert client.get('/api/v1/auth/session').json()['user']['email'] == f'{subject}@example.com'

    try:
        with TestClient(app) as first, TestClient(app) as second, TestClient(app) as guest:
            sign_in(first, owners[0])
            sign_in(second, owners[1])
            assert first.get('/api/v1/dashboard').json() == {'searches': [], 'requests': []}
            saved = first.post('/api/v1/shipments', json=SHIPMENT, headers=ORIGIN)
            assert saved.status_code == 201, saved.text
            sid = saved.json()['shipment_id']
            assert first.get(f'/api/v1/shipments/{sid}').status_code == 200
            assert guest.get(f'/api/v1/shipments/{sid}').status_code == 404
            assert second.post('/api/v1/providers/recommendations', json={'shipment_id': sid}, headers=ORIGIN).status_code == 404
            run = first.post('/api/v1/providers/recommendations', json={'shipment_id': sid}, headers=ORIGIN).json()
            rid = run['run_id']
            assert second.get(f'/api/v1/recommendations/{rid}').status_code == 404
            with engine.begin() as c:
                pid = c.execute(select(provider.c.provider_id).limit(1)).scalar_one()
                result = c.execute(select(recommendation_run.c.result).where(recommendation_run.c.run_id == rid)).scalar_one()
                c.execute(update(recommendation_run).where(recommendation_run.c.run_id == rid)
                          .values(result={**result, 'eligible': [{'provider_id': pid}]}))
            reply = first.post('/api/v1/requests', json={'run_id': rid, 'provider_id': pid}, headers=ORIGIN)
            assert reply.status_code == 201, reply.text
            ref = reply.json()['reference']
            activity = first.get('/api/v1/dashboard').json()
            assert activity['searches'][0]['run_id'] == rid
            assert activity['searches'][0]['pickup'] == 'Guindy'
            assert activity['requests'][0]['reference'] == ref
            assert second.get('/api/v1/dashboard').json() == {'searches': [], 'requests': []}
            assert second.get(f'/api/v1/requests/{ref}').status_code == 404
            assert guest.get(f'/api/v1/requests/{ref}').status_code == 404
            assert first.get(f'/api/v1/requests/{ref}').status_code == 200
            assert guest.get(f'/api/v1/admin/requests/{ref}', headers={'Authorization': 'Bearer ' + admin_token}).status_code == 200
            assert first.post('/api/v1/auth/sign-out', headers={'Origin': 'https://elsewhere.example'}).status_code == 403
            token = first.cookies.get(accounts.SESSION_COOKIE)
            assert first.post('/api/v1/auth/sign-out', headers=ORIGIN).status_code == 204
            assert first.get('/api/v1/dashboard', headers={'Cookie': f'{accounts.SESSION_COOKIE}={token}'}).status_code == 401
            second.post('/api/v1/auth/sign-out', headers=ORIGIN)
    finally:
        with engine.begin() as c:
            c.execute(delete(transport_request).where(transport_request.c.owner_id.in_(owners)))
            shipments = select(shipment.c.shipment_id).where(shipment.c.owner_id.in_(owners))
            c.execute(delete(recommendation_run).where(recommendation_run.c.shipment_id.in_(shipments)))
            c.execute(delete(shipment).where(shipment.c.owner_id.in_(owners)))
            c.execute(delete(account).where(account.c.google_subject.in_(owners)))
