import base64
from datetime import datetime, timezone
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.core.accounts import signed_in
from app.db.request_models import push_subscription as subscriptions
from app.db.session import engine
from app.requests import push

router = APIRouter(prefix='/api/v1/dashboard/push', tags=['dashboard'])


class PushEndpoint(BaseModel):
    endpoint: str = Field(max_length=2048, pattern=r'^https://[^\s\\]+$')

    @field_validator('endpoint')
    @classmethod
    def browser_service_only(cls, value):
        url = urlsplit(value)
        host = url.hostname or ''
        # The application makes outbound requests only to recognized browser push services.
        known = (host == 'fcm.googleapis.com' or host == 'updates.push.services.mozilla.com'
                 or host.endswith('.push.apple.com') or host.endswith('.notify.windows.com'))
        if not known or url.netloc != host or not url.path.strip('/') or url.fragment:
            raise ValueError('Unsupported browser push service.')
        return value


class PushKeys(BaseModel):
    auth: str = Field(pattern=r'^[A-Za-z0-9_-]{22}$')
    p256dh: str = Field(pattern=r'^[A-Za-z0-9_-]{87}$')

    @field_validator('p256dh')
    @classmethod
    def valid_point(cls, value):
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.urlsafe_b64decode(value + '='))
        return value


class BrowserSubscription(PushEndpoint):
    keys: PushKeys


@router.get('')
def settings(user=Depends(signed_in)):
    with engine.connect() as connection:
        endpoints = connection.execute(select(subscriptions.c.endpoint_hash).where(
            subscriptions.c.owner_id == user['google_subject'])).scalars().all()
    return {'public_key': push.public_key(), 'registered': endpoints}


@router.post('/subscribe', status_code=204)
def subscribe(body: BrowserSubscription, user=Depends(signed_in)):
    if not push.public_key():
        raise HTTPException(503, detail={'code': 'PUSH_UNAVAILABLE', 'message': 'Browser notifications are unavailable.'})
    values = {'owner_id': user['google_subject'], 'created_at': datetime.now(timezone.utc),
              'subscription': body.model_dump()}
    with engine.begin() as connection:
        stmt = insert(subscriptions).values(endpoint_hash=push.fingerprint(body.endpoint), **values)
        connection.execute(stmt.on_conflict_do_update(index_elements=[subscriptions.c.endpoint_hash], set_=values))


@router.post('/unsubscribe', status_code=204)
def unsubscribe(body: PushEndpoint, user=Depends(signed_in)):
    with engine.begin() as connection:
        connection.execute(delete(subscriptions).where(
            subscriptions.c.endpoint_hash == push.fingerprint(body.endpoint), subscriptions.c.owner_id == user['google_subject']))


@router.post('/test', status_code=204)
def test_notification(body: PushEndpoint, user=Depends(signed_in)):
    if not push.public_key():
        raise HTTPException(503, detail={'code': 'PUSH_UNAVAILABLE', 'message': 'Browser notifications are unavailable.'})
    with engine.connect() as connection:
        row = connection.execute(select(subscriptions).where(
            subscriptions.c.endpoint_hash == push.fingerprint(body.endpoint),
            subscriptions.c.owner_id == user['google_subject'])).mappings().first()
    if row is None or not push.deliver(row, 'Browser notifications are enabled on this device.'):
        raise HTTPException(409, detail={'code': 'PUSH_NOT_DELIVERED', 'message': 'The notification could not be sent. Try enabling notifications again.'})
