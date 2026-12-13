"""Sign in to the coordinator workspace with the configured admin token."""
import secrets

from fastapi import APIRouter, Depends, Header, Request, Response
from redis.exceptions import RedisError

from app.core.accounts import TOKEN, redis_client, require_site_origin
from app.core.config import settings
from app.core.security import (ADMIN_COOKIE, ADMIN_SESSION_TTL, admin_session_key, admin_session_proof,
                               admin_sessions_unavailable, has_admin_session, require_admin_token)

router = APIRouter(prefix='/api/v1/admin/auth', tags=['admin'])


def cookie_options():
    return {'path': '/api/v1', 'httponly': True, 'samesite': 'strict',
            'secure': settings.frontend_origin.startswith('https://')}


@router.get('/session')
def session(request: Request):
    return {'authenticated': has_admin_session(request)}


@router.post('/sign-in', status_code=204, dependencies=[Depends(require_site_origin)])
def sign_in(request: Request, response: Response, authorization: str | None = Header(None)):
    require_admin_token(authorization)
    previous = request.cookies.get(ADMIN_COOKIE, '')
    token = secrets.token_urlsafe(32)
    try:
        with redis_client() as redis, redis.pipeline() as transaction:
            if TOKEN.fullmatch(previous):
                transaction.delete(admin_session_key(previous))
            transaction.setex(admin_session_key(token), ADMIN_SESSION_TTL, admin_session_proof(token))
            transaction.execute()
    except RedisError as exc:
        raise admin_sessions_unavailable() from exc
    response.set_cookie(ADMIN_COOKIE, token, max_age=ADMIN_SESSION_TTL, **cookie_options())


@router.post('/sign-out', status_code=204, dependencies=[Depends(require_site_origin)])
def sign_out(request: Request, response: Response):
    token = request.cookies.get(ADMIN_COOKIE, '')
    if TOKEN.fullmatch(token):
        try:
            with redis_client() as redis:
                redis.delete(admin_session_key(token))
        except RedisError as exc:
            raise admin_sessions_unavailable() from exc
    response.delete_cookie(ADMIN_COOKIE, **cookie_options())
