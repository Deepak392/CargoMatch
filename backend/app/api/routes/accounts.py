"""Google OpenID Connect and the signed-in requester dashboard."""
import base64
import hashlib
import hmac
import json
import logging
import secrets
from functools import partial
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.accounts import (SESSION_COOKIE, SESSION_TTL, TOKEN, current_account,
                               owner_id, redis_client, require_site_origin, session_key, signed_in)
from app.core.config import settings
from app.db.account_models import account
from app.db.data_models import locality, provider
from app.db.recommendation_models import recommendation_run
from app.db.request_models import transport_request
from app.db.session import engine
from app.db.shipment_models import shipment
from app.requests.service import LABELS

router = APIRouter(prefix='/api/v1', tags=['accounts'])
AUTH_COOKIE = 'cm_google_state'
AUTH_PATH = '/api/v1/auth/google'
API_PATH = '/api/v1'
AUTH_TTL = 600
GOOGLE_AUTHORIZE = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token'
# Google can timestamp a newly issued ID token a few seconds ahead of the local API.
GOOGLE_TOKEN_CLOCK_SKEW = 5
log = logging.getLogger(__name__)


def cookie_options(path):
    return {'path': path, 'httponly': True, 'samesite': 'lax',
            'secure': settings.google_redirect_uri.startswith('https://')}


def dashboard_redirect(error=None):
    url = settings.frontend_origin.rstrip('/') + '/dashboard'
    if error:
        url += '?' + urlencode({'sign_in': error})
    response = RedirectResponse(url, status_code=303, headers={'Referrer-Policy': 'no-referrer'})
    response.delete_cookie(AUTH_COOKIE, **cookie_options(AUTH_PATH))
    return response


def sign_in_failed(request: Request, reason: str, outcome='failed'):
    log.warning('Google sign-in failed (%s). Request ID %s.', reason, request.state.correlation_id)
    return dashboard_redirect(outcome)


@router.get('/auth/session')
def session(user=Depends(current_account)):
    return {'google_enabled': settings.google_sign_in_enabled,
            'user': {'email': user['email'], 'name': user['name']} if user else None}


@router.get('/auth/google/start')
def start_google():
    if not settings.google_sign_in_enabled:
        return dashboard_redirect('unavailable')
    state, verifier, nonce = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    try:
        with redis_client() as redis:
            redis.setex('cargomatch:oauth:' + state, AUTH_TTL, json.dumps({'verifier': verifier, 'nonce': nonce}))
    except RedisError:
        return dashboard_redirect('unavailable')
    params = {'client_id': settings.google_client_id, 'redirect_uri': settings.google_redirect_uri,
              'response_type': 'code', 'scope': 'openid email profile', 'state': state, 'nonce': nonce,
              'code_challenge': challenge, 'code_challenge_method': 'S256', 'prompt': 'select_account'}
    response = RedirectResponse(GOOGLE_AUTHORIZE + '?' + urlencode(params), status_code=303)
    response.set_cookie(AUTH_COOKIE, state, max_age=AUTH_TTL, **cookie_options(AUTH_PATH))
    return response


def verify_google(code, attempt):
    response = httpx.post(GOOGLE_TOKEN, data={
        'code': code, 'client_id': settings.google_client_id, 'client_secret': settings.google_client_secret,
        'redirect_uri': settings.google_redirect_uri, 'grant_type': 'authorization_code',
        'code_verifier': attempt['verifier'],
    }, timeout=10)
    response.raise_for_status()
    claims = id_token.verify_oauth2_token(response.json()['id_token'], partial(GoogleRequest(), timeout=10),
                                         audience=settings.google_client_id,
                                         clock_skew_in_seconds=GOOGLE_TOKEN_CLOCK_SKEW)
    subject, email = claims.get('sub'), claims.get('email')
    if (claims.get('nonce') != attempt['nonce'] or claims.get('email_verified') is not True
            or not isinstance(subject, str) or not subject or not isinstance(email, str) or not email):
        raise ValueError('Invalid identity claims')
    return {'google_subject': subject, 'email': email, 'name': claims.get('name') or ''}


