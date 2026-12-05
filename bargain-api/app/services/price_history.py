"""Persistent price-history capture for deal ingestion pipelines."""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

logger = logging.getLogger(__name__)

SNAPSHOT_INTERVAL = timedelta(hours=6)


def record_price_snapshot(
    db_session,
    item_id: str,
    retailer: str,
    price: Any,
    *,
    now: Optional[datetime] = None,
) -> bool:
    """Record a price point at most once per item/retailer interval.

    Ingestion runs are frequent and often refresh the same catalog rows. A
    six-hour dedupe window gives price charts meaningful time series without
    writing a duplicate row for every scraper pass.
    """
    if db_session is None or not item_id or not retailer or price in (None, ""):
        return False
    try:
        price = Decimal(str(price))
    except Exception:
        return False
    if price <= 0:
        return False

    now = now or datetime.utcnow()
    try:
        from app.db.models import PriceSnapshot

        existing = (
            db_session.query(PriceSnapshot)
            .filter(
                PriceSnapshot.item_id == str(item_id),
                PriceSnapshot.retailer == retailer.lower(),
                PriceSnapshot.timestamp >= now - SNAPSHOT_INTERVAL,
            )
            .first()
        )
        if existing:
            return False
        db_session.add(
            PriceSnapshot(
                item_id=str(item_id),
                retailer=retailer.lower(),
                price=price,
                currency="USD",
                timestamp=now,
            )
        )
        db_session.commit()
        return True
    except Exception as e:
        logger.debug(f"Price snapshot skipped for {retailer}/{item_id}: {e}")
        try:
            db_session.rollback()
        except Exception:
            pass
        return False
