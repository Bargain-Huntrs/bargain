"""Store-level watch matching, validation, and digest-composition tests."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import asyncio
import uuid

import pytest
from fastapi import HTTPException

from app.db.models import StoreMatchNotification, StoreWatch
from app.services.store_watch_service import (
    canonical_store_retailer,
    match_store_watches_for_new_deal,
)


def _user(**overrides):
    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="store-watcher@test.com",
        first_name="Store",
        is_active=True,
        price_drop_alerts_enabled=True,
        email_deal_alerts=True,
    )
    for key, value in overrides.items():
        setattr(user, key, value)
    return user


def _watch(user_id, retailer="walmart"):
    return SimpleNamespace(id=uuid.uuid4(), user_id=user_id, retailer=retailer)


def _deal(retailer="walmart"):
    return SimpleNamespace(
        id=uuid.uuid4(),
        title="Store watch test deal",
        retailer=retailer,
        buy_platform=retailer,
        status="active",
    )


def _db_with_pairs(pairs, existing=None):
    """Small query stand-in for the matcher's three query shapes."""
    db = MagicMock()

    class Q:
        def __init__(self, model):
            self.model = model

        def join(self, *args, **kwargs):
            return self

        def filter(self, *args, **kwargs):
            return self

        def all(self):
            if self.model is StoreWatch:
                return pairs
            return []

        def first(self):
            if self.model is StoreMatchNotification:
                return existing
            return None

    db.query = lambda *models: Q(models[0])
    return db


class TestCanonicalRetailer:
    def test_public_hyphen_slug_matches_feed_key(self):
        assert canonical_store_retailer("best-buy") == "best_buy"
        assert canonical_store_retailer("home-depot") == "home_depot"

    def test_display_name_matches_feed_key(self):
        assert canonical_store_retailer("Best Buy") == "best_buy"
        assert canonical_store_retailer("Walmart") == "walmart"


class TestMatchStoreWatches:
    def test_new_retailer_deal_queues_pending_notification(self):
        user = _user()
        watch = _watch(user.id)
        deal = _deal("walmart")
        db = _db_with_pairs([(watch, user)])

        assert match_store_watches_for_new_deal(db, deal) == 1
        row = db.add.call_args[0][0]
        assert isinstance(row, StoreMatchNotification)
        assert row.user_id == user.id
        assert row.deal_id == deal.id
        assert row.watch_id == watch.id
        assert row.retailer == "walmart"
        assert row.status == "pending"

    def test_retailer_input_is_canonicalized_before_matching(self):
        user = _user()
        watch = _watch(user.id, retailer="best_buy")
        deal = _deal("Best Buy")
        db = _db_with_pairs([(watch, user)])

        assert match_store_watches_for_new_deal(db, deal) == 1
        assert db.add.call_args[0][0].retailer == "best_buy"

    def test_existing_notification_dedupes(self):
        user = _user()
        watch = _watch(user.id)
        db = _db_with_pairs([(watch, user)], existing=SimpleNamespace(status="pending"))

        assert match_store_watches_for_new_deal(db, _deal()) == 0
        db.add.assert_not_called()

    def test_watch_email_preferences_are_respected(self):
        for attrs in (
            {"price_drop_alerts_enabled": False},
            {"email_deal_alerts": False},
        ):
            user = _user(**attrs)
            db = _db_with_pairs([(_watch(user.id), user)])
            assert match_store_watches_for_new_deal(db, _deal()) == 0
            db.add.assert_not_called()

    def test_inactive_or_unknown_deals_do_not_match(self):
        user = _user()
        db = _db_with_pairs([(_watch(user.id), user)])
        inactive = _deal()
        inactive.status = "expired"
        assert match_store_watches_for_new_deal(db, inactive) == 0

        unknown = _deal("unknown")
        assert match_store_watches_for_new_deal(db, unknown) == 0
        db.add.assert_not_called()

    def test_never_raises_back_into_ingestion(self):
        db = MagicMock()
        db.query.side_effect = RuntimeError("database exploded")
        assert match_store_watches_for_new_deal(db, _deal()) == 0


