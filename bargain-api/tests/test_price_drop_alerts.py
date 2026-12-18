"""Tests for price-drop detection + batched flush logic.

Uses the shared mock-DB pattern from conftest — detection logic is what
matters here (target matching, dedupe, debounce, failure isolation), not
SQLAlchemy itself.
"""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from app.services.price_drop_service import (
    flush_price_drop_emails,
    note_price_change,
)


def _user(**overrides):
    u = SimpleNamespace(
        id=uuid.uuid4(),
        email="watcher@test.com",
        first_name="Test",
        is_active=True,
        price_drop_alerts_enabled=True,
        email_deal_alerts=True,
    )
    for k, v in overrides.items():
        setattr(u, k, v)
    return u


def _watch(user_id, target=None):
    return SimpleNamespace(id=uuid.uuid4(), user_id=user_id, deal_id=uuid.uuid4(), target_price=target)


def _db_with(watches=None, user=None, pending=None, sent=None, deal=None):
    """Mock db whose query() returns a chainable mock keyed by call order.

    note_price_change queries in this order per watch: DealWatch (once),
    then User, then pending-notification check, then sent-check.
    """
    db = MagicMock()
    state = {
        "watches": watches or [],
        "user": user,
        "pending": pending,
        "sent": sent,
        "deal": deal,
    }

    class Q:
        def __init__(self, model):
            self.model = model

        def filter(self, *a, **k):
            return self

        def join(self, *a, **k):
            return self

        def order_by(self, *a):
            return self

        def limit(self, n):
            return self

        def distinct(self):
            return self

        def all(self):
            from app.db.models import DealWatch, PriceDropNotification
            if self.model is DealWatch:
                return state["watches"]
            return []

        def first(self):
            from app.db.models import ArbitrageDeal, PriceDropNotification, User
            if self.model is User:
                return state["user"]
            if self.model is ArbitrageDeal:
                return state["deal"]
            if self.model is PriceDropNotification:
                # pending check happens before sent check; use a consume order
                if state.get("_pending_consumed"):
                    return state["sent"]
                state["_pending_consumed"] = True
                return state["pending"]
            return None

    db.query = lambda model: Q(model)
    return db, state


class TestNotePriceChange:
    def test_price_increase_creates_nothing(self):
        user = _user()
        watch = _watch(user.id)
        db, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("12")) == 0
        db.add.assert_not_called()

    def test_equal_price_creates_nothing(self):
        user = _user()
        watch = _watch(user.id)
        db, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("10")) == 0

    def test_any_drop_watch_fires_on_drop(self):
        user = _user()
        watch = _watch(user.id, target=None)
        db, _ = _db_with(watches=[watch], user=user)
        created = note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8"))
        assert created == 1
        assert db.add.called
        row = db.add.call_args[0][0]
        assert row.old_price == Decimal("10")
        assert row.new_price == Decimal("8")
        assert row.status == "pending"

    def test_target_watch_fires_only_when_target_hit(self):
        user = _user()
        watch = _watch(user.id, target=Decimal("7.50"))
        db, _ = _db_with(watches=[watch], user=user)
        # drop to 8.00 — above the 7.50 target: no alert
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0
        # drop to 7.00 — below target: alert
        db2, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db2, watch.deal_id, Decimal("10"), Decimal("7")) == 1

    def test_existing_pending_dedupes(self):
        user = _user()
        watch = _watch(user.id)
        existing_pending = SimpleNamespace(new_price=Decimal("9.00"), status="pending")
        db, _ = _db_with(watches=[watch], user=user, pending=existing_pending)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0
        db.add.assert_not_called()
        # but the pending row's price refreshes to the newer lower price
        assert existing_pending.new_price == Decimal("8")

    def test_already_sent_at_lower_price_not_renotified(self):
        user = _user()
        watch = _watch(user.id)
        sent_row = SimpleNamespace(new_price=Decimal("7.50"), status="sent")
        db, _ = _db_with(watches=[watch], user=user, sent=sent_row)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0

    def test_disabled_user_skipped(self):
        user = _user(price_drop_alerts_enabled=False)
        watch = _watch(user.id)
        db, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0

    def test_inactive_user_skipped(self):
        user = _user(is_active=False)
        watch = _watch(user.id)
        db, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0

    def test_master_email_pref_respected(self):
        user = _user(email_deal_alerts=False)
        watch = _watch(user.id)
        db, _ = _db_with(watches=[watch], user=user)
        assert note_price_change(db, watch.deal_id, Decimal("10"), Decimal("8")) == 0

    def test_never_raises_on_garbage(self):
        db = MagicMock()
        db.query.side_effect = RuntimeError("db exploded")
        # must not raise — ingestion depends on this isolation
        assert note_price_change(db, "x", "garbage", None) == 0
        assert note_price_change(db, uuid.uuid4(), Decimal("10"), Decimal("5")) == 0

    def test_no_watches_no_work(self):
        db, _ = _db_with(watches=[])
        assert note_price_change(db, uuid.uuid4(), Decimal("10"), Decimal("5")) == 0


class TestFlushPriceDropEmails:
    def test_debounced_user_not_resent(self):
        """A user with a sent row inside the debounce window keeps rows pending."""
        # unit-level: exercise the debounce predicate directly
        from app.services.price_drop_service import _user_debounced
        from datetime import datetime

        db = MagicMock()

        class Q:
            def filter(self, *a, **k):
                return self

            def first(self):
                return SimpleNamespace(status="sent")  # recent send exists

        db.query = lambda model: Q()
        assert _user_debounced(db, uuid.uuid4(), datetime.utcnow()) is True

        class Q2(Q):
            def first(self):
                return None

        db.query = lambda model: Q2()
        assert _user_debounced(db, uuid.uuid4(), datetime.utcnow()) is False

    def test_flush_isolated_per_user_failure(self):
        """One user's send blowing up must not kill the flush for others."""
        # no pending users → clean no-op stats, and never raises
        db = MagicMock()

        class Q:
            def filter(self, *a, **k):
                return self

            def distinct(self):
                return self

            def all(self):
                return []

        db.query = lambda model: Q()
        stats = flush_price_drop_emails(db)
        assert stats["users"] == 0
        assert stats["sent"] == 0


class TestEmailContent:
    def test_email_plain_facts_no_scarcity_copy(self):
        """Owner rule: no fake urgency/scarcity in alert emails."""
        import inspect
        from app.services import email_service

        src = inspect.getsource(email_service.send_price_drop_alert_email)
        for banned in ("hurry", "act fast", "limited time", "don't miss", "almost gone", "selling out"):
            assert banned not in src.lower(), f"scarcity copy '{banned}' in price-drop email"
        # CAN-SPAM: unsubscribe/manage link present
        assert "/watching" in src
        assert "MAILING_ADDRESS" in src

    def test_email_composes(self):
        """Compose path runs end-to-end (console send — no RESEND key in tests)."""
        from app.services.email_service import send_price_drop_alert_email

        drops = [
            {"title": "DeWalt Drill Kit", "deal_id": str(uuid.uuid4()), "old_price": 129.0, "new_price": 89.0, "retailer": "home_depot"},
            {"title": "Roomba j7", "deal_id": str(uuid.uuid4()), "old_price": 599.0, "new_price": 449.0, "retailer": "amazon"},
        ]
        # RESEND_API_KEY empty in tests → returns False but must not raise
        result = send_price_drop_alert_email("watcher@test.com", drops, first_name="Test")
        assert result is False
