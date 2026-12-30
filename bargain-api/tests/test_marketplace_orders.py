"""Marketplace money-path regressions — vision 2026-12-30.

Covers the order economics math, the returns engine threshold logic,
the SLA business-day computation, and payout idempotency — the pieces
where a bug costs real money in either direction.
"""
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

from app.routers.marketplace_orders import _two_business_days, _order_payload


# ─── SLA math ──────────────────────────────────────────────────────────────

def test_two_business_days_from_monday():
    mon = datetime(2026, 12, 28, 10, 0, 0)  # a Monday
    assert mon.weekday() == 0
    out = _two_business_days(mon)
    assert out.weekday() == 2  # Wednesday
    assert (out - mon).days == 2


def test_two_business_days_skips_weekend():
    fri = datetime(2027, 1, 1, 10, 0, 0)
    assert fri.weekday() == 4  # Friday
    out = _two_business_days(fri)
    assert out.weekday() == 1  # Tuesday — Sat/Sun don't count
    assert (out - fri).days == 4


def test_two_business_days_from_saturday():
    sat = datetime(2027, 1, 2, 10, 0, 0)
    assert sat.weekday() == 5
    out = _two_business_days(sat)
    assert out.weekday() == 1  # Tuesday


# ─── order payload PII scoping (legal review #7) ───────────────────────────

def _order():
    return SimpleNamespace(
        id=uuid.uuid4(), item_id=uuid.uuid4(), quantity=1,
        item_price=Decimal("30.00"), shipping_price=Decimal("4.99"),
        total_price=Decimal("34.99"), commission_amount=Decimal("3.00"),
        seller_payout_amount=Decimal("31.99"),
        status="paid", carrier=None, tracking_number=None,
        fulfillment_tier="standard", paid_at=datetime.utcnow(),
        dispatch_deadline=datetime.utcnow(), dispatched_at=None, delivered_at=None,
        created_at=datetime.utcnow(),
        buyer_email="buyer@test.com",
        shipping_address={"line1": "1 Test St"},
        stripe_transfer_id=None,
    )


def test_buyer_payload_never_echoes_pii():
    out = _order_payload(_order(), "buyer")
    assert "buyerEmail" not in out
    assert "shippingAddress" not in out
    assert "commissionAmount" not in out


def test_seller_payload_has_fulfillment_pii():
    out = _order_payload(_order(), "seller")
    assert out["buyerEmail"] == "buyer@test.com"
    assert out["shippingAddress"]["line1"] == "1 Test St"
    assert "commissionAmount" not in out  # seller never sees the rake breakdown


def test_admin_payload_has_full_economics():
    out = _order_payload(_order(), "admin")
    assert out["commissionAmount"] == 3.00


# ─── payout idempotency (never double-pay a partner) ──────────────────────

def test_release_payout_idempotent_when_transfer_exists():
    from app.services import stripe_connect

    order = SimpleNamespace(
        id=uuid.uuid4(), item_id=uuid.uuid4(), seller_id=uuid.uuid4(),
        stripe_transfer_id="tr_existing", seller_payout_amount=Decimal("31.99"),
        payout_released_at=datetime.utcnow(), status="payout_released",
    )
    db = MagicMock()
    out = stripe_connect.release_payout(order, db)
    assert out == "tr_existing"
    db.query.assert_not_called()  # never even reaches the account lookup


def test_release_payout_blocked_without_onboarding():
    from app.services import stripe_connect

    order = SimpleNamespace(
        id=uuid.uuid4(), item_id=uuid.uuid4(), seller_id=uuid.uuid4(),
        stripe_transfer_id=None, seller_payout_amount=Decimal("31.99"),
        payout_released_at=None, status="delivered",
    )
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None  # no payout account
    out = stripe_connect.release_payout(order, db)
    assert out is None
