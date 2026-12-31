"""Stripe integration service.

Handles checkout session creation, webhook processing, customer management,
and subscription lifecycle for the BargainHuntrs subscription plans.

Subscription plans:
  - Free       ($0/mo)
  - Hunter     ($9.99/mo)

Pro/Agency price IDs exist in Stripe, but checkout stays disabled until the
advertised differentiating features actually ship.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

import stripe
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User, Subscription

logger = logging.getLogger(__name__)

# Configure the Stripe API key. STRIPE_SECRET_KEY is preferred, falling back
# to STRIPE_API_KEY for backwards compatibility with existing deployments.
stripe.api_key = settings.STRIPE_SECRET_KEY or settings.STRIPE_API_KEY

# Subscription plan definitions. The Stripe price IDs are sourced from env
# vars so each environment can point to its own Stripe products.
SUBSCRIPTION_PLANS: dict[str, dict[str, Any]] = {
    "free": {
        "name": "Free",
        "price": 0,
        "interval": "month",
        "stripe_price_id": settings.STRIPE_PRICE_FREE,
    },
    "hunter": {
        "name": "Hunter",
        "price": 9.99,
        "interval": "month",
        "stripe_price_id": settings.STRIPE_PRICE_HUNTER,
    },
    "pro": {
        "name": "Pro",
        "price": 19.0,
        "interval": "month",
        "stripe_price_id": settings.STRIPE_PRICE_PRO,
        "checkout_enabled": False,
    },
    "agency": {
        "name": "Agency",
        "price": 49.0,
        "interval": "month",
        "stripe_price_id": settings.STRIPE_PRICE_AGENCY,
        "checkout_enabled": False,
    },
}


def _resolve_stripe_customer(user: User, db: Session) -> str:
    """Return the user's Stripe customer ID, creating one if missing."""
    if user.stripe_customer_id:
        return user.stripe_customer_id

    customer = create_customer(user.email)
    user.stripe_customer_id = customer["id"]
    db.commit()
    return user.stripe_customer_id


def create_customer(email: str) -> dict[str, Any]:
    """Create a Stripe customer for the given email address."""
    customer = stripe.Customer.create(email=email)
    return {"id": customer.id, "email": customer.email}


