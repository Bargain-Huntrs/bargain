import base64
import json
import time
import uuid
from unittest.mock import AsyncMock, patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.config import settings
from app.db.models import User
from app.routers.auth import get_current_user


def _signed_request(body: bytes):
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    timestamp = str(int(time.time()))
    signature = private_key.sign(timestamp.encode() + b"|" + body)
    return {
        "public_key": base64.b64encode(public_key).decode(),
        "headers": {
            "telnyx-timestamp": timestamp,
            "telnyx-signature-ed25519": base64.b64encode(signature).decode(),
        },
    }


def _inbound_event(text="STOP", phone="+15551234567"):
    return json.dumps({
        "data": {
            "event_type": "message.received",
            "id": "evt_test",
            "payload": {
                "from": {"phone_number": phone},
                "text": text,
            },
        }
    }).encode()


def _user(**overrides):
    user = User(
        id=uuid.uuid4(),
        email="sms@test.com",
        subscription_tier="hunter",
        phone_number="+15551234567",
        phone_verified=True,
        sms_deal_alerts=True,
        is_active=True,
    )
    for key, value in overrides.items():
        setattr(user, key, value)
    return user


def test_telnyx_stop_disables_sms_alerts(client, db_mock, monkeypatch):
    body = _inbound_event("STOP")
    signed = _signed_request(body)
    monkeypatch.setattr(settings, "TELNYX_PUBLIC_KEY", signed["public_key"])
    user = _user()
    db_mock.first_return_for(User, user)

    with patch("app.routers.notifications.send_plain_sms", new=AsyncMock(return_value=True)) as reply:
        resp = client.post("/api/v1/notifications/telnyx/webhook", content=body, headers=signed["headers"])

    assert resp.status_code == 200
    assert user.sms_deal_alerts is False
    reply.assert_awaited_once()


def test_telnyx_webhook_rejects_invalid_signature(client, monkeypatch):
    body = _inbound_event("STOP")
    monkeypatch.setattr(settings, "TELNYX_PUBLIC_KEY", _signed_request(body)["public_key"])
    resp = client.post(
        "/api/v1/notifications/telnyx/webhook",
        content=body,
        headers={"telnyx-timestamp": str(int(time.time())), "telnyx-signature-ed25519": "bad"},
    )
    assert resp.status_code == 403


def test_sms_preference_requires_verified_phone(client, db_mock, monkeypatch):
    from app.main import app

    user = _user(phone_verified=False, sms_deal_alerts=False)
    db_mock.first_return_for(User, user)
    monkeypatch.setattr(settings, "TELNYX_API_KEY", "key")
    monkeypatch.setattr(settings, "TELNYX_FROM_NUMBER", "+15550000000")
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        resp = client.put("/api/v1/notifications/preferences", json={"sms_deal_alerts": True})
    finally:
        app.dependency_overrides.pop(get_current_user, None)
    assert resp.status_code == 400
    assert user.sms_deal_alerts is False


def test_sms_preference_allows_paid_verified_phone(client, db_mock, monkeypatch):
    from app.main import app

    user = _user(sms_deal_alerts=False)
    db_mock.first_return_for(User, user)
    monkeypatch.setattr(settings, "TELNYX_API_KEY", "key")
    monkeypatch.setattr(settings, "TELNYX_FROM_NUMBER", "+15550000000")
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        resp = client.put("/api/v1/notifications/preferences", json={"sms_deal_alerts": True})
    finally:
        app.dependency_overrides.pop(get_current_user, None)
    assert resp.status_code == 200
    assert user.sms_deal_alerts is True
    assert resp.json()["sms_deal_alerts"] is True
