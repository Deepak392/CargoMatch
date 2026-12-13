import hashlib
import json
import logging

from pywebpush import WebPushException, webpush
from requests import RequestException, Session
from sqlalchemy import delete, select

from app.core.config import settings
from app.db.request_models import push_subscription, transport_request
from app.db.session import engine

log = logging.getLogger(__name__)


class PushSession(Session):
    def request(self, *args, **kwargs):
        return super().request(*args, **{**kwargs, 'allow_redirects': False})


def public_key():
    if settings.vapid_private_key and settings.vapid_public_key and settings.vapid_subject:
        return settings.vapid_public_key
    return None


def fingerprint(endpoint):
    return hashlib.sha256(endpoint.encode()).hexdigest()


def deliver(row, message):
    try:
        with PushSession() as session:
            response = webpush(row['subscription'], json.dumps({'message': message}),
                               vapid_private_key=settings.vapid_private_key,
                               vapid_claims={'sub': settings.vapid_subject},
                               ttl=900, timeout=5, requests_session=session)
        return 200 <= response.status_code < 300
    except WebPushException as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status in (404, 410):
            with engine.begin() as connection:
                connection.execute(delete(push_subscription).where(
                    push_subscription.c.endpoint_hash == row['endpoint_hash'],
                    push_subscription.c.owner_id == row['owner_id'],
                    push_subscription.c.created_at == row['created_at'],
                ))
        log.info('Browser push rejected with status %s', status)
    except (RequestException, ValueError):
        log.warning('Browser push delivery failed')
    return False


def notify_request(reference, message):
    if not public_key():
        return
    with engine.connect() as connection:
        rows = connection.execute(select(push_subscription).join(
            transport_request, transport_request.c.owner_id == push_subscription.c.owner_id,
        ).where(transport_request.c.reference == reference).order_by(
            push_subscription.c.created_at.desc()).limit(10)).mappings().all()
    for row in rows:
        deliver(row, message)
