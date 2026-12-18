"""Subscription billing-state regression tests."""

import uuid
from unittest.mock import patch

from app.db.models import User
from app.routers.auth import create_access_token


def _user(tier="free", stripe_subscription_id=None):
    user = User(
        email=f"{uuid.uuid4()}@test.com",
        hashed_password="x",
        is_active=True,
        subscription_tier=tier,
        stripe_subscription_id=stripe_subscription_id,
    )
    user.id = uuid.uuid4()
    return user


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


def test_free_activation_is_allowed_only_without_paid_state(client, db_mock):
    user = _user()
    db_mock.first_return = user

    resp = client.post(
        "/api/v1/subscriptions/create-checkout-session",
        headers=_auth(user),
        json={"plan_id": "free"},
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["success"] is True
    assert user.subscription_tier == "free"


def test_free_activation_does_not_cancel_access_while_stripe_is_still_billing(client, db_mock):
    user = _user(tier="hunter", stripe_subscription_id="sub_live")
    db_mock.first_return = user

    with patch("app.routers.subscriptions.stripe_service.create_checkout_session") as create_checkout:
        resp = client.post(
            "/api/v1/subscriptions/create-checkout-session",
            headers=_auth(user),
            json={"plan_id": "free"},
        )

    assert resp.status_code == 400, resp.text
    assert "Cancel your paid subscription" in resp.json()["detail"]
    assert user.subscription_tier == "hunter"
    create_checkout.assert_not_called()


def test_duplicate_paid_checkout_is_rejected_before_creating_stripe_session(client, db_mock):
    user = _user(tier="hunter", stripe_subscription_id="sub_live")
    db_mock.first_return = user

    with patch("app.routers.subscriptions.stripe_service.create_checkout_session") as create_checkout:
        resp = client.post(
            "/api/v1/subscriptions/create-checkout-session",
            headers=_auth(user),
            json={"plan_id": "hunter"},
        )

    assert resp.status_code == 400, resp.text
    assert "already have a paid subscription" in resp.json()["detail"]
    create_checkout.assert_not_called()


def test_legacy_paid_tier_cannot_start_parallel_hunter_checkout(client, db_mock):
    user = _user(tier="pro")
    db_mock.first_return = user

    with patch("app.routers.subscriptions.stripe_service.create_checkout_session") as create_checkout:
        resp = client.post(
            "/api/v1/subscriptions/create-checkout-session",
            headers=_auth(user),
            json={"plan_id": "hunter"},
        )

    assert resp.status_code == 400, resp.text
    assert "already have a paid subscription" in resp.json()["detail"]
    create_checkout.assert_not_called()


def test_first_paid_checkout_delegates_to_stripe(client, db_mock):
    user = _user()
    db_mock.first_return = user

    with patch(
        "app.routers.subscriptions.stripe_service.create_checkout_session",
        return_value={"url": "https://checkout.stripe.test/session", "session_id": "cs_test"},
    ) as create_checkout:
        resp = client.post(
            "/api/v1/subscriptions/create-checkout-session",
            headers=_auth(user),
            json={"plan_id": "hunter"},
        )

    assert resp.status_code == 200, resp.text
    assert resp.json()["url"] == "https://checkout.stripe.test/session"
    create_checkout.assert_called_once()
