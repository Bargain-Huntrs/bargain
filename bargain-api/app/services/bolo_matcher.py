"""BOLO (be-on-lookout) matching for ``user_list_items.list_type='bolo'``.

1. Ingestion calls ``match_new_deal(db, deal)`` right after a new
   ``ArbitrageDeal`` row is added (id assigned via flush) — matching items
   get ``matched_deal_id`` + ``matched_at`` and a pending
   ``BoloMatchNotification`` row, all in the deal's own commit.
2. ``create_list_item`` calls ``match_item_against_recent_deals`` so a new
   BOLO entry links an already-ingested deal instead of waiting days.
3. The scheduler's flush loop calls ``flush_bolo_match_emails(db)`` —
   batched per-user alert emails, debounced, failure-isolated.

Match semantics: every meaningful token in the item title must appear in
the deal title (case-insensitive substring — "dyson v15" hits "Dyson V15
Detect Absolute"), and when the item sets ``target_price`` the deal's
``buy_price`` must not exceed it. One match per item — ``matched_deal_id``
is single-valued, so a hit consumes the item's slot.
"""
import logging
import re
from datetime import datetime, timedelta
from decimal import Decimal

logger = logging.getLogger(__name__)

# Cap matches per email; overflow rows stay pending for the next batch.
MAX_MATCHES_PER_EMAIL = 20
MAX_SEND_ATTEMPTS = 3
# Min hours between BOLO emails per user — matches are rare but ingestion
# bursts can still cluster hits.
DEBOUNCE_HOURS = 4
# Item-creation match scans this far back in active deals.
RECENT_DEAL_DAYS = 30

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Filler words that carry no product signal — filtered out of item titles
# before matching so "looking for a ps5" still keys on ps5.
_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "on", "at", "to", "for",
    "with", "under", "over", "less", "than", "more", "best", "any",
    "new", "used", "cheap", "deal", "price", "buy", "want", "wanted",
    "need", "needed", "looking", "lf", "iso", "hunting", "hunt",
}


def _tokens(title: str) -> list[str]:
    return [
        t
        for t in _TOKEN_RE.findall((title or "").lower())
        if len(t) > 1 and t not in _STOPWORDS
    ]


def item_matches_deal(item_title, item_target_price, deal_title, deal_buy_price) -> bool:
    """Pure match predicate — kept side-effect free for tests."""
    want = _tokens(item_title)
    if not want:
        return False
    hay = (deal_title or "").lower()
    if not all(tok in hay for tok in want):
        return False
    if item_target_price is not None:
        if deal_buy_price is None or Decimal(str(deal_buy_price)) > Decimal(str(item_target_price)):
            return False
    return True


def match_new_deal(db, deal) -> int:
    """Link ``deal`` to matching active unmatched BOLO items + queue alerts.

    Called inside the ingest transaction (after flush assigns deal.id), so
    matches ride the same commit — a matcher bug must never break ingest,
    hence the caller-visible NEVER-raises contract.
    """
    from app.db.models import BoloMatchNotification, UserListItem

    try:
        items = (
            db.query(UserListItem)
            .filter(
                UserListItem.list_type == "bolo",
                UserListItem.is_active == True,  # noqa: E712
                UserListItem.matched_deal_id.is_(None),
            )
            .all()
        )
        matched = 0
        now = datetime.utcnow()
        for item in items:
            if not item_matches_deal(item.title, item.target_price, deal.title, deal.buy_price):
                continue
            item.matched_deal_id = deal.id
            item.matched_at = now
            db.add(
                BoloMatchNotification(
                    user_id=item.user_id,
                    deal_id=deal.id,
                    item_id=item.id,
                    status="pending",
                )
            )
            matched += 1
        if matched:
            logger.info(f"bolo: deal {deal.id} matched {matched} item(s)")
        return matched
    except Exception as exc:  # never break ingestion on a matcher bug
        logger.warning(f"bolo match_new_deal failed: {exc}")
        return 0


