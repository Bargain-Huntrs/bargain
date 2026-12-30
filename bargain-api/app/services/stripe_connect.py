"""Stripe Connect service — the marketplace money rail.

Partners onboard via Stripe Express accounts. Money flow per vision §7:

  buyer pays platform (checkout session, mode=payment)
    -> order confirmed (webhook)
    -> partner dispatches with tracking (2-business-day SLA)
    -> delivery confirmed (buyer confirm or timeout)
    -> transfer released to partner's connect account minus commission

We use separate charges + transfers (NOT destination charges) because the
payout timing must stay under our control — delivery confirmation is the
release trigger, not the charge. The platform is merchant of record.

TRUST MACHINERY: new partners are throttled (vision §7) — payout release
requires the delivery window even when tracking shows delivered early.
Throttle lifts automatically after PROVEN_ORDERS_LIFT completed orders.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

import stripe
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User, SellerPayoutAccount, MarketplaceOrder

logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY or settings.STRIPE_API_KEY

# new-partner throttle: this many completed deliveries before the delivery-
# confirmation window can shorten. Conservative on purpose — one scammer
# partner hurts the whole platform (vision §4).
PROVEN_ORDERS_LIFT = 10


def stripe_configured() -> bool:
    return bool(settings.STRIPE_SECRET_KEY or settings.STRIPE_API_KEY)


def get_or_create_payout_account(user: User, db: Session) -> SellerPayoutAccount:
    acct = db.query(SellerPayoutAccount).filter(SellerPayoutAccount.user_id == user.id).first()
    if acct is None:
        acct = SellerPayoutAccount(user_id=user.id)
        db.add(acct)
        db.commit()
        db.refresh(acct)
    return acct


def create_connect_account(user: User, acct: SellerPayoutAccount, db: Session) -> str:
    """Create the Stripe Express account for a partner, store the id."""
    if acct.stripe_account_id:
        return acct.stripe_account_id
    account = stripe.Account.create(
        type="express",
        email=user.email,
        capabilities={"transfers": {"requested": True}},
        metadata={"bargain_user_id": str(user.id)},
    )
    acct.stripe_account_id = account.id
    db.commit()
    logger.info("connect account created user=%s acct=%s", user.id, account.id)
    return account.id


def create_onboarding_link(acct: SellerPayoutAccount, refresh_url: str, return_url: str) -> str:
    """Generate the Stripe-hosted onboarding URL the partner completes."""
    link = stripe.AccountLink.create(
        account=acct.stripe_account_id,
        refresh_url=refresh_url,
        return_url=return_url,
        type="account_onboarding",
    )
    return link.url


def refresh_account_state(acct: SellerPayoutAccount, db: Session) -> SellerPayoutAccount:
    """Pull live capabilities from Stripe — onboarding/payouts flags."""
    if not acct.stripe_account_id:
        return acct
    try:
        account = stripe.Account.retrieve(acct.stripe_account_id)
        acct.payouts_enabled = bool(account.payouts_enabled)
        acct.onboarding_complete = bool(account.details_submitted)
        db.commit()
    except Exception as exc:  # stripe unreachable — keep last known state
        logger.warning("connect refresh failed acct=%s: %s", acct.stripe_account_id, exc)
    return acct


def release_payout(order: MarketplaceOrder, db: Session) -> Optional[str]:
    """Transfer the seller's share to their connect account.

    Returns the transfer id, or None when the release is not possible yet.
    Callers decide WHEN (delivery confirmation / timeout) — this only executes.
    """
    if order.stripe_transfer_id:
        return order.stripe_transfer_id  # idempotent — never double-pay
    acct = db.query(SellerPayoutAccount).filter(SellerPayoutAccount.user_id == order.seller_id).first()
    if acct is None or not acct.stripe_account_id or not acct.payouts_enabled:
        logger.warning("payout blocked — partner not onboarded order=%s seller=%s", order.id, order.seller_id)
        return None

    amount_cents = int(round(float(order.seller_payout_amount) * 100))
    if amount_cents <= 0:
        return None
    transfer = stripe.Transfer.create(
        amount=amount_cents,
        currency="usd",
        destination=acct.stripe_account_id,
        metadata={"order_id": str(order.id), "item_id": str(order.item_id)},
    )
    order.stripe_transfer_id = transfer.id
    order.payout_released_at = datetime.utcnow()
    order.status = "payout_released"

    # trust machinery — proven-order counter lifts the throttle
    acct.proven_orders = (acct.proven_orders or 0) + 1
    if acct.throttled and acct.proven_orders >= PROVEN_ORDERS_LIFT:
        acct.throttled = False
        logger.info("partner throttle lifted seller=%s proven=%s", order.seller_id, acct.proven_orders)
    db.commit()
    logger.info("payout released order=%s amount_cents=%s transfer=%s", order.id, amount_cents, transfer.id)
    return transfer.id


def refund_order(order: MarketplaceOrder, db: Session, amount: Optional[float] = None) -> Optional[str]:
    """Refund the buyer through Stripe. Full refund unless amount given."""
    if not order.stripe_payment_intent_id:
        return None
    params: dict[str, Any] = {"payment_intent": order.stripe_payment_intent_id}
    if amount is not None:
        params["amount"] = int(round(amount * 100))
    refund = stripe.Refund.create(**params)
    logger.info("refund created order=%s refund=%s amount=%s", order.id, refund.id, amount or "full")
    return refund.id
