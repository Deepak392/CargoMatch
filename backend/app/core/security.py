"""Authorization for admin API tokens and browser sessions."""
import hashlib
import hmac

from fastapi import Header, HTTPException, Request
from redis.exceptions import RedisError

from app.core.accounts import TOKEN, redis_client, require_site_origin
from app.core.config import settings

ADMIN_COOKIE = 'cm_admin_session'
ADMIN_SESSION_TTL = 3600


def require_admin_configured():
    if not settings.admin_token:
        raise HTTPException(503, detail={'code': 'ADMIN_DISABLED', 'message': 'Admin operations are disabled (ADMIN_TOKEN not set).'})


def require_admin_token(authorization):
    require_admin_configured()
    scheme, _, token = (authorization or '').partition(' ')
    if scheme.lower() != 'bearer' or not hmac.compare_digest(token.encode(), settings.admin_token.encode()):
        raise HTTPException(401, detail={'code': 'UNAUTHORIZED', 'message': 'Admin token required.'})


def admin_session_key(token):
    return 'cargomatch:admin-session:' + hashlib.sha256(token.encode()).hexdigest()


def admin_session_proof(token):
    return hmac.new(settings.admin_token.encode(), token.encode(), 'sha256').hexdigest()


def admin_sessions_unavailable():
    return HTTPException(503, detail={'code': 'ADMIN_SESSION_UNAVAILABLE',
                                      'message': 'Admin sign-in is temporarily unavailable.'})


def has_admin_session(request):
    token = request.cookies.get(ADMIN_COOKIE, '')
    if not settings.admin_token or not TOKEN.fullmatch(token):
        return False
    try:
        with redis_client() as redis:
            proof = redis.get(admin_session_key(token))
    except RedisError as exc:
        raise admin_sessions_unavailable() from exc
    return bool(proof and hmac.compare_digest(proof, admin_session_proof(token)))


def require_admin(request: Request, authorization: str | None = Header(None)):
    if authorization is not None:
        require_admin_token(authorization)
        return
    require_admin_configured()
    if not has_admin_session(request):
        raise HTTPException(401, detail={'code': 'UNAUTHORIZED', 'message': 'Sign in to continue.'})
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        require_site_origin(request)
