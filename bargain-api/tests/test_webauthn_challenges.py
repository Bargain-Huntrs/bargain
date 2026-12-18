"""WebAuthn challenge persistence and registration-start response shape."""
import json
import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import User, WebAuthnChallenge
from app.routers.auth import create_access_token
from app.services import webauthn_service
from app.services.webauthn_service import _pop_challenge, _store_challenge


@pytest.fixture
def sqlite_db():
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    try:
        yield db
    finally:
        db.close()


def test_challenge_roundtrip_is_one_time(sqlite_db):
    _store_challenge(sqlite_db, "reg:user-1", b"first-challenge")

    assert _pop_challenge(sqlite_db, "reg:user-1") == b"first-challenge"
    assert _pop_challenge(sqlite_db, "reg:user-1") is None


def test_starting_new_ceremony_replaces_prior_challenge(sqlite_db):
    _store_challenge(sqlite_db, "reg:user-2", b"old")
    _store_challenge(sqlite_db, "reg:user-2", b"new")

    rows = sqlite_db.query(WebAuthnChallenge).all()
    assert len(rows) == 1
    assert _pop_challenge(sqlite_db, "reg:user-2") == b"new"


def test_expired_challenge_is_consumed_and_rejected(sqlite_db):
    _store_challenge(sqlite_db, "auth:probe@example.com", b"expired")
    row = sqlite_db.query(WebAuthnChallenge).filter_by(key="auth:probe@example.com").one()
    row.expires_at = datetime.utcnow() - timedelta(seconds=1)
    sqlite_db.commit()

    assert _pop_challenge(sqlite_db, "auth:probe@example.com") is None
    assert sqlite_db.query(WebAuthnChallenge).count() == 0


def test_register_start_returns_simplewebauthn_options(client, db_mock, monkeypatch):
    user = User(
        id=uuid.uuid4(),
        email="passkey-owner@example.com",
        first_name="Passkey",
        last_name="Owner",
        is_active=True,
    )
    db_mock.first_return = user
    monkeypatch.setattr(webauthn_service, "_store_challenge", lambda db, key, challenge: None)

    token = create_access_token(str(user.id))
    resp = client.post(
        "/api/v1/auth/webauthn/register/start",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    options = json.loads(body["options"])
    assert options["rp"]["name"] == "BargainHuntrs"
    assert options["user"]["name"] == "passkey-owner@example.com"
    assert options["challenge"]
    assert options["pubKeyCredParams"]
    assert options["authenticatorSelection"]["residentKey"] == "required"


def test_register_start_requires_auth(client):
    resp = client.post("/api/v1/auth/webauthn/register/start")
    assert resp.status_code == 401
