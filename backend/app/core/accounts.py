import hashlib
import re

from fastapi import Depends, HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import or_, select

from app.core.config import settings
from app.db.account_models import account
from app.db.recommendation_models import recommendation_run
from app.db.session import engine
from app.db.shipment_models import shipment

SESSION_COOKIE = 'cm_session'
SESSION_TTL = 7 * 24 * 60 * 60
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


def redis_client():
    return Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)


def session_key(token):
    return 'cargomatch:session:' + hashlib.sha256(token.encode()).hexdigest()


def require_site_origin(request: Request):
    if request.headers.get('origin') != settings.frontend_origin.rstrip('/'):
        raise HTTPException(403, detail={'code': 'ACCOUNT_ORIGIN', 'message': 'Invalid request origin.'})


def current_account(request: Request):
    token = request.cookies.get(SESSION_COOKIE, '')
    if not TOKEN.fullmatch(token):
        return None
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        require_site_origin(request)
    try:
        with redis_client() as redis:
            subject = redis.get(session_key(token))
    except RedisError as exc:
        raise HTTPException(503, detail={'code': 'ACCOUNT_UNAVAILABLE', 'message': 'Sign-in services are temporarily unavailable.'}) from exc
    if subject:
        with engine.connect() as c:
            return c.execute(select(account).where(account.c.google_subject == subject)).mappings().first()
    return None


def signed_in(user=Depends(current_account)):
    if user is None:
        raise HTTPException(401, detail={'code': 'SIGN_IN_REQUIRED', 'message': 'Sign in with Google to open your dashboard.'})
    return user


def owner_id(user):
    return user['google_subject'] if user else None


def visible(owner, user):
    return or_(owner.is_(None), owner == owner_id(user))


def require_shipment_access(connection, shipment_id, user):
    allowed = connection.execute(select(shipment.c.shipment_id).where(
        shipment.c.shipment_id == shipment_id, visible(shipment.c.owner_id, user))).scalar_one_or_none()
    if allowed is None:
        raise HTTPException(404, detail={'code': 'SHIPMENT_NOT_FOUND', 'message': 'Shipment not found.'})


def require_run_access(connection, run_id, user):
    allowed = connection.execute(select(recommendation_run.c.run_id).join(shipment).where(
        recommendation_run.c.run_id == run_id, visible(shipment.c.owner_id, user))).scalar_one_or_none()
    if allowed is None:
        raise HTTPException(404, detail={'code': 'RUN_NOT_FOUND', 'message': 'Recommendation run not found.'})
