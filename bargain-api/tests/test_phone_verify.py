"""Telnyx Verify phone-OTP flow — send/confirm endpoints + proof-token plumbing.

Replaces the Firebase Phone Auth client path: /auth/phone/send + /auth/phone/confirm
produce a short-lived server-signed ``phoneProof`` JWT that register and
verify-phone consume (the legacy ``phoneIdToken`` path stays for parity).
"""
from unittest.mock import AsyncMock, patch

import pytest

from app.routers.auth import _make_phone_proof_token, _verify_phone_proof_token


class TestPhoneProofToken:
    def test_roundtrip(self):
        token = _make_phone_proof_token("+15550009999")
        assert _verify_phone_proof_token(token) == "+15550009999"

    def test_rejects_other_token_types(self):
        from app.routers.auth import _make_email_verify_token

        assert _verify_phone_proof_token(_make_email_verify_token("uid-1")) is None

    def test_rejects_garbage(self):
        assert _verify_phone_proof_token("not-a-jwt") is None


class TestPhoneSendEndpoint:
    def test_rejects_malformed_number(self, client):
        resp = client.post("/api/v1/auth/phone/send", json={"phoneNumber": "5551234"})
        assert resp.status_code == 400

    def test_503_when_unconfigured(self, client):
        with patch("app.routers.auth.telnyx_verify_configured", return_value=False):
            resp = client.post("/api/v1/auth/phone/send", json={"phoneNumber": "+15550007771"})
        assert resp.status_code == 503

    def test_success_calls_telnyx(self, client):
        with patch("app.routers.auth.telnyx_verify_configured", return_value=True), patch(
            "app.routers.auth.send_sms_verification", new=AsyncMock(return_value="vrf_123")
        ):
            resp = client.post("/api/v1/auth/phone/send", json={"phoneNumber": "+15550007772"})
        assert resp.status_code == 200
        assert resp.json()["success"] is True


class TestPhoneConfirmEndpoint:
    def test_rejects_bad_code_format(self, client):
        resp = client.post(
            "/api/v1/auth/phone/confirm",
            json={"phoneNumber": "+15550006661", "code": "notdigits"},
        )
        assert resp.status_code == 400

    def test_wrong_code_rejected(self, client):
        with patch("app.routers.auth.check_sms_verification", new=AsyncMock(return_value="rejected")):
            resp = client.post(
                "/api/v1/auth/phone/confirm",
                json={"phoneNumber": "+15550006662", "code": "000000"},
            )
        assert resp.status_code == 400

    def test_accepted_returns_signed_proof(self, client):
        with patch("app.routers.auth.check_sms_verification", new=AsyncMock(return_value="accepted")):
            resp = client.post(
                "/api/v1/auth/phone/confirm",
                json={"phoneNumber": "+15550006663", "code": "123456"},
            )
        assert resp.status_code == 200, resp.text
        assert _verify_phone_proof_token(resp.json()["phoneProof"]) == "+15550006663"


class TestPhoneProofConsumers:
    def test_register_stores_proof_verified_phone(self, client, db_mock):
        from app.db.models import User

        db_mock.first_return = None
        proof = _make_phone_proof_token("+15550003331")
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "proofphone@test.com",
                "password": "SecretPass123!",
                "phoneNumber": "+15550003331",
                "phoneProof": proof,
            },
        )
        assert resp.status_code == 200, resp.text
        user = next(obj for obj in db_mock.added if isinstance(obj, User))
        assert user.phone_number == "+15550003331"
        assert user.phone_verified is True

    def test_register_rejects_bad_proof(self, client, db_mock):
        db_mock.first_return = None
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "badproof@test.com",
                "password": "SecretPass123!",
                "phoneNumber": "+15550003332",
                "phoneProof": "forged-proof",
            },
        )
        assert resp.status_code == 400
