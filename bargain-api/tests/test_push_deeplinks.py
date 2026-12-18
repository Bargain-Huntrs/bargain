import asyncio
import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from app.services.notification_service import DealInfo, send_push


def test_push_uses_public_deal_detail_url_when_deal_id_exists():
    deal_id = uuid.uuid4()
    deal = DealInfo(
        deal_id=deal_id,
        asin="B012345678",
        title="Push test deal",
        buy_price=Decimal("20"),
        sell_price=Decimal("40"),
        net_profit=Decimal("10"),
        roi=Decimal("0.5"),
        deal_tier="arbitrage",
        buy_url="https://www.amazon.com/dp/B012345678",
    )

    with patch(
        "app.services.firebase_service.send_push_notification",
        new=AsyncMock(return_value={"status": "success"}),
    ) as send:
        assert asyncio.run(send_push(deal, "fcm-token")) is True

    assert send.await_args.kwargs["url"] == f"https://www.bargainhuntrs.com/deals/{deal_id}"


def test_push_falls_back_to_retailer_url_before_persistence():
    deal = DealInfo(
        asin="B012345678",
        title="Push test deal",
        buy_price=Decimal("20"),
        sell_price=Decimal("40"),
        net_profit=Decimal("10"),
        roi=Decimal("0.5"),
        deal_tier="arbitrage",
        buy_url="https://www.amazon.com/dp/B012345678",
    )

    with patch(
        "app.services.firebase_service.send_push_notification",
        new=AsyncMock(return_value={"status": "success"}),
    ) as send:
        assert asyncio.run(send_push(deal, "fcm-token")) is True

    assert send.await_args.kwargs["url"] == "https://www.amazon.com/dp/B012345678"