def create_checkout_session(user_id: UUID, plan_id: str, db: Session) -> dict[str, Any]:
    """Create a Stripe Checkout session for subscribing to a plan.

    Args:
        user_id: The internal user ID.
        plan_id: One of "free" or "hunter".
        db: SQLAlchemy session.

    Returns:
        Dict containing the checkout session URL and ID.
    """
    plan = SUBSCRIPTION_PLANS.get(plan_id)
    if plan is None:
        raise ValueError(f"Unknown plan_id: {plan_id}. Must be one of: {list(SUBSCRIPTION_PLANS)}")

    if plan["price"] == 0:
        # Free plan does not require a Stripe checkout session.
        return {"url": None, "session_id": None, "plan": plan_id, "free": True}

    if not plan.get("checkout_enabled", True):
        raise ValueError(
            f"{plan['name']} is not available for checkout yet. Hunter is the current paid plan."
        )

    if not plan["stripe_price_id"]:
        raise ValueError(
            f"{plan['name']} is not yet available for checkout. Please check back soon."
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise ValueError("User not found")

    customer_id = _resolve_stripe_customer(user, db)

    # Stripe is authoritative for billing state. A local missed/misordered
    # webhook must never let the same customer open a parallel paid
    # subscription; duplicate active subscriptions cause double billing and
    # make later webhook entitlement transitions ambiguous.
    for stripe_status in ("active", "trialing", "past_due"):
        existing = stripe.Subscription.list(customer=customer_id, status=stripe_status, limit=1)
        if getattr(existing, "data", None) or (isinstance(existing, dict) and existing.get("data")):
            raise ValueError(
                "You already have a paid subscription in Stripe. Manage it from Billing instead of starting a second checkout."
            )

    # Reuse an already-open matching Checkout session instead of stacking
    # payable sessions across repeat visits. This closes the non-concurrent
    # duplicate path (user opens checkout, leaves it open, clicks upgrade
    # again later) while the deterministic idempotency key below closes the
    # double-click/concurrent-request path.
    open_sessions = stripe.checkout.Session.list(customer=customer_id, status="open", limit=10)
    open_data = getattr(open_sessions, "data", None)
    if open_data is None and isinstance(open_sessions, dict):
        open_data = open_sessions.get("data", [])
    for candidate in open_data or []:
        metadata = _stripe_value(candidate, "metadata", {}) or {}
        if (
            _stripe_value(candidate, "mode") == "subscription"
            and metadata.get("user_id") == str(user_id)
            and metadata.get("plan_id") == plan_id
            and _stripe_value(candidate, "url")
        ):
            return {
                "url": _stripe_value(candidate, "url"),
                "session_id": _stripe_value(candidate, "id"),
                "plan": plan_id,
            }

    success_url = f"{settings.FRONTEND_URL}/billing/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{settings.FRONTEND_URL}/billing/cancel"

    checkout_kwargs = {
        "mode": "subscription",
        "customer": customer_id,
        "line_items": [{"price": plan["stripe_price_id"], "quantity": 1}],
        "success_url": success_url,
        "cancel_url": cancel_url,
        "metadata": {
            "user_id": str(user_id),
            "plan_id": plan_id,
        },
        "subscription_data": {
            "metadata": {
                "user_id": str(user_id),
                "plan_id": plan_id,
            }
        },
    }

    # Double-clicks and concurrent retries must not create two payable checkout
    # sessions. A deterministic hourly key makes simultaneous identical creates
    # collapse to one Stripe session; if that replayed session is expired, issue
    # a genuinely new one rather than sending the user to a dead checkout URL.
    hourly_key = f"checkout:{user_id}:{plan_id}:{datetime.now(timezone.utc):%Y%m%d%H}"
    session = stripe.checkout.Session.create(**checkout_kwargs, idempotency_key=hourly_key)
    session_status = getattr(session, "status", "open")
    if session_status == "complete":
        raise ValueError("That checkout was already completed. Refresh Billing to manage your subscription.")
    if session_status != "open":
        session = stripe.checkout.Session.create(**checkout_kwargs)

    return {"url": session.url, "session_id": session.id, "plan": plan_id}


def cancel_subscription(subscription_id: str) -> dict[str, Any]:
    """Cancel a Stripe subscription at the end of the current period."""
    subscription = stripe.Subscription.modify(
        subscription_id,
        cancel_at_period_end=True,
    )
    return {
        "id": subscription.id,
        "status": subscription.status,
        "cancel_at_period_end": subscription.cancel_at_period_end,
    }


def _stripe_value(obj: Any, key: str, default: Any = None) -> Any:
    """Read a field from either a StripeObject or a plain dict (tests/webhook payloads)."""
    value = getattr(obj, key, None)
    if value is None and isinstance(obj, dict):
        value = obj.get(key, default)
    return default if value is None else value


def _sync_subscription_record(
    db: Session,
    user: User,
    stripe_subscription: Any,
    plan_id: Optional[str] = None,
) -> Subscription:
    """Create or update the local Subscription record from a Stripe subscription."""
    stripe_subscription_id = _stripe_value(stripe_subscription, "id")
    sub = (
        db.query(Subscription)
        .filter(Subscription.stripe_subscription_id == stripe_subscription_id)
        .first()
    )
    if sub is None:
        sub = Subscription(
            user_id=user.id,
            stripe_subscription_id=stripe_subscription_id,
        )
        db.add(sub)

    sub.status = _stripe_value(stripe_subscription, "status")
    sub.tier = plan_id or user.subscription_tier
    sub.cancel_at_period_end = _stripe_value(stripe_subscription, "cancel_at_period_end", False)
    current_period_end = _stripe_value(stripe_subscription, "current_period_end")
    if current_period_end:
        sub.current_period_end = datetime.utcfromtimestamp(current_period_end)

    # Update the user's subscription tier + subscription id. Stripe may keep
    # a subscription in past_due while dunning retries are still pending, so
    # treat that as a grace state; only hard-terminal statuses remove access.
    status_value = _stripe_value(stripe_subscription, "status")
    if plan_id and status_value in ("active", "trialing", "past_due"):
        user.subscription_tier = plan_id
    elif status_value in ("canceled", "unpaid", "incomplete_expired"):
        user.subscription_tier = "free"
    if status_value in ("active", "trialing", "past_due"):
        user.stripe_subscription_id = stripe_subscription_id
    elif status_value in ("canceled", "unpaid", "incomplete_expired"):
        user.stripe_subscription_id = None
    else:
        user.stripe_subscription_id = stripe_subscription_id

    db.commit()
    db.refresh(sub)
    return sub


def handle_webhook(payload: bytes, signature: str, db: Session) -> dict[str, Any]:
    """Verify and process a Stripe webhook event.

    Args:
        payload: Raw request body bytes.
        signature: The Stripe-Signature header value.
        db: SQLAlchemy session.

    Returns:
        Dict describing the processed event.
    """
    try:
        stripe.Webhook.construct_event(
            payload, signature, settings.STRIPE_WEBHOOK_SECRET
        )
        # plain-dict semantics — stripe v17 StripeObject dropped .get(); the
        # payload IS the event, construct_event is the signature check only.
        import json as _json
        event = _json.loads(payload)
    except stripe.error.SignatureVerificationError:
        logger.warning("Stripe webhook signature verification failed")
        return {"received": False, "error": "Invalid signature"}
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Stripe webhook construction failed: %s", exc)
        return {"received": False, "error": str(exc)}

    event_type = event["type"]
    data = event["data"]["object"]
    logger.info("Processing Stripe webhook: %s", event_type)

    if event_type in (
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    ):
        _handle_checkout_completed(db, data)
    elif event_type in (
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    ):
        _handle_subscription_event(db, data, event_type)
    elif event_type == "invoice.payment_succeeded":
        _handle_invoice_payment_succeeded(db, data)
    elif event_type == "invoice.payment_failed":
        _handle_invoice_payment_failed(db, data)
    else:
        logger.info("Unhandled Stripe event type: %s", event_type)

    return {"received": True, "type": event_type}


def _handle_checkout_completed(db: Session, session: dict[str, Any]) -> None:
    # Async payment methods complete the session with payment_status='unpaid'
    # and settle later via checkout.session.async_payment_succeeded — do not
    # grant the tier before money is confirmed.
    if session.get("payment_status") not in ("paid", "no_payment_required"):
        logger.info(
            "Checkout session %s not settled (payment_status=%s) — no entitlement change",
            session.get("id"),
            session.get("payment_status"),
        )
        return
    if session.get("mode") != "subscription":
        logger.info("Ignoring non-subscription checkout session %s", session.get("id"))
        return

    metadata = session.get("metadata") or {}
    user_id = metadata.get("user_id")
    plan_id = metadata.get("plan_id")
    if not user_id or not plan_id:
        return

    # The webhook receives every event for the Stripe account, including any
    # sessions created outside this app. Never let arbitrary metadata mint an
    # unknown/disabled tier or crash the webhook into endless Stripe retries.
    plan = SUBSCRIPTION_PLANS.get(plan_id)
    if not plan or plan["price"] == 0 or not plan.get("checkout_enabled", True):
        logger.warning("Ignoring checkout session %s with unsupported plan metadata %r", session.get("id"), plan_id)
        return
    try:
        internal_user_id = UUID(str(user_id))
    except (TypeError, ValueError):
        logger.warning("Ignoring checkout session %s with invalid user metadata %r", session.get("id"), user_id)
        return

    user = db.query(User).filter(User.id == internal_user_id).first()
    if user is None:
        return
    user.subscription_tier = plan_id
    if session.get("customer"):
        user.stripe_customer_id = session["customer"]
    if session.get("subscription"):
        user.stripe_subscription_id = session["subscription"]
    db.commit()


def _handle_subscription_event(db: Session, sub: dict[str, Any], event_type: str) -> None:
    customer_id = sub.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    if user is None:
        logger.warning("No user found for Stripe customer %s", customer_id)
        return

    if event_type == "customer.subscription.deleted":
        local_sub = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == sub.get("id"))
            .first()
        )
        if local_sub:
            local_sub.status = "canceled"
            local_sub.cancel_at_period_end = True
        user.subscription_tier = "free"
        user.stripe_subscription_id = None
        db.commit()
        return

    # Stripe does not guarantee webhook ordering. A stale created/updated
    # snapshot can otherwise resurrect entitlement after a deletion. Retrieve
    # the current subscription object and sync that instead of trusting the
    # event payload's point-in-time state.
    latest = stripe.Subscription.retrieve(sub["id"])
    plan_id = latest.get("metadata", {}).get("plan_id") or sub.get("metadata", {}).get("plan_id") or user.subscription_tier
    _sync_subscription_record(db, user, latest, plan_id=plan_id)


def _handle_invoice_payment_succeeded(db: Session, invoice: dict[str, Any]) -> None:
    customer_id = invoice.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    if user is None:
        return
    logger.info("Payment succeeded for user %s", user.id)


def _handle_invoice_payment_failed(db: Session, invoice: dict[str, Any]) -> None:
    customer_id = invoice.get("customer")
    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    if user is None:
        return
    # A failed invoice is often transient while Stripe retries the card. Do
    # not remove paid access immediately; subscription.updated/deleted is the
    # authoritative entitlement transition. Record past_due locally when we
    # can correlate the invoice to a subscription row.
    subscription_id = invoice.get("subscription")
    if subscription_id:
        sub = (
            db.query(Subscription)
            .filter(Subscription.stripe_subscription_id == subscription_id)
            .first()
        )
        if sub:
            sub.status = "past_due"
            db.commit()
    logger.warning("Payment failed for user %s — subscription in dunning", user.id)
