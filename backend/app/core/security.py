"""Admin bearer-token check (FR-AUTH-01). Constant-time comparison; disabled when ADMIN_TOKEN is empty."""
import hmac

from fastapi import Header, HTTPException

from app.core.config import settings


def require_admin(authorization: str | None = Header(None)):
    if not settings.admin_token:
        raise HTTPException(503, detail={'code': 'ADMIN_DISABLED', 'message': 'Admin operations are disabled (ADMIN_TOKEN not set).'})
    scheme, _, token = (authorization or '').partition(' ')
    if scheme.lower() != 'bearer' or not hmac.compare_digest(token.encode(), settings.admin_token.encode()):
        raise HTTPException(401, detail={'code': 'UNAUTHORIZED', 'message': 'Admin token required.'})
