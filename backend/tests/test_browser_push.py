import base64
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import ValidationError
from requests import Response

from app.api.routes.push import BrowserSubscription, PushEndpoint
from app.core.config import settings
from app.requests import push


@pytest.mark.parametrize('endpoint', [
    'http://fcm.googleapis.com/send/example',
    'https://fcm.googleapis.com@127.0.0.1/send/example',
    'https://fcm.googleapis.com:444/send/example',
    'https://web.push.apple.com.example.net/send/example',
    'https://web.push.apple.com\\@127.0.0.1/send/example',
])
def test_push_rejects_arbitrary_destinations(endpoint):
    with pytest.raises(ValidationError):
        PushEndpoint(endpoint=endpoint)


def test_push_sends_encrypted_payload_with_local_key_format(monkeypatch):
    app_key = ec.generate_private_key(ec.SECP256R1())
    private_bytes = app_key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption())
    monkeypatch.setattr(settings, 'vapid_private_key', encode(private_bytes))
    monkeypatch.setattr(settings, 'vapid_subject', 'https://pilot.example.com')
    browser_key = ec.generate_private_key(ec.SECP256R1()).public_key()
    endpoint = 'https://web.push.apple.com/QXYZ'
    subscription = BrowserSubscription(endpoint=endpoint, keys={
        'auth': encode(b'a' * 16),
        'p256dh': encode(browser_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)),
    })
    calls = []

    def send(self, method, url, **kwargs):
        calls.append(url)
        assert method == 'POST'
        assert kwargs['allow_redirects'] is False
        assert kwargs['headers']['authorization'].startswith('vapid ')
        assert b'Private message' not in kwargs['data']
        response = Response()
        response.status_code = 201
        response._content = b''
        return response

    monkeypatch.setattr('requests.Session.request', send)
    row = {'subscription': subscription.model_dump(), 'endpoint_hash': push.fingerprint(endpoint),
           'owner_id': 'test', 'created_at': datetime.now(timezone.utc)}
    assert push.deliver(row, 'Private message')
    assert calls == [endpoint]


def encode(data):
    return base64.urlsafe_b64encode(data).decode().rstrip('=')
