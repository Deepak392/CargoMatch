import hashlib
import re
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.account_models import account, account_state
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


def save_account_state(key, value, ttl, replace_key=None):
    if settings.cloud_demo_database_url:
        now = datetime.now(timezone.utc)
        with engine.begin() as c:
            c.execute(account_state.delete().where(or_(account_state.c.expires_at <= now,
                                                       account_state.c.key == replace_key)))
            c.execute(account_state.insert().values(key=key, value=value, expires_at=now + timedelta(seconds=ttl)))
        return
    with redis_client() as redis, redis.pipeline() as transaction:
        if replace_key:
            transaction.delete(replace_key)
        transaction.setex(key, ttl, value)
        transaction.execute()


def read_account_state(key):
    if settings.cloud_demo_database_url:
        with engine.connect() as c:
            return c.execute(select(account_state.c.value).where(
                account_state.c.key == key, account_state.c.expires_at > datetime.now(timezone.utc)
            )).scalar_one_or_none()
    with redis_client() as redis:
        return redis.get(key)


def consume_account_state(key):
    if settings.cloud_demo_database_url:
        with engine.begin() as c:
            return c.execute(account_state.delete().where(
                account_state.c.key == key, account_state.c.expires_at > datetime.now(timezone.utc)
            ).returning(account_state.c.value)).scalar_one_or_none()
    with redis_client() as redis:
        return redis.getdel(key)


def revoke_account_state(key):
    if settings.cloud_demo_database_url:
        with engine.begin() as c:
            c.execute(account_state.delete().where(account_state.c.key == key))
        return
    with redis_client() as redis:
        redis.delete(key)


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
        if settings.cloud_demo_database_url:
            with engine.connect() as c:
                return c.execute(select(account).join(account_state, account_state.c.value == account.c.google_subject)
                                 .where(account_state.c.key == session_key(token),
                                        account_state.c.expires_at > datetime.now(timezone.utc))).mappings().first()
        with redis_client() as redis:
            subject = redis.get(session_key(token))
    except (RedisError, SQLAlchemyError) as exc:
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