def match_item_against_recent_deals(db, item, days: int = RECENT_DEAL_DAYS) -> bool:
    """On item creation — link the best recent active deal, if any.

    Picks the cheapest matching buy_price (the best find for the lookout);
    returns True when the item got linked.
    """
    from app.db.models import ArbitrageDeal, BoloMatchNotification

    if item.matched_deal_id:
        return True
    try:
        cutoff = datetime.utcnow() - timedelta(days=days)
        deals = (
            db.query(ArbitrageDeal)
            .filter(ArbitrageDeal.status == "active", ArbitrageDeal.created_at >= cutoff)
            .all()
        )
        candidates = [
            d
            for d in deals
            if item_matches_deal(item.title, item.target_price, d.title, d.buy_price)
        ]
        if not candidates:
            return False
        best = min(candidates, key=lambda d: d.buy_price if d.buy_price is not None else Decimal("1e18"))
        item.matched_deal_id = best.id
        item.matched_at = datetime.utcnow()
        db.add(
            BoloMatchNotification(
                user_id=item.user_id,
                deal_id=best.id,
                item_id=item.id,
                status="pending",
            )
        )
        return True
    except Exception as exc:
        logger.warning(f"bolo match_item_against_recent_deals failed: {exc}")
        return False


def _user_debounced(db, user_id, now) -> bool:
    from app.db.models import BoloMatchNotification

    since = now - timedelta(hours=DEBOUNCE_HOURS)
    return (
        db.query(BoloMatchNotification)
        .filter(
            BoloMatchNotification.user_id == user_id,
            BoloMatchNotification.status == "sent",
            BoloMatchNotification.sent_at >= since,
        )
        .first()
        is not None
    )


def flush_bolo_match_emails(db) -> dict:
    """Send batched BOLO-match emails for users with pending rows.

    Max one email per user per DEBOUNCE_HOURS; debounced users keep their
    rows pending. Per-user failure isolation — one bad send never blocks
    the others. Mirrors flush_price_drop_emails.
    """
    from app.db.models import ArbitrageDeal, BoloMatchNotification, User, UserListItem
    from app.services.email_service import send_bolo_match_email

    stats = {"users": 0, "sent": 0, "debounced": 0, "failed": 0, "rows_sent": 0}
    now = datetime.utcnow()

    user_ids = [
        row[0]
        for row in db.query(BoloMatchNotification.user_id)
        .filter(BoloMatchNotification.status == "pending")
        .distinct()
        .all()
    ]
    stats["users"] = len(user_ids)

    for user_id in user_ids:
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if (
                user is None
                or not getattr(user, "is_active", False)
                or getattr(user, "email_deal_alerts", True) is False
            ):
                continue

            if _user_debounced(db, user_id, now):
                stats["debounced"] += 1
                continue

            rows = (
                db.query(BoloMatchNotification)
                .filter(
                    BoloMatchNotification.user_id == user_id,
                    BoloMatchNotification.status == "pending",
                )
                .order_by(BoloMatchNotification.created_at.asc())
                .limit(MAX_MATCHES_PER_EMAIL)
                .all()
            )
            if not rows:
                continue

            matches = []
            for row in rows:
                deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == row.deal_id).first()
                if deal is None or deal.status != "active":
                    row.status = "failed"
                    row.attempts = (row.attempts or 0) + 1
                    continue
                item_title = ""
                if row.item_id:
                    item = db.query(UserListItem).filter(UserListItem.id == row.item_id).first()
                    item_title = (item.title if item else "") or ""
                matches.append(
                    {
                        "item_title": item_title,
                        "title": deal.title,
                        "deal_id": str(deal.id),
                        "price": float(deal.buy_price or 0),
                        "retailer": deal.retailer or deal.buy_platform or "",
                    }
                )

            sendable = [r for r in rows if r.status == "pending"]
            if not matches:
                db.commit()
                continue

            ok = send_bolo_match_email(user.email, matches, first_name=user.first_name)
            if ok:
                for row in sendable:
                    row.status = "sent"
                    row.sent_at = now
                stats["sent"] += 1
                stats["rows_sent"] += len(sendable)
            else:
                for row in sendable:
                    row.attempts = (row.attempts or 0) + 1
                    if row.attempts >= MAX_SEND_ATTEMPTS:
                        row.status = "failed"
                stats["failed"] += 1
            db.commit()
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            stats["failed"] += 1
            logger.warning(f"bolo-match flush failed for user {user_id}: {exc}")
            continue

    return stats