@router.get('/auth/google/callback')
def complete_google(request: Request, state: str = '', code: str = '', error: str = ''):
    if not settings.google_sign_in_enabled:
        return dashboard_redirect('unavailable')
    cookie = request.cookies.get(AUTH_COOKIE, '')
    if not TOKEN.fullmatch(state) or not TOKEN.fullmatch(cookie) or not hmac.compare_digest(state, cookie):
        return dashboard_redirect('expired')
    try:
        with redis_client() as redis:
            raw_attempt = redis.getdel('cargomatch:oauth:' + state)
    except RedisError:
        return dashboard_redirect('unavailable')
    if not raw_attempt:
        return dashboard_redirect('expired')
    if error == 'access_denied':
        return dashboard_redirect('cancelled')
    if error or not code:
        return sign_in_failed(request, 'authorization response lacked a code')
    try:
        profile = verify_google(code, json.loads(raw_attempt))
    except httpx.HTTPStatusError as exc:
        try:
            body = exc.response.json()
        except ValueError:
            body = None
        error_code = body.get('error') if isinstance(body, dict) else None
        if error_code == 'invalid_grant':
            return sign_in_failed(request, 'Google rejected the authorization code', 'expired')
        if exc.response.status_code >= 500 or error_code in ('invalid_client', 'unauthorized_client', 'redirect_uri_mismatch'):
            return sign_in_failed(request, 'token exchange or OAuth configuration unavailable', 'unavailable')
        return sign_in_failed(request, f'token exchange returned HTTP {exc.response.status_code}')
    except (httpx.RequestError, TransportError):
        return sign_in_failed(request, 'Google endpoint unreachable', 'unavailable')
    except (GoogleAuthError, ValueError, KeyError, TypeError):
        return sign_in_failed(request, 'Google identity token validation failed')

    stmt = insert(account).values(**profile)
    with engine.begin() as c:
        c.execute(stmt.on_conflict_do_update(index_elements=[account.c.google_subject],
                                            set_={'email': stmt.excluded.email, 'name': stmt.excluded.name}))
    token = secrets.token_urlsafe(32)
    old_token = request.cookies.get(SESSION_COOKIE, '')
    try:
        with redis_client() as redis, redis.pipeline() as transaction:
            if TOKEN.fullmatch(old_token):
                transaction.delete(session_key(old_token))
            transaction.setex(session_key(token), SESSION_TTL, profile['google_subject'])
            transaction.execute()
    except RedisError:
        return dashboard_redirect('unavailable')
    response = dashboard_redirect()
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_TTL, **cookie_options(API_PATH))
    return response


@router.post('/auth/sign-out', status_code=204, dependencies=[Depends(require_site_origin)])
def sign_out(request: Request):
    token = request.cookies.get(SESSION_COOKIE, '')
    if TOKEN.fullmatch(token):
        try:
            with redis_client() as redis:
                redis.delete(session_key(token))
        except RedisError as exc:
            raise HTTPException(503, detail={'code': 'ACCOUNT_UNAVAILABLE', 'message': 'Could not sign out. Try again.'}) from exc
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, **cookie_options(API_PATH))
    return response


@router.get('/dashboard')
def dashboard(user=Depends(signed_in)):
    subject = owner_id(user)
    pickup = locality.alias('dashboard_pickup')
    delivery = locality.alias('dashboard_delivery')
    fields = shipment.c.result['shipment']
    latest_run = select(recommendation_run.c.run_id).where(recommendation_run.c.shipment_id == shipment.c.shipment_id
        ).order_by(recommendation_run.c.created_at.desc(), recommendation_run.c.run_id.desc()).limit(1).scalar_subquery()
    searches = select(shipment.c.shipment_id, shipment.c.created_at, latest_run.label('run_id'),
                      fields['cargo_category'].as_string().label('cargo'),
                      pickup.c.name.label('pickup'), delivery.c.name.label('delivery')).select_from(
        shipment.outerjoin(pickup, pickup.c.locality_id == fields['pickup_locality_id'].as_string())
        .outerjoin(delivery, delivery.c.locality_id == fields['destination_locality_id'].as_string())
    ).where(shipment.c.owner_id == subject).order_by(shipment.c.created_at.desc(), shipment.c.shipment_id.desc()).limit(10)
    requests = select(transport_request.c.reference, transport_request.c.status, transport_request.c.updated_at,
                      provider.c.name.label('provider_name')).select_from(
        transport_request.outerjoin(provider, provider.c.provider_id == transport_request.c.provider_id)
    ).where(transport_request.c.owner_id == subject).order_by(transport_request.c.updated_at.desc(), transport_request.c.reference).limit(10)
    with engine.connect() as c:
        return {'searches': [dict(row) for row in c.execute(searches).mappings()],
                'requests': [{**row, 'status_label': LABELS[row['status']]} for row in c.execute(requests).mappings()]}
