"""Verify browser admin sessions against Redis without creating shipment records."""
import os
import secrets

import pytest
from fastapi.testclient import TestClient

from app.core.accounts import read_account_state, revoke_account_state
from app.core.config import settings
from app.core.security import ADMIN_COOKIE, admin_session_key
from app.main import app


@pytest.mark.skipif(os.getenv('CARGOMATCH_LIVE_TESTS') != '1', reason='requires Redis')
def test_admin_sign_in_rotation_origin_and_sign_out(monkeypatch):
    admin_token = secrets.token_urlsafe(32)
    monkeypatch.setattr(settings, 'admin_token', admin_token)
    origin = {'Origin': settings.frontend_origin}
    auth = '/api/v1/admin/auth'
    dispatch = '/api/v1/admin/dispatch'
    seen = []
    try:
        with TestClient(app) as browser, TestClient(app) as guest:
            attempt = lambda token: browser.post(auth + '/sign-in', headers={**origin, 'Authorization': 'Bearer ' + token})
            assert browser.get(auth + '/session').json() == {'authenticated': False}
            assert browser.get(dispatch).status_code == 401
            assert attempt('incorrect').status_code == 401
            assert ADMIN_COOKIE not in browser.cookies
            assert browser.post(auth + '/sign-in', headers={'Authorization': 'Bearer ' + admin_token}).status_code == 403

            reply = attempt(admin_token)
            assert reply.status_code == 204
            assert reply.headers['cache-control'] == 'no-store'
            assert 'httponly' in reply.headers['set-cookie'].lower()
            assert 'samesite=strict' in reply.headers['set-cookie'].lower()
            seen.append(browser.cookies[ADMIN_COOKIE])
            assert browser.get(auth + '/session').json() == {'authenticated': True}
            assert browser.post(dispatch + '/preview').status_code == 403
            assert browser.post(dispatch + '/preview', headers=origin).status_code == 200
            assert browser.get('/api/v1/auth/session').json()['user'] is None

            assert attempt(admin_token).status_code == 204
            seen.append(browser.cookies[ADMIN_COOKIE])
            assert seen[0] != seen[1]
            assert guest.get(dispatch, headers={'Cookie': f'{ADMIN_COOKIE}={seen[0]}'}).status_code == 401
            assert read_account_state(admin_session_key(seen[1])) is not None
            assert browser.post(auth + '/sign-out', headers=origin).status_code == 204
            assert browser.get(dispatch).status_code == 401
            assert guest.get(dispatch, headers={'Cookie': f'{ADMIN_COOKIE}={seen[1]}'}).status_code == 401

            assert attempt(admin_token).status_code == 204
            seen.append(browser.cookies[ADMIN_COOKIE])
            monkeypatch.setattr(settings, 'admin_token', secrets.token_urlsafe(32))
            assert browser.get(dispatch).status_code == 401
    finally:
        for token in seen:
            revoke_account_state(admin_session_key(token))
