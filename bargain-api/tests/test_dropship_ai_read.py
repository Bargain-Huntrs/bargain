"""Dropship pool ai-read hardening + referral-signup resilience regressions."""
import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.rate_limit import _RATE_LIMITS, _RATE_LIMIT_STATE
from app.db.models import DropshipPool, User
from app.routers.auth import create_access_token


@pytest.fixture(autouse=True)
def clear_rate_limit_state():
    _RATE_LIMIT_STATE.clear()
    yield
    _RATE_LIMIT_STATE.clear()


def _paid_user(role="user"):
    return User(
        id=uuid.uuid4(),
        email=f"{role}@test.com",
        first_name="Pool",
        last_name="Tester",
        is_active=True,
        email_verified=True,
        subscription_tier="hunter",
        role=role,
    )


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


def _pool(status="open"):
    return SimpleNamespace(
        id=uuid.uuid4(),
        status=status,
        unit_cost=Decimal("10.00"),
        target_price=Decimal("25.00"),
        min_price=None,
        moq_units=50,
        units_committed=10,
        channel="amazon_fba",
        freight_mode="sea",
        deadline=None,
        closes_at=None,
        opens_at=None,
        product=SimpleNamespace(title="Test Widget", source="import", status="active"),
    )


def test_pool_read_rate_limit_bucket_exists():
    assert "ai-pool-read" in _RATE_LIMITS


def test_ai_read_hidden_draft_pool_404_for_non_admin(client, db_mock):
    user = _paid_user()
    db_mock.first_return = user
    db_mock.first_return_for(DropshipPool, _pool(status="draft"))

    resp = client.get(
        f"/api/v1/dropship/pools/{uuid.uuid4()}/ai-read",
        headers=_auth(user),
    )

    assert resp.status_code == 404


def test_ai_read_hidden_pool_visible_to_admin(client, db_mock):
    user = _paid_user(role="admin")
    db_mock.first_return = user
    pool = _pool(status="draft")
    db_mock.first_return_for(DropshipPool, pool)

    with patch(
        "app.routers.dropship_ai.llm_client.chat",
        new=AsyncMock(return_value="Draft pool read."),
    ):
        resp = client.get(
            f"/api/v1/dropship/pools/{pool.id}/ai-read",
            headers=_auth(user),
        )

    assert resp.status_code == 200, resp.text


def test_ai_read_open_pool_ok_for_paid_user(client, db_mock):
    user = _paid_user()
    db_mock.first_return = user
    pool = _pool(status="open")
    db_mock.first_return_for(DropshipPool, pool)

    with patch(
        "app.routers.dropship_ai.llm_client.chat",
        new=AsyncMock(return_value="Looks fine."),
    ):
        resp = client.get(
            f"/api/v1/dropship/pools/{pool.id}/ai-read",
            headers=_auth(user),
        )

    assert resp.status_code == 200, resp.text
    assert resp.json()["pool_id"] == str(pool.id)


def test_ai_read_non_uuid_pool_id_is_422_not_500(client, db_mock):
    user = _paid_user()
    db_mock.first_return = user

    resp = client.get(
        "/api/v1/dropship/pools/not-a-uuid/ai-read",
        headers=_auth(user),
    )

    assert resp.status_code == 422


def test_ai_read_rate_limits_after_headroom(client, db_mock):
    user = _paid_user()
    db_mock.first_return = user
    pool = _pool(status="open")
    db_mock.first_return_for(DropshipPool, pool)
    max_hits, _window = _RATE_LIMITS["ai-pool-read"]

    with patch(
        "app.routers.dropship_ai.llm_client.chat",
        new=AsyncMock(return_value="fine"),
    ):
        for _ in range(max_hits):
            resp = client.get(
                f"/api/v1/dropship/pools/{pool.id}/ai-read",
                headers=_auth(user),
            )
            assert resp.status_code == 200, resp.text
        resp = client.get(
            f"/api/v1/dropship/pools/{pool.id}/ai-read",
            headers=_auth(user),
        )

    assert resp.status_code == 429


def test_register_with_invalid_referral_code_still_succeeds(client, db_mock):
    """A bad ?ref= link or typo must not block account creation."""
    db_mock.first_return = None  # no existing user, no matching referrer

    with patch("app.routers.auth.send_welcome_email"):
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "refproof@test.com",
                "password": "SecretPass123!",
                "firstName": "Ref",
                "lastName": "Proof",
                "referralCode": "GARBAGE123",
            },
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "accessToken" in data
    user_row = db_mock.added[0]
    assert not getattr(user_row, "referred_by", None)