class TestStoreWatchRouterValidation:
    def test_router_canonical_validation(self):
        from app.routers.price_alerts import _canonical_store_retailer_or_422

        assert _canonical_store_retailer_or_422("best-buy") == "best_buy"
        assert _canonical_store_retailer_or_422("Walmart") == "walmart"
        with pytest.raises(HTTPException):
            _canonical_store_retailer_or_422("!!!")
        with pytest.raises(HTTPException):
            _canonical_store_retailer_or_422("")

    def test_create_store_watch_is_canonical_and_idempotent_shape(self):
        """Direct endpoint invocation verifies the ORM object written."""
        from app.routers.price_alerts import StoreWatchCreate, watch_store

        user = _user()
        db = MagicMock()

        class Q:
            def filter(self, *args, **kwargs):
                return self

            def first(self):
                return None

            def count(self):
                return 0

        db.query = lambda model: Q()
        result = asyncio.run(watch_store(StoreWatchCreate(retailer="best-buy"), user, db))
        assert result == {"watching": True, "retailer": "best_buy"}
        row = db.add.call_args[0][0]
        assert isinstance(row, StoreWatch)
        assert row.retailer == "best_buy"
        assert row.user_id == user.id


class TestUnifiedWatchDigestFlush:
    def test_price_drop_and_store_match_share_one_send(self):
        from app.db.models import ArbitrageDeal, PriceDropNotification, User
        from app.services.price_drop_service import flush_price_drop_emails

        user = _user()
        deal = SimpleNamespace(
            id=uuid.uuid4(),
            title="Shared digest deal",
            status="active",
            retailer="walmart",
            buy_platform="walmart",
            buy_price=Decimal("19.99"),
        )
        price_row = SimpleNamespace(
            user_id=user.id,
            deal_id=deal.id,
            old_price=Decimal("29.99"),
            new_price=Decimal("19.99"),
            status="pending",
            attempts=0,
        )
        store_row = SimpleNamespace(
            user_id=user.id,
            deal_id=deal.id,
            retailer="walmart",
            status="pending",
            attempts=0,
        )

        db = MagicMock()

        class Q:
            def __init__(self, kind):
                self.kind = kind

            def filter(self, *args, **kwargs):
                return self

            def order_by(self, *args):
                return self

            def limit(self, n):
                return self

            def distinct(self):
                return self

            def all(self):
                if self.kind == "price_users" or self.kind == "store_users":
                    return [(user.id,)]
                if self.kind == "price_rows":
                    return [price_row]
                if self.kind == "store_rows":
                    return [store_row]
                return []

            def first(self):
                if self.kind == "user":
                    return user
                if self.kind == "deal":
                    return deal
                return None  # no recent sent digest — not debounced

        def query(model):
            if model is PriceDropNotification.user_id:
                return Q("price_users")
            if model is StoreMatchNotification.user_id:
                return Q("store_users")
            if model is User:
                return Q("user")
            if model is ArbitrageDeal:
                return Q("deal")
            if model is PriceDropNotification:
                return Q("price_rows")
            if model is StoreMatchNotification:
                return Q("store_rows")
            return Q("other")

        db.query = query

        with patch("app.services.email_service.send_price_drop_alert_email", return_value=True) as send:
            stats = flush_price_drop_emails(db)

        assert stats["sent"] == 1
        assert stats["rows_sent"] == 2
        assert stats["store_rows_sent"] == 1
        assert send.call_count == 1
        args, kwargs = send.call_args
        assert args[0] == user.email
        assert len(args[1]) == 1
        assert len(kwargs["store_matches"]) == 1
        assert price_row.status == "sent"
        assert store_row.status == "sent"


class TestStoreDigestEmail:
    def test_store_matches_use_existing_watch_digest_sender(self):
        import inspect
        from app.services import email_service

        src = inspect.getsource(email_service.send_price_drop_alert_email)
        assert "store_matches" in src
        assert "New deals at stores you watch" in src
        assert "/watching" in src
        assert "MAILING_ADDRESS" in src
        for banned in ("hurry", "act fast", "limited time", "don't miss", "almost gone", "selling out"):
            assert banned not in src.lower()

    def test_store_only_digest_composes_without_price_drops(self):
        from app.services.email_service import send_price_drop_alert_email

        result = send_price_drop_alert_email(
            "store-watcher@test.com",
            [],
            first_name="Store",
            store_matches=[
                {
                    "title": "Walmart rollback test deal",
                    "deal_id": str(uuid.uuid4()),
                    "price": 19.99,
                    "retailer": "walmart",
                }
            ],
        )
        # No RESEND_API_KEY in tests — the important contract is safe compose,
        # not a live upstream send.
        assert result is False
