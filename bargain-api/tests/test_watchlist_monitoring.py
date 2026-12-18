"""Watchlist monitoring and target-price alert tests."""
import asyncio
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from app.db.models import Alert, PriceSnapshot, User, WatchlistItem
from app.routers.auth import create_access_token
from app.services.watchlist_service import (
    refresh_watchlist_item_price,
    retailer_label_from_url,
    watchlist_item_due,
)


def _user(**overrides):
    user = User(
        id=uuid.uuid4(),
        email="watch@test.com",
        first_name="Watch",
        last_name="Tester",
        subscription_tier="hunter",
        email_verified=True,
        email_deal_alerts=True,
        is_active=True,
    )
    for key, value in overrides.items():
        setattr(user, key, value)
    return user


def _item(user, **overrides):
    item = WatchlistItem(
        id=uuid.uuid4(),
        user_id=user.id,
        item_name="Target test product",
        target_price=Decimal("20.00"),
        current_price=Decimal("25.00"),
        retailers=[{"url": "https://www.example.com/products/very-long-watchlist-item", "price": 25.0}],
        created_at=datetime.utcnow() - timedelta(days=2),
    )
    for key, value in overrides.items():
        setattr(item, key, value)
    return item


def test_target_crossing_creates_one_alert_and_bounded_snapshot_retailer(db_mock):
    async def run():
        user = _user()
        item = _item(user)
        db_mock.all_return_for(Alert, [])

        with patch("app.services.watchlist_service.fetch_price", new=AsyncMock(return_value=(Decimal("18.99"), None))):
            price, alert = await refresh_watchlist_item_price(db_mock, item, user=user, url=item.retailers[0]["url"])
            second_price, second_alert = await refresh_watchlist_item_price(db_mock, item, user=user, url=item.retailers[0]["url"])
        return user, item, price, alert, second_price, second_alert

    user, item, price, alert, second_price, second_alert = asyncio.run(run())
    assert price == Decimal("18.99")
    assert second_price == Decimal("18.99")
    assert alert is not None
    assert second_alert is None
    assert alert.type == "watchlist_target"
    assert "Verify the live merchant price" in alert.description
    assert item.retailers[0]["target_hit"] is True

    snapshots = [obj for obj in db_mock.added if isinstance(obj, PriceSnapshot)]
    assert snapshots
    assert snapshots[0].retailer == "example.com"
    assert len(snapshots[0].retailer) <= 100


def test_recovery_allows_realert_on_next_crossing(db_mock):
    async def run():
        user = _user()
        item = _item(user)
        db_mock.all_return_for(Alert, [])
        url = item.retailers[0]["url"]

        with patch("app.services.watchlist_service.fetch_price", new=AsyncMock(return_value=(Decimal("18.99"), None))):
            _, first_alert = await refresh_watchlist_item_price(db_mock, item, user=user, url=url)

        with patch("app.services.watchlist_service.fetch_price", new=AsyncMock(return_value=(Decimal("24.99"), None))):
            await refresh_watchlist_item_price(db_mock, item, user=user, url=url)

        with patch("app.services.watchlist_service.fetch_price", new=AsyncMock(return_value=(Decimal("19.99"), None))):
            _, second_alert = await refresh_watchlist_item_price(db_mock, item, user=user, url=url)
        return item, first_alert, second_alert

    item, first_alert, second_alert = asyncio.run(run())
    assert first_alert is not None
    assert item.retailers[0]["target_hit"] is True
    assert second_alert is not None


def test_email_opt_out_still_creates_dashboard_watchlist_alert(db_mock):
    async def run():
        user = _user(email_deal_alerts=False)
        item = _item(user)
        db_mock.all_return_for(Alert, [])

        with patch("app.services.watchlist_service.fetch_price", new=AsyncMock(return_value=(Decimal("18.99"), None))):
            with patch("app.services.alert_service._send_email", return_value=True) as send:
                _, alert = await refresh_watchlist_item_price(db_mock, item, user=user, url=item.retailers[0]["url"])
        return alert, send

    alert, send = asyncio.run(run())
    assert alert is not None
    assert alert.status == "pending"
    send.assert_not_called()


def test_watchlist_due_uses_metadata_checked_at():
    user = _user()
    item = _item(user)
    assert watchlist_item_due(item, now=datetime.utcnow()) is True

    item.retailers[0]["checked_at"] = datetime.utcnow().isoformat()
    assert watchlist_item_due(item, now=datetime.utcnow()) is False

    item.retailers[0]["checked_at"] = (datetime.utcnow() - timedelta(hours=13)).isoformat()
    assert watchlist_item_due(item, now=datetime.utcnow()) is True


def test_retailer_label_is_hostname_and_bounded():
    long_url = "https://www.example.com/" + "x" * 300
    assert retailer_label_from_url(long_url) == "example.com"


def test_watchlist_create_response_matches_list_shape(client, db_mock):
    """Mobile reloads after create, but API clients must not see a narrower
    create shape than list/refresh for the same resource."""
    user = _user()
    db_mock.first_return = user
    token = create_access_token(str(user.id))
    url = "https://www.example.com/products/watchlist-response-shape"

    with patch("app.routers.watchlist.validate_public_retailer_url", new=AsyncMock(return_value=url)):
        with patch("app.routers.watchlist.refresh_watchlist_item_price", new=AsyncMock(return_value=(Decimal("19.99"), None))):
            resp = client.post(
                "/api/v1/watchlist",
                headers={"Authorization": f"Bearer {token}"},
                json={"item_name": "Shape test", "retailer_url": url, "target_price": 20.0},
            )

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["item_name"] == "Shape test"
    assert "retailers" in data
    assert data["retailers"][0]["url"] == url
    assert "created_at" in data


def test_watchlist_refresh_response_matches_list_shape(client, db_mock):
    user = _user()
    item = _item(user)
    db_mock.first_return = user
    db_mock.first_return_for(WatchlistItem, item)
    token = create_access_token(str(user.id))
    url = item.retailers[0]["url"]

    with patch("app.routers.watchlist.validate_public_retailer_url", new=AsyncMock(return_value=url)):
        with patch("app.routers.watchlist.refresh_watchlist_item_price", new=AsyncMock(return_value=(Decimal("19.99"), None))):
            resp = client.post(
                f"/api/v1/watchlist/{item.id}/refresh",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["id"] == str(item.id)
    assert "retailers" in data
    assert "created_at" in data
