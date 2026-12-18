"""Cross-feature integrity regressions for deal math, coupons, and auth tokens."""
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from app.routers.arbitrage import _deal_to_response
from app.routers.auth import create_access_token


def _user(role="user", tier="hunter"):
    return SimpleNamespace(
        id=uuid.uuid4(),
        role=role,
        subscription_tier=tier,
        is_active=True,
        email=f"{role}@test.com",
        first_name="Test",
    )


def _consumer_discount_deal():
    """Retail markdown rows misuse sell_price as the merchant reference price."""
    return SimpleNamespace(
        id=uuid.uuid4(),
        asin="B0CONSUMER",
        title="Consumer markdown",
        image_url=None,
        buy_url="https://example.com/deal",
        buy_price=Decimal("20.00"),
        sell_price=Decimal("40.00"),
        sell_platform="amazon",
        historical_avg=Decimal("40.00"),
        discrepancy=None,
        deal_tier="arbitrage",
        retailer="amazon",
        buy_platform="amazon",
        deal_source="online",
        net_profit=Decimal("20.00"),
        roi=0.5,
        total_costs=None,
        platform_fee=None,
        bsr=None,
        category=None,
        niche=None,
        is_profitable=True,
        status="active",
        detected_at=datetime.utcnow(),
    )


def test_public_deal_response_does_not_call_plain_retail_discount_profitable():
    resp = _deal_to_response(_consumer_discount_deal())

    assert resp.is_profitable is False
    assert resp.net_profit is None
    assert resp.roi is None


def test_public_deal_response_preserves_comp_backed_resale_profitability():
    deal = _consumer_discount_deal()
    deal.sell_platform = "ebay"
    deal.total_costs = Decimal("5.00")
    deal.platform_fee = Decimal("4.00")
    deal.net_profit = Decimal("12.00")
    deal.roi = 0.6

    resp = _deal_to_response(deal)

    assert resp.is_profitable is True
    assert resp.net_profit == 12.0
    assert resp.roi == 0.6


def test_coupon_apply_omits_resale_profit_for_plain_consumer_discount(client, db_mock):
    user = _user()
    deal = _consumer_discount_deal()
    coupon = SimpleNamespace(
        id=uuid.uuid4(),
        code="SAVE10",
        retailer="amazon",
        title="$10 off",
        discount_type="fixed",
        discount_value=Decimal("10.00"),
        min_purchase=None,
        max_discount=None,
        status="active",
        expires_at=None,
        times_used=0,
    )
    db_mock.first_return = user
    db_mock.first_return_for(type(deal), deal)  # not used; documents the mock shape
    db_mock.first_return_for(__import__("app.db.models", fromlist=["ArbitrageDeal"]).ArbitrageDeal, deal)
    db_mock.first_return_for(__import__("app.db.models", fromlist=["CouponCode"]).CouponCode, coupon)

    token = create_access_token(str(user.id))
    resp = client.post(
        "/api/v1/coupons/apply",
        json={"deal_id": str(deal.id), "coupon_id": str(coupon.id)},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["effective_buy_price"] == 10.0
    assert body["original_net_profit"] is None
    assert body["new_net_profit"] is None
    assert body["original_roi"] is None
    assert body["new_roi"] is None
    assert body["resale_math_source"] == "none"


def test_password_reset_token_is_single_use(client, db_mock, monkeypatch):
    from app.db.models import PasswordResetToken

    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="reset@test.com",
        first_name="Reset",
        is_active=True,
        hashed_password="old",
        refresh_token=None,
    )
    db_mock.first_return = user

    resp = client.post("/api/v1/auth/forgot-password", json={"email": user.email})
    assert resp.status_code == 200, resp.text

    reset_rows = [obj for obj in db_mock.added if isinstance(obj, PasswordResetToken)]
    assert reset_rows, "forgot-password must persist a one-time reset-token row"
    row = reset_rows[0]

    # Reconstruct the signed token the same way the route does, using the persisted jti.
    from jose import jwt
    from app.core.config import settings
    token = jwt.encode(
        {"sub": str(user.id), "type": "password_reset", "jti": row.jti, "exp": datetime.utcnow() + timedelta(hours=1)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    db_mock.first_return_for(PasswordResetToken, row)
    first = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "Newpass123"})
    assert first.status_code == 200, first.text
    assert row.used_at is not None

    second = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "Otherpass123"})
    assert second.status_code == 400


