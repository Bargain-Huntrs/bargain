"""Subscription billing-state regression tests."""

import uuid

import pytest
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


def test_checkout_completed_ignores_malformed_external_metadata(db_mock):
    """Malformed third-party Stripe metadata must not crash/retry the webhook forever."""
    from app.services import stripe_service

    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_external",
                "mode": "subscription",
                "payment_status": "paid",
                "metadata": {"user_id": "not-a-uuid", "plan_id": "hunter"},
            }
        },
    }
    with patch("app.services.stripe_service.stripe.Webhook.construct_event", return_value=event):
        result = stripe_service.handle_webhook(b"payload", "sig", db_mock)

    assert result["received"] is True
    assert result["type"] == "checkout.session.completed"


def test_checkout_completed_does_not_grant_disabled_or_unknown_plan_metadata(db_mock):
    from app.services import stripe_service

    user = _user()
    db_mock.first_return = user
    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_pro",
                "mode": "subscription",
                "payment_status": "paid",
                "customer": "cus_123",
                "subscription": "sub_123",
                "metadata": {"user_id": str(user.id), "plan_id": "pro"},
            }
        },
    }
    with patch("app.services.stripe_service.stripe.Webhook.construct_event", return_value=event):
        stripe_service.handle_webhook(b"payload", "sig", db_mock)

    assert user.subscription_tier == "free"


def test_subscription_deleted_marks_local_row_canceled_and_clears_user_link(db_mock):
    from app.services import stripe_service
    from app.db.models import Subscription

    user = _user(tier="hunter", stripe_subscription_id="sub_live")
    user.stripe_customer_id = "cus_live"
    local_sub = Subscription(
        user_id=user.id,
        stripe_subscription_id="sub_live",
        status="active",
        tier="hunter",
        cancel_at_period_end=False,
    )
    db_mock.first_return = user
    db_mock.first_return_for(Subscription, local_sub)
    event = {
        "type": "customer.subscription.deleted",
        "data": {"object": {"id": "sub_live", "customer": "cus_live", "metadata": {"plan_id": "hunter"}}},
    }
    with patch("app.services.stripe_service.stripe.Webhook.construct_event", return_value=event):
        stripe_service.handle_webhook(b"payload", "sig", db_mock)

    assert user.subscription_tier == "free"
    assert user.stripe_subscription_id is None
    assert local_sub.status == "canceled"
    assert local_sub.cancel_at_period_end is True


def test_subscription_update_syncs_latest_stripe_state_not_stale_event_snapshot(db_mock):
    from app.services import stripe_service

    user = _user(tier="hunter", stripe_subscription_id="sub_live")
    user.stripe_customer_id = "cus_live"
    db_mock.first_return = user
    stale_event_object = {
        "id": "sub_live",
        "customer": "cus_live",
        "status": "active",
        "metadata": {"plan_id": "hunter"},
    }
    latest_canceled = {
        "id": "sub_live",
        "customer": "cus_live",
        "status": "canceled",
        "cancel_at_period_end": False,
        "metadata": {"plan_id": "hunter"},
    }
    event = {"type": "customer.subscription.updated", "data": {"object": stale_event_object}}
    with patch("app.services.stripe_service.stripe.Webhook.construct_event", return_value=event), patch(
        "app.services.stripe_service.stripe.Subscription.retrieve", return_value=latest_canceled
    ) as retrieve:
        stripe_service.handle_webhook(b"payload", "sig", db_mock)

    retrieve.assert_called_once_with("sub_live")
    assert user.subscription_tier == "free"
    assert user.stripe_subscription_id is None


def test_checkout_creation_rejects_existing_stripe_subscription_even_if_local_state_is_stale(db_mock):
    from types import SimpleNamespace
    from app.services import stripe_service

    user = _user()
    user.stripe_customer_id = "cus_existing"
    db_mock.first_return = user
    with patch.dict(stripe_service.SUBSCRIPTION_PLANS["hunter"], {"stripe_price_id": "price_hunter"}), patch(
        "app.services.stripe_service.stripe.Subscription.list",
        return_value=SimpleNamespace(data=[{"id": "sub_existing"}]),
    ), patch(
        "app.services.stripe_service.stripe.checkout.Session.list",
        return_value=SimpleNamespace(data=[]),
    ), patch("app.services.stripe_service.stripe.checkout.Session.create") as create_session:
        with pytest.raises(ValueError, match="already have a paid subscription"):
            stripe_service.create_checkout_session(user.id, "hunter", db_mock)

    create_session.assert_not_called()


def test_checkout_creation_uses_deterministic_idempotency_key_for_concurrent_retries(db_mock):
    from types import SimpleNamespace
    from app.services import stripe_service

    user = _user()
    user.stripe_customer_id = "cus_new"
    db_mock.first_return = user
    session = SimpleNamespace(status="open", url="https://checkout.stripe.test/open", id="cs_open")
    with patch.dict(stripe_service.SUBSCRIPTION_PLANS["hunter"], {"stripe_price_id": "price_hunter"}), patch(
        "app.services.stripe_service.stripe.Subscription.list",
        return_value=SimpleNamespace(data=[]),
    ), patch(
        "app.services.stripe_service.stripe.checkout.Session.list",
        return_value=SimpleNamespace(data=[]),
    ), patch(
        "app.services.stripe_service.stripe.checkout.Session.create",
        return_value=session,
    ) as create_session:
        result = stripe_service.create_checkout_session(user.id, "hunter", db_mock)

    assert result["session_id"] == "cs_open"
    key = create_session.call_args.kwargs.get("idempotency_key")
    assert key and key.startswith(f"checkout:{user.id}:hunter:")


def test_checkout_creation_reuses_matching_open_session_instead_of_stacking_payable_sessions(db_mock):
    from types import SimpleNamespace
    from app.services import stripe_service

    user = _user()
    user.stripe_customer_id = "cus_open"
    db_mock.first_return = user
    open_session = SimpleNamespace(
        mode="subscription",
        metadata={"user_id": str(user.id), "plan_id": "hunter"},
        url="https://checkout.stripe.test/existing",
        id="cs_existing",
    )
    with patch.dict(stripe_service.SUBSCRIPTION_PLANS["hunter"], {"stripe_price_id": "price_hunter"}), patch(
        "app.services.stripe_service.stripe.Subscription.list",
        return_value=SimpleNamespace(data=[]),
    ), patch(
        "app.services.stripe_service.stripe.checkout.Session.list",
        return_value=SimpleNamespace(data=[open_session]),
    ), patch("app.services.stripe_service.stripe.checkout.Session.create") as create_session:
        result = stripe_service.create_checkout_session(user.id, "hunter", db_mock)

    assert result["session_id"] == "cs_existing"
    assert result["url"] == "https://checkout.stripe.test/existing"
    create_session.assert_not_called()
