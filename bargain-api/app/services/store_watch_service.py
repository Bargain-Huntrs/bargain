"""Store/retailer-level watch matching for newly ingested deals.

Store watches are deliberately feed-driven: when a NEW ``ArbitrageDeal`` is
inserted for a watched canonical retailer, each watcher gets one pending
``StoreMatchNotification``. The existing 15-minute watch-digest flush turns
those rows into a batched email — this module never sends mail directly and
never raises back into ingestion.
"""
import logging
from datetime import datetime

from app.services.retailer_names import canonicalize_retailer

logger = logging.getLogger(__name__)


def canonical_store_retailer(value) -> str:
    """Normalize a public slug/display name/feed retailer key for watches."""
    return canonicalize_retailer(str(value or ""))


def match_store_watches_for_new_deal(db, deal) -> int:
    """Queue store-watch matches for a newly inserted deal. Never raises.

    This runs inside the ingestion transaction after ``db.flush()`` assigns
    ``deal.id``; rows therefore ride the same commit as the deal itself. It
    intentionally does not commit or rollback — either would corrupt the
    caller's transaction boundary.
    """
    try:
        if deal is None or getattr(deal, "id", None) is None:
            return 0
        if getattr(deal, "status", "active") != "active":
            return 0

        retailer = canonical_store_retailer(
            getattr(deal, "retailer", None) or getattr(deal, "buy_platform", None)
        )
        if not retailer or retailer == "unknown":
            return 0

        from app.db.models import StoreMatchNotification, StoreWatch, User

        rows = (
            db.query(StoreWatch, User)
            .join(User, StoreWatch.user_id == User.id)
            .filter(
                StoreWatch.retailer == retailer,
                User.is_active == True,  # noqa: E712
            )
            .all()
        )
        if not rows:
            return 0

        created = 0
        for watch, user in rows:
            try:
                if getattr(user, "price_drop_alerts_enabled", True) is False:
                    continue
                if getattr(user, "email_deal_alerts", True) is False:
                    continue

                # The table has a user+deal unique constraint, but check first
                # so a retry/duplicate ingestion path never turns a notification
                # collision into a failed feed commit.
                existing = (
                    db.query(StoreMatchNotification)
                    .filter(
                        StoreMatchNotification.user_id == watch.user_id,
                        StoreMatchNotification.deal_id == deal.id,
                    )
                    .first()
                )
                if existing is not None:
                    continue

                db.add(
                    StoreMatchNotification(
                        user_id=watch.user_id,
                        deal_id=deal.id,
                        watch_id=watch.id,
                        retailer=retailer,
                        status="pending",
                        attempts=0,
                        created_at=datetime.utcnow(),
                    )
                )
                created += 1
            except Exception as exc:
                logger.warning(f"store-watch: watch {getattr(watch, 'id', '?')} eval failed: {exc}")
                continue

        if created:
            logger.info(f"store-watch: deal {deal.id} ({retailer}) matched {created} watch(es)")
        return created
    except Exception as exc:  # critical: matching must never break ingestion
        logger.warning(f"store-watch matching skipped for deal {getattr(deal, 'id', '?')}: {exc}")
        return 0