def test_dropship_purchases_fail_closed_by_default(monkeypatch):
    from fastapi import HTTPException
    from app.core.config import settings
    from app.routers.dropship import _require_purchases_enabled

    monkeypatch.setattr(settings, "DROPSHIP_PURCHASES_ENABLED", False)
    try:
        _require_purchases_enabled()
        raise AssertionError("purchases must be disabled by default")
    except HTTPException as exc:
        assert exc.status_code == 503
        assert "review" in exc.detail.lower() or "disabled" in exc.detail.lower()


def test_seeded_dropship_catalog_is_explicitly_marked_demo(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.config import settings
    from app.db.models import DropshipPool, DropshipProduct
    from app.routers.dropship import _product_out, _seed

    monkeypatch.setattr(settings, "DROPSHIP_DEMO_MODE", True)
    engine = create_engine("sqlite:///:memory:")
    DropshipProduct.__table__.create(engine)
    DropshipPool.__table__.create(engine)
    db = sessionmaker(bind=engine)()
    try:
        _seed(db)
        product = db.query(DropshipProduct).first()
        assert product is not None
        assert product.source == "curated"
        assert product.status == "demo"
        out = _product_out(product, set(), set())
        assert out["is_demo"] is True
        assert out["verification_status"] == "sample_unverified"
    finally:
        db.close()


def test_demo_catalog_hides_when_demo_mode_disabled(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.config import settings
    from app.db.models import DropshipPool, DropshipProduct
    from app.routers.dropship import _seed

    engine = create_engine("sqlite:///:memory:")
    DropshipProduct.__table__.create(engine)
    DropshipPool.__table__.create(engine)
    db = sessionmaker(bind=engine)()
    try:
        monkeypatch.setattr(settings, "DROPSHIP_DEMO_MODE", True)
        _seed(db)
        assert db.query(DropshipProduct).filter(DropshipProduct.is_active == True).count() > 0
        monkeypatch.setattr(settings, "DROPSHIP_DEMO_MODE", False)
        _seed(db)
        assert db.query(DropshipProduct).filter(
            DropshipProduct.source == "curated",
            DropshipProduct.is_active == True,
        ).count() == 0
    finally:
        db.close()


def test_demo_pool_never_becomes_purchasable_even_if_global_gate_enabled(monkeypatch):
    from fastapi import HTTPException
    from app.core.config import settings
    from app.routers.dropship import _require_purchasable_pool

    monkeypatch.setattr(settings, "DROPSHIP_PURCHASES_ENABLED", True)
    pool = SimpleNamespace(product=SimpleNamespace(source="curated", status="demo"))
    try:
        _require_purchasable_pool(pool)
        raise AssertionError("sample pools must never accept real-money commits")
    except HTTPException as exc:
        assert exc.status_code == 409
        assert "sample" in exc.detail.lower()


def test_passkey_login_uses_full_auth_user_payload_shape():
    from app.routers.auth import _user_payload

    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="passkey@test.com",
        first_name="Pass",
        last_name="Key",
        nickname="pk",
        role="user",
        subscription_tier="pro",
        subscribed_niches=["tech"],
        phone_number=None,
        email_verified=True,
        phone_verified=False,
    )
    payload = _user_payload(user)
    assert payload["subscriptionTier"] == "pro"
    assert payload["subscribedNiches"] == ["tech"]
    assert payload["nickname"] == "pk"


def test_login_streak_uses_calendar_days_not_elapsed_24_hours():
    from app.routers.auth import _login_streak_transition

    # 11pm yesterday -> 1am today is only two elapsed hours, but it is a
    # consecutive calendar-day login and must continue the streak.
    last_login = datetime(2026, 1, 1, 23, 0)
    now = datetime(2026, 1, 2, 1, 0)
    assert _login_streak_transition(last_login, 3, now) == (4, 20)

    # Same-day repeat preserves the streak but does not mint more Aura.
    assert _login_streak_transition(datetime(2026, 1, 2, 8, 0), 4, now) == (4, 0)

    # A gap longer than one calendar day restarts at the first-day bonus.
    assert _login_streak_transition(datetime(2025, 12, 30, 23, 0), 9, now) == (1, 5)


def test_next_aura_tier_is_the_lowest_threshold_above_current_points():
    from app.routers.community import _next_aura_tier

    assert _next_aura_tier(0) == ("elite", 1000)
    assert _next_aura_tier(500) == ("elite", 500)
    assert _next_aura_tier(1000) == ("goat", 9000)
    assert _next_aura_tier(10000) == (None, 0)


def test_push_registration_creates_per_device_token_row(client, db_mock):
    from app.db.models import PushDeviceToken

    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="push@test.com",
        role="user",
        is_active=True,
        fcm_token=None,
        push_notifications=False,
    )
    db_mock.first_return = user
    token = create_access_token(str(user.id))

    resp = client.post(
        "/api/v1/notifications/push/register",
        json={"token": "device-token-1", "platform": "web"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200, resp.text
    rows = [obj for obj in db_mock.added if isinstance(obj, PushDeviceToken)]
    assert len(rows) == 1
    assert rows[0].user_id == user.id
    assert rows[0].token == "device-token-1"
    assert rows[0].platform == "web"
    assert user.push_notifications is True
    assert user.fcm_token == "device-token-1"


def test_push_registration_moves_same_device_token_to_current_account(client, db_mock):
    from app.db.models import PushDeviceToken

    old_user_id = uuid.uuid4()
    user = SimpleNamespace(
        id=uuid.uuid4(),
        email="newpush@test.com",
        role="user",
        is_active=True,
        fcm_token=None,
        push_notifications=False,
    )
    existing = PushDeviceToken(
        user_id=old_user_id,
        token="shared-device-token",
        platform="android",
    )
    db_mock.first_return = user
    db_mock.first_return_for(PushDeviceToken, existing)
    token = create_access_token(str(user.id))

    resp = client.post(
        "/api/v1/notifications/push/register",
        json={"token": "shared-device-token", "platform": "web"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200, resp.text
    assert existing.user_id == user.id
    assert existing.platform == "web"
    assert existing.revoked_at is None


def test_amazon_product_url_only_accepts_real_asin_shape():
    from app.services.affiliate_service import amazon_product_url

    assert amazon_product_url("B08N5WRWNW") == "https://www.amazon.com/dp/B08N5WRWNW"
    assert amazon_product_url("40b4e6ca2ef6e136182c") == ""
    assert amazon_product_url("impact_adorama_abc123") == ""


def test_broken_legacy_amazon_urls_are_detected():
    from app.services.affiliate_service import is_broken_amazon_product_url

    assert is_broken_amazon_product_url("https://www.amazon.com/dp/40b4e6ca2ef6e136182c?tag=x") is True
    assert is_broken_amazon_product_url("https://www.amazon.com/gp/product/c0e6525a484fca5478d5") is True
    assert is_broken_amazon_product_url("https://www.amazon.com/dp/B08N5WRWNW?tag=x") is False
    assert is_broken_amazon_product_url("https://adorama.com/product") is False


def test_deal_notification_does_not_fabricate_amazon_link_from_hash_id():
    from app.services.notification_service import DealInfo

    deal = SimpleNamespace(
        id=uuid.uuid4(),
        asin="40b4e6ca2ef6e136182c",
        title="Legacy feed row",
        buy_price=Decimal("10.00"),
        sell_price=Decimal("20.00"),
        net_profit=Decimal("10.00"),
        roi=0.5,
        deal_tier="clearance",
        buy_url=None,
        image_url=None,
        category=None,
        niche=None,
        retailer="adorama",
        buy_platform="adorama",
    )

    assert DealInfo.from_deal(deal).buy_url == ""


def test_alert_does_not_fabricate_amazon_link_from_hash_id():
    from app.services.alert_service import create_alert_for_opportunity

    user = SimpleNamespace(
        id=uuid.uuid4(),
        subscription_tier="pro",
        glitch_alerts=True,
        alert_max_per_day=0,
    )
    deal = SimpleNamespace(
        asin="c0e6525a484fca5478d5",
        title="Legacy feed row",
        buy_price=Decimal("10.00"),
        sell_price=Decimal("20.00"),
        net_profit=Decimal("10.00"),
        roi=0.5,
        deal_tier="clearance",
        buy_url=None,
    )

    class NoRecentAlerts:
        def query(self, *args, **kwargs):
            raise AssertionError("test patches dedupe/count helpers")

        def add(self, obj):
            pass

        def commit(self):
            pass

        def refresh(self, obj):
            pass


    with patch("app.services.alert_service._recent_alert_for_asin", return_value=False), \
         patch("app.services.alert_service._count_alerts_today", return_value=0):
        alert = create_alert_for_opportunity(NoRecentAlerts(), user, deal)

    assert alert is not None
    assert alert.source_url is None


def test_trusted_forgot_password_worker_is_rate_limited_by_end_user_ip(client, monkeypatch):
    from app.core.config import settings
    from app.core.rate_limit import _RATE_LIMIT_STATE

    monkeypatch.setattr(settings, "INTERNAL_API_KEY", "internal-test-key")
    _RATE_LIMIT_STATE.clear()
    headers = {"x-internal-key": "internal-test-key", "x-bargain-client-ip": "203.0.113.44"}
    codes = [
        client.post("/api/v1/auth/forgot-password", json={"email": "nobody@test.com"}, headers=headers).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [200] * 5
    assert codes[5] == 429


def test_deal_response_drops_non_web_feed_urls():
    deal = _consumer_discount_deal()
    deal.buy_url = 'javascript:alert(1)'
    deal.image_url = 'data:text/html;base64,PHNjcmlwdD4='

    resp = _deal_to_response(deal)

    assert resp.buy_url is None
    assert resp.image_url is None


def test_deal_click_redirect_rejects_non_web_feed_url(db_mock):
    import asyncio
    from fastapi import HTTPException
    from app.db.models import ArbitrageDeal
    from app.routers.arbitrage import track_deal_click

    deal = _consumer_discount_deal()
    deal.buy_url = 'javascript:alert(1)'
    db_mock.first_return_for(ArbitrageDeal, deal)

    try:
        asyncio.run(track_deal_click(deal_id=deal.id, db=db_mock, request=None))
        raised = None
    except HTTPException as exc:
        raised = exc

    assert raised is not None
    assert raised.status_code == 400
    assert 'valid web purchase link' in raised.detail


def test_deal_click_redirect_allows_valid_https_feed_url(db_mock):
    import asyncio
    from app.db.models import ArbitrageDeal
    from app.routers.arbitrage import track_deal_click

    deal = _consumer_discount_deal()
    deal.buy_url = 'https://example.com/deal'
    db_mock.first_return_for(ArbitrageDeal, deal)

    resp = asyncio.run(track_deal_click(deal_id=deal.id, db=db_mock, request=None))

    assert resp.status_code == 302
    assert resp.headers['location'].startswith('https://example.com/deal')
