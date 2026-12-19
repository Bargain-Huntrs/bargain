"""Tests for BOLO (be-on-lookout) deal matching + batched flush.

Pure-predicate tests cover the match semantics; mock-DB tests (shared
pattern from conftest/test_price_drop_alerts) cover match_new_deal and
flush behavior without needing SQLAlchemy.
"""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from app.services.bolo_matcher import (
    item_matches_deal,
    match_new_deal,
    match_item_against_recent_deals,
    flush_bolo_match_emails,
    _tokens,
)


class TestTokens:
    def test_strips_stopwords_and_punctuation(self):
        assert _tokens("Looking for a Dyson V15 under $400!") == ["dyson", "v15", "400"]

    def test_drops_single_chars(self):
        assert _tokens("a b cd") == ["cd"]

    def test_empty(self):
        assert _tokens("") == []
        assert _tokens("the a an") == []


class TestItemMatchesDeal:
    def test_all_tokens_required(self):
        assert item_matches_deal("dyson v15", None, "Dyson V15 Detect Absolute", Decimal("399")) is True
        assert item_matches_deal("dyson v15", None, "Dyson V12 Slim", Decimal("399")) is False

    def test_token_order_irrelevant(self):
        assert item_matches_deal("v15 dyson", None, "Dyson V15", Decimal("1")) is True

    def test_case_insensitive(self):
        assert item_matches_deal("PS5", None, "sony playstation ps5 disc", Decimal("350")) is True

    def test_no_tokens_no_match(self):
        assert item_matches_deal("the a", None, "Some Deal", Decimal("1")) is False
        assert item_matches_deal("", None, "Some Deal", Decimal("1")) is False

    def test_target_price_gate(self):
        assert item_matches_deal("ps5", Decimal("400"), "Sony PS5", Decimal("399.99")) is True
        assert item_matches_deal("ps5", Decimal("400"), "Sony PS5", Decimal("450")) is False

    def test_no_target_matches_any_price(self):
        assert item_matches_deal("ps5", None, "Sony PS5", Decimal("9999")) is True

    def test_target_with_null_deal_price_fails(self):
        assert item_matches_deal("ps5", Decimal("400"), "Sony PS5", None) is False


def _item(**over):
    it = SimpleNamespace(
        id=uuid.uuid4(), user_id=uuid.uuid4(), list_type="bolo",
        title="dyson v15", target_price=None, matched_deal_id=None, matched_at=None,
        is_active=True,
    )
    for k, v in over.items():
        setattr(it, k, v)
    return it


def _deal(**over):
    d = SimpleNamespace(
        id=uuid.uuid4(), title="Dyson V15 Detect Absolute Cordless Vacuum",
        buy_price=Decimal("379.00"), retailer="walmart", buy_platform="walmart",
        status="active",
    )
    for k, v in over.items():
        setattr(d, k, v)
    return d


def _db_returning(items):
    """Mock db whose query(UserListItem).filter(...).all() returns items."""
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.all.return_value = list(items)
    db.query.return_value = q
    return db


class TestMatchNewDeal:
    def test_matching_item_gets_linked_and_queued(self):
        item = _item()
        deal = _deal()
        db = _db_returning([item])
        n = match_new_deal(db, deal)
        assert n == 1
        assert item.matched_deal_id == deal.id
        assert item.matched_at is not None
        # one notification row was staged in the same transaction
        assert db.add.call_count == 1

    def test_non_matching_item_untouched(self):
        item = _item(title="roomba j7")
        db = _db_returning([item])
        assert match_new_deal(db, _deal()) == 0
        assert item.matched_deal_id is None
        assert db.add.call_count == 0

    def test_target_price_respected(self):
        item = _item(target_price=Decimal("300"))
        db = _db_returning([item])
        assert match_new_deal(db, _deal(buy_price=Decimal("379"))) == 0
        db2 = _db_returning([item])
        assert match_new_deal(db2, _deal(buy_price=Decimal("250"))) == 1

    def test_matcher_error_returns_zero(self):
        db = MagicMock()
        db.query.side_effect = RuntimeError("db down")
        assert match_new_deal(db, _deal()) == 0


class TestMatchItemOnCreate:
    def test_links_cheapest_matching_recent_deal(self):
        item = _item()
        cheap = _deal(buy_price=Decimal("250"))
        pricey = _deal(buy_price=Decimal("500"))
        other = _deal(title="Roomba j7 Robot Vacuum")
        db = _db_returning([pricey, other, cheap])
        assert match_item_against_recent_deals(db, item) is True
        assert item.matched_deal_id == cheap.id
        assert db.add.call_count == 1

    def test_no_match_returns_false(self):
        item = _item(title="nintendo switch")
        db = _db_returning([_deal()])
        assert match_item_against_recent_deals(db, item) is False
        assert item.matched_deal_id is None


class TestFlush:
    def _flush_db(self, user, rows, deal):
        """Mock db keyed by query order for flush_bolo_match_emails."""
        db = MagicMock()
        calls = {"n": 0}

        class Q:
            def __init__(self, model):
                self.model = model

            def filter(self, *a, **k):
                return self

            def distinct(self):
                return self

            def order_by(self, *a, **k):
                return self

            def limit(self, *a, **k):
                return self

            def all(self):
                if self.model.__name__ == "BoloMatchNotification" and self._distinct_user:
                    return [(user.id,)]
                if self.model.__name__ == "BoloMatchNotification":
                    return rows
                return []

            def first(self):
                if self.model.__name__ == "User":
                    return user
                if self.model.__name__ == "ArbitrageDeal":
                    return deal
                return None

        def query(model):
            q = Q(model)
            q._distinct_user = True
            return q

        db.query.side_effect = query
        return db

    def test_empty_queue_noop(self):
        db = MagicMock()
        q = MagicMock()
        q.filter.return_value = q
        q.distinct.return_value = q
        q.all.return_value = []
        db.query.return_value = q
        stats = flush_bolo_match_emails(db)
        assert stats["users"] == 0

    def test_compose_path_no_raise(self):
        """Email send path is exercised — send_bolo_match_email returns
        False without a RESEND key but must not raise."""
        from app.services.email_service import send_bolo_match_email

        matches = [
            {"item_title": "dyson v15", "title": "Dyson V15 Detect", "deal_id": str(uuid.uuid4()), "price": 379.0, "retailer": "walmart"},
        ]
        assert send_bolo_match_email("hunter@test.com", matches, first_name="Test") is False

    def test_email_no_scarcity_copy(self):
        import inspect
        from app.services import email_service

        src = inspect.getsource(email_service.send_bolo_match_email)
        for banned in ("hurry", "act fast", "limited time", "don't miss", "almost gone", "selling out"):
            assert banned not in src.lower(), f"scarcity copy '{banned}' in bolo email"
        assert "MAILING_ADDRESS" in src
