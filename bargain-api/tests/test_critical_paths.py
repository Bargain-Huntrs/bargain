"""Critical-path tests for the BargainHuntrs API.

Covers:
  1. Auth flow (register → login → profile, JWT verification)
  2. Deal scoring (high-score vs low-score deals)
  3. Affiliate tag deduplication
  4. UTM parameter injection (no duplication)
  5. Deal tier classification

Database-dependent operations are mocked via the ``db_mock`` / ``client``
fixtures defined in ``conftest.py``.
"""
import asyncio
import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from decimal import Decimal

from app.routers.auth import create_access_token, create_refresh_token
from app.services.deal_scorer import calculate_deal_score
from app.services.affiliate_service import add_amazon_affiliate
from app.services.utm_service import add_utm_parameters
from app.services.amazon_deals_scraper import _deal_tier_for, AmazonDeal
from app.services.resale_pricing import compute_suggested_price
from app.db.models import ResaleListing, Listing, ArbitrageDeal, PriceSnapshot


# ════════════════════════════════════════════════════════════════════════
# 1. AUTH FLOW
# ════════════════════════════════════════════════════════════════════════
class TestAuthFlow:
    """Register → Login → Get profile, verifying JWT tokens throughout."""

    def test_model_mappers_configure(self):
        from sqlalchemy.orm import configure_mappers

        configure_mappers()

    def test_register_returns_jwt_tokens(self, client, db_mock):
        """Registering a new user returns access + refresh JWT tokens."""
        db_mock.first_return = None  # no existing user

        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "newuser@test.com",
                    "password": "SecretPass123!",
                    "firstName": "Test",
                    "lastName": "User",
                    "phoneNumber": "+15551234567",
                },
            )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "accessToken" in data
        assert "refreshToken" in data
        assert data["expiresIn"] > 0
        assert data["user"]["email"] == "newuser@test.com"
        # JWT tokens have three base64 segments separated by dots
        assert data["accessToken"].count(".") == 2
        assert data["refreshToken"].count(".") == 2

    def test_registration_welcome_email_canonical_copy(self):
        """The registration welcome is the approved team-voice/plain-text copy."""
        from app.services.email_service import send_welcome_email

        with patch("app.services.email_service._send_email", return_value=True) as send:
            assert send_welcome_email("newuser@test.com", None) is True

        assert send.call_count == 1
        _, subject, html, text = send.call_args.args
        assert subject == "Welcome to BargainHuntrs — one question"
        assert text == """Hi there,

Welcome to BargainHuntrs — you now have the deal feed, the arbitrage tools, all of it.

One question from the team: what are you hunting? Flips, retail arbitrage, a
specific category?

We read every reply — and what you're hunting shapes what the feed prioritizes next.

The BargainHuntrs Team"""
        assert "Obdul" not in text
        assert "founder" not in text.lower()
        assert "white-space:pre-wrap" in html
        assert "Start Hunting Deals" not in html
        assert "Upgrade to Hunter" not in html

    def test_registration_welcome_email_uses_first_name_when_present(self):
        from app.services.email_service import send_welcome_email

        with patch("app.services.email_service._send_email", return_value=True) as send:
            assert send_welcome_email("newuser@test.com", "  Ada  ") is True

        assert send.call_args.args[3].startswith("Hi Ada,\n")

    def test_transactional_email_brand_uses_fox_icon(self):
        from app.services.email_service import _branded

        html = _branded(body="<p>brand check</p>")
        assert "https://bargainhuntrs.com/icons/icon-fox-192.png" in html
        assert "logo-light-256.png" not in html

    def test_verification_email_escapes_display_name_html(self):
        from app.services.email_service import send_verification_email

        with patch("app.services.email_service._send_email", return_value=True) as send:
            assert send_verification_email("newuser@test.com", "token", '<img src=x onerror=alert(1)>') is True

        html = send.call_args.args[2]
        assert "&lt;img src=x onerror=alert(1)&gt;" in html
        assert '<img src=x onerror=alert(1)>' not in html

    def test_full_auth_flow(self, client, db_mock):
        """Register, then login, then fetch profile with the JWT token."""
        # ── Step 1: Register ────────────────────────────────────────────
        db_mock.first_return = None  # no existing user

        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "flow@test.com",
                    "password": "SecretPass123!",
                    "firstName": "Flow",
                    "lastName": "Tester",
                    "phoneNumber": "+15552223333",
                },
            )
        assert resp.status_code == 200, resp.text
        register_data = resp.json()
        access_token = register_data["accessToken"]

        # Capture the user object created during registration
        registered_user = db_mock.added[0]

        # ── Step 2: Login ───────────────────────────────────────────────
        db_mock.reset()
        db_mock.first_return = registered_user  # simulate finding the user

        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": "flow@test.com",
                "password": "SecretPass123!",
            },
        )
        assert resp.status_code == 200, resp.text
        login_data = resp.json()
        assert "accessToken" in login_data
        assert "refreshToken" in login_data
        assert login_data["user"]["email"] == "flow@test.com"

        # ── Step 3: Get profile ─────────────────────────────────────────
        db_mock.reset()
        db_mock.first_return = registered_user  # simulate finding the user

        resp = client.get(
            "/api/v1/auth/profile",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert resp.status_code == 200, resp.text
        profile = resp.json()
        assert profile["success"] is True
        assert profile["email"] == "flow@test.com"
        assert profile["firstName"] == "Flow"


    def test_register_ignores_unverified_phone_and_defers_digest(self, client, db_mock):
        """A well-formed but unproven phone number is not stored as account PII,
        and the marketing digest stays pending until email ownership is verified."""
        from app.db.models import NewsletterSubscriber, User

        db_mock.first_return = None  # no existing user
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": "privacy@test.com",
                "password": "SecretPass123!",
                "firstName": "Privacy",
                "lastName": "Tester",
                "phoneNumber": "+15550001111",
            },
        )
        assert resp.status_code == 200, resp.text
        user = next(obj for obj in db_mock.added if isinstance(obj, User))
        assert user.phone_number is None
        assert user.phone_verified is False
        assert resp.json()["user"]["phoneNumber"] is None

        subscriber = next(obj for obj in db_mock.added if isinstance(obj, NewsletterSubscriber))
        assert subscriber.is_active is False
        assert subscriber.source == "account_signup_pending"

    def test_register_stores_only_firebase_verified_phone(self, client, db_mock):
        from app.db.models import User

        db_mock.first_return = None
        with patch("app.routers.auth._verify_firebase_phone_token", return_value="+15550002222"):
            resp = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "verifiedphone@test.com",
                    "password": "SecretPass123!",
                    "firstName": "Verified",
                    "lastName": "Phone",
                    "phoneNumber": "+15550002222",
                    "phoneIdToken": "firebase-token",
                },
            )
        assert resp.status_code == 200, resp.text
        user = next(obj for obj in db_mock.added if isinstance(obj, User))
        assert user.phone_number == "+15550002222"
        assert user.phone_verified is True

    def test_verify_email_activates_pending_account_digest(self, client, db_mock):
        from app.db.models import NewsletterSubscriber, User
        from app.routers.auth import _make_email_verify_token

        user = User(
            email="digest@test.com",
            hashed_password="x",
            first_name="Digest",
            last_name="Tester",
            is_active=True,
        )
        user.id = uuid.uuid4()
        subscriber = NewsletterSubscriber(
            email="digest@test.com",
            source="account_signup_pending",
            is_active=False,
        )
        db_mock.first_return = user
        db_mock.first_return_for(NewsletterSubscriber, subscriber)

        resp = client.post(
            "/api/v1/auth/verify-email",
            json={"token": _make_email_verify_token(user.id)},
        )
        assert resp.status_code == 200, resp.text
        assert user.email_verified is True
        assert subscriber.is_active is True
        assert subscriber.source == "account_signup"

    def test_login_wrong_password(self, client, db_mock):
        """Login with incorrect credentials returns 401."""
        # First register to get a user with a known password hash
        db_mock.first_return = None
        with patch("app.routers.auth.send_welcome_email"):
            client.post(
                "/api/v1/auth/register",
                json={"email": "wrongpw@test.com", "password": "SecretPass123!",
                      "firstName": "Wrong", "lastName": "Pw",
                      "phoneNumber": "+15554445555"},
            )
        registered_user = db_mock.added[0]

        # Attempt login with wrong password
        db_mock.reset()
        db_mock.first_return = registered_user

        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "wrongpw@test.com", "password": "WrongPassword!"},
        )
        assert resp.status_code == 401

    def test_profile_without_token(self, client, db_mock):
        """Fetching profile without a JWT token returns 401."""
        resp = client.get("/api/v1/auth/profile")
        assert resp.status_code == 401

    def test_delete_account_anonymizes_user(self, client, db_mock):
        """DELETE /auth/me tombstones the account: PII scrubbed, sessions dead,
        email freed for re-registration (Apple 5.1.1(v))."""
        db_mock.first_return = None
        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={"email": "gone@test.com", "password": "SecretPass123!",
                      "firstName": "Gone", "lastName": "Soon",
                      "phoneNumber": "+15559998888"},
            )
        assert resp.status_code == 200, resp.text
        access_token = resp.json()["accessToken"]
        user = db_mock.added[0]
        uid = user.id

        db_mock.reset()
        db_mock.first_return = user  # get_current_user looks the user up

        resp = client.delete(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["success"] is True

        # Anonymized in place — row kept for FK integrity, identity gone.
        assert user.email == f"deleted-{uid}@deleted.bargainhuntrs.invalid"
        assert user.email != "gone@test.com"
        assert not user.hashed_password.startswith("$2")  # dead password
        assert user.is_active is False
        assert user.refresh_token is None
        assert user.fcm_token is None
        assert user.phone_number is None
        assert user.nickname == "Deleted user"
        assert user.email_deal_alerts is False
        assert user.weekly_digest is False
        assert user.referral_code is None
        assert user.deleted_at is not None

        # The tombstoned account can no longer authenticate.
        db_mock.reset()
        db_mock.first_return = user
        resp = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert resp.status_code == 401

    def test_delete_account_requires_token(self, client, db_mock):
        """DELETE /auth/me without a JWT returns 401."""
        resp = client.delete("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_jwt_token_is_valid(self, client, db_mock):
        """The JWT token returned by register can be decoded and contains sub."""
        from jose import jwt
        from app.core.config import settings

        db_mock.first_return = None
        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={"email": "jwt@test.com", "password": "SecretPass123!",
                      "firstName": "Jwt", "lastName": "Token",
                      "phoneNumber": "+15556667777"},
            )
        token = resp.json()["accessToken"]

        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert "sub" in payload
        assert "exp" in payload

    def test_refresh_token_flow(self, client, db_mock):
        """A refresh token can be exchanged for a new access token."""
        db_mock.first_return = None
        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={"email": "refresh@test.com", "password": "SecretPass123!",
                      "firstName": "Ref", "lastName": "Resh",
                      "phoneNumber": "+15558889999"},
            )
        data = resp.json()
        refresh_token = data["refreshToken"]
        registered_user = db_mock.added[0]
        registered_user.refresh_token = refresh_token

        db_mock.reset()
        db_mock.first_return = registered_user

        resp = client.post(
            "/api/v1/auth/refresh",
            json={"token": refresh_token},
        )
        assert resp.status_code == 200, resp.text
        assert "accessToken" in resp.json()


# ════════════════════════════════════════════════════════════════════════
# 2. DEAL SCORING
# ════════════════════════════════════════════════════════════════════════
class TestDealScoring:
    """Verify calculate_deal_score produces sensible high/low scores."""

    def test_high_score_deal(self):
        """A deal with high discount, low BSR, Amazon platform scores >= 50."""
        deal = SimpleNamespace(
            sell_price=100.0,
            historical_avg=100.0,
            buy_price=25.0,       # 75% discount → 50 pts (capped)
            bsr=500,              # top 1000 → 30 pts
            deal_tier="glitch",   # 15 pts
            buy_platform="amazon",  # 5 pts
        )
        score = calculate_deal_score(deal)
        # 50 (discount) + 30 (bsr) + 15 (tier) + 5 (price ≤$25) + 5 (amazon) = 105
        assert score >= 50, f"Expected high score, got {score}"

    def test_low_score_deal(self):
        """A deal with no discount, high BSR, weak platform scores < 15."""
        deal = SimpleNamespace(
            sell_price=100.0,
            historical_avg=100.0,
            buy_price=100.0,      # 0% discount → 0 pts
            bsr=200000,           # > 100K → 0 pts
            deal_tier="watch",    # 0 pts
            buy_platform="ebay",  # 1 pt
        )
        score = calculate_deal_score(deal)
        # 0 + 0 + 0 + 2 (price ≤$100) + 1 (ebay) = 3
        assert score < 15, f"Expected low score, got {score}"

    def test_score_is_numeric(self):
        """Score is returned as a numeric type and rounded to 4 decimals."""
        deal = SimpleNamespace(
            sell_price=50.0,
            historical_avg=50.0,
            buy_price=40.0,
            bsr=5000,
            deal_tier="arbitrage",
            buy_platform="walmart",
        )
        score = calculate_deal_score(deal)
        assert isinstance(score, (int, float))
        # Should be rounded to at most 4 decimal places
        assert round(score, 4) == score


# ════════════════════════════════════════════════════════════════════════
# 3. AFFILIATE TAG DEDUPLICATION
# ════════════════════════════════════════════════════════════════════════
class TestAffiliateDedup:
    """Verify affiliate tags are not duplicated on repeated calls."""

    def test_tag_added_once(self):
        """Calling add_amazon_affiliate twice only adds the tag once."""
        url = "https://www.amazon.com/dp/B08N5WRWNW"
        tagged = add_amazon_affiliate(url)
        assert "tag=bargainhuntrs-20" in tagged

        double_tagged = add_amazon_affiliate(tagged)
        assert double_tagged.count("tag=bargainhuntrs-20") == 1
        assert double_tagged == tagged  # idempotent

    def test_tag_not_added_to_already_tagged_url(self):
        """A URL that already has a tag is returned unchanged."""
        url = "https://www.amazon.com/dp/B08N5WRWNW?tag=other-tag-20"
        result = add_amazon_affiliate(url)
        assert result == url  # no double-tagging

    def test_preserves_existing_query_params(self):
        """Existing query parameters are preserved when the tag is added."""
        url = "https://www.amazon.com/dp/B08N5WRWNW?ref=nosim"
        tagged = add_amazon_affiliate(url)
        assert "ref=nosim" in tagged
        assert "tag=bargainhuntrs-20" in tagged
        assert tagged.count("?") == 1  # only one question mark


# ════════════════════════════════════════════════════════════════════════
# 4. UTM PARAMETERS
# ════════════════════════════════════════════════════════════════════════
class TestUtmParameters:
    """Verify UTM parameters are added and not duplicated."""

    def test_utm_params_added(self):
        """Calling add_utm_parameters on a plain URL adds all three params."""
        url = "https://example.com/page"
        result = add_utm_parameters(url, "newsletter", "email", "summer2024")

        assert "utm_source=newsletter" in result
        assert "utm_medium=email" in result
        assert "utm_campaign=summer2024" in result

    def test_utm_params_not_duplicated(self):
        """Calling add_utm_parameters again on the result doesn't duplicate values."""
        url = "https://example.com/page"
        result = add_utm_parameters(url, "newsletter", "email", "summer2024")
        result2 = add_utm_parameters(result, "newsletter", "email", "summer2024")

        assert result2.count("utm_source=newsletter") == 1
        assert result2.count("utm_medium=email") == 1
        assert result2.count("utm_campaign=summer2024") == 1

    def test_utm_campaign_always_overridden(self):
        """utm_campaign is always set to the supplied value (overridden)."""
        url = "https://example.com/page?utm_campaign=old_campaign"
        result = add_utm_parameters(url, "newsletter", "email", "new_campaign")

        assert "utm_campaign=new_campaign" in result
        assert "utm_campaign=old_campaign" not in result

    def test_existing_utm_source_preserved(self):
        """Existing utm_source is not overwritten."""
        url = "https://example.com/page?utm_source=existing_source"
        result = add_utm_parameters(url, "newsletter", "email", "summer2024")

        assert "utm_source=existing_source" in result
        assert "utm_source=newsletter" not in result

    def test_empty_url_returns_empty(self):
        """An empty URL is returned as-is."""
        assert add_utm_parameters("", "src", "med", "camp") == ""


# ════════════════════════════════════════════════════════════════════════
# 5. DEAL TIER CLASSIFICATION
# ════════════════════════════════════════════════════════════════════════
class TestDealTierClassification:
    """Verify _deal_tier_for returns correct tiers for different deal types."""

    def test_lightning_deal_is_glitch(self):
        """Lightning deals are classified as 'glitch'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="lightning")
        assert _deal_tier_for(deal) == "glitch"

    def test_movers_shakers_is_trending(self):
        """Movers & Shakers are classified as 'trending'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="movers_shakers")
        assert _deal_tier_for(deal) == "trending"

    def test_hot_new_release_is_trending(self):
        """Hot New Releases are classified as 'trending'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="hot_new_release")
        assert _deal_tier_for(deal) == "trending"

    def test_regular_deal_is_clearance(self):
        """Regular deals default to 'clearance'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="deal")
        assert _deal_tier_for(deal) == "clearance"

    def test_deal_of_day_is_clearance(self):
        """Deal of the day falls through to 'clearance'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="deal_of_day")
        assert _deal_tier_for(deal) == "clearance"

    def test_coupon_deal_is_clearance(self):
        """Coupon deals fall through to 'clearance'."""
        deal = AmazonDeal(asin="B123", title="Test", deal_price=10, deal_type="coupon")
        assert _deal_tier_for(deal) == "clearance"


# ════════════════════════════════════════════════════════════════════════
# 6. RESALE PRICING ASSISTANT
# ════════════════════════════════════════════════════════════════════════
class TestResalePricingLogic:
    """Verify compute_suggested_price's repricing decisions (pure function)."""

    def test_undercuts_when_market_drops(self):
        price, reason = compute_suggested_price(Decimal("50.00"), Decimal("40.00"), Decimal("20.00"))
        assert price == Decimal("39.99")
        assert "lower" in reason.lower()

    def test_raises_when_market_rises(self):
        price, reason = compute_suggested_price(Decimal("50.00"), Decimal("65.00"), Decimal("20.00"))
        assert price == Decimal("64.99")
        assert "raise" in reason.lower()

    def test_no_change_within_threshold(self):
        price, reason = compute_suggested_price(Decimal("50.00"), Decimal("50.20"), Decimal("20.00"))
        assert price is None
        assert "competitive" in reason.lower()

    def test_never_suggests_below_floor(self):
        price, reason = compute_suggested_price(Decimal("50.00"), Decimal("15.00"), Decimal("20.00"))
        assert price == Decimal("20.00")

    def test_no_data_returns_none(self):
        price, reason = compute_suggested_price(Decimal("50.00"), None, Decimal("20.00"))
        assert price is None
        assert "no competitor" in reason.lower()


class TestResaleListingEndpoints:
    """Create → refresh → update → delete a resale listing through the API."""

    def test_full_resale_flow(self, client, db_mock):
        # Register to get a real user + token via the standard flow.
        db_mock.first_return = None
        with patch("app.routers.auth.send_welcome_email"):
            resp = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "reseller@test.com",
                    "password": "SecretPass123!",
                    "firstName": "Re",
                    "lastName": "Seller",
                    "phoneNumber": "+15550001111",
                },
            )
        assert resp.status_code == 200, resp.text
        access_token = resp.json()["accessToken"]
        user = db_mock.added[0]
        headers = {"Authorization": f"Bearer {access_token}"}

        # Create a resale listing. get_current_user needs the User lookup;
        # the free-tier count check needs ResaleListing.count() -> 0.
        db_mock.reset()
        db_mock.first_return = user
        db_mock.all_return_for(ResaleListing, [])
        resp = client.post(
            "/api/v1/resale",
            json={"title": "Test Flip Item", "our_price": 50.0, "buy_price": 30.0},
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
        listing = db_mock.added[-1]
        assert resp.json()["title"] == "Test Flip Item"

        # Refresh pricing — mock the market price lookup so this doesn't hit the network.
        db_mock.reset()
        db_mock.first_return = user
        db_mock.first_return_for(ResaleListing, listing)
        with patch("app.services.resale_pricing.get_ebay_market_price", return_value=Decimal("40.00")):
            resp = client.post(f"/api/v1/resale/{listing.id}/refresh", headers=headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["competitor_price"] == 40.0
        assert data["suggested_price"] == 39.99

        # Update our price.
        db_mock.reset()
        db_mock.first_return = user
        db_mock.first_return_for(ResaleListing, listing)
        resp = client.patch(f"/api/v1/resale/{listing.id}", json={"our_price": 40.0}, headers=headers)
        assert resp.status_code == 200, resp.text
        assert resp.json()["our_price"] == 40.0

        # Delete it.
        db_mock.reset()
        db_mock.first_return = user
        db_mock.first_return_for(ResaleListing, listing)
        resp = client.delete(f"/api/v1/resale/{listing.id}", headers=headers)
        assert resp.status_code == 204


class TestAffiliateClickTracking:
    """Affiliate click inserts must not violate the arbitrage_deals FK."""

    def test_zero_deal_id_is_dropped_but_click_is_tracked(self, client):
        resp = client.post(
            "/api/v1/affiliate/click/public",
            json={
                "url": "https://example.com/deal",
                "retailer": "example",
                "asin": "x",
                "deal_id": "00000000-0000-0000-0000-000000000000",
            },
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["tracked"] is True

    def test_malformed_deal_id_is_dropped_but_click_is_tracked(self, client):
        resp = client.post(
            "/api/v1/affiliate/click/public",
            json={
                "url": "https://example.com/deal",
                "retailer": "example",
                "deal_id": "not-a-uuid",
            },
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["tracked"] is True


    def test_non_admin_cannot_attribute_click_to_another_user(self, client, db_mock):
        """Click attribution must come from the authenticated session, not a client-supplied user id."""
        from app.db.models import User

        user = User(
            email="clicker@test.com",
            hashed_password="x",
            first_name="Click",
            last_name="User",
            is_active=True,
            role="customer",
        )
        user.id = uuid.uuid4()
        db_mock.first_return = user
        token = create_access_token(str(user.id))

        resp = client.post(
            "/api/v1/affiliate/click",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "url": "https://example.com/deal",
                "retailer": "example",
                "user_id": str(uuid.uuid4()),
            },
        )
        assert resp.status_code == 403, resp.text
        assert "another user" in resp.json()["detail"]

    def test_public_click_tracking_is_rate_limited(self, client):
        from app.core.rate_limit import _RATE_LIMIT_STATE

        _RATE_LIMIT_STATE.clear()
        try:
            payload = {"url": "https://example.com/deal", "retailer": "example"}
            for _ in range(60):
                resp = client.post("/api/v1/affiliate/click/public", json=payload)
                assert resp.status_code == 200, resp.text
            resp = client.post("/api/v1/affiliate/click/public", json=payload)
            assert resp.status_code == 429, resp.text
        finally:
            _RATE_LIMIT_STATE.clear()


class TestListingFreshness:
    """Expired auction rows must not remain visible as biddable inventory."""

    def _session_with_listings(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        engine = create_engine("sqlite:///:memory:")
        Listing.__table__.create(engine)
        return sessionmaker(bind=engine)()

    def _listing(self, source_id, end_date, is_active=True):
        return Listing(
            source="gsa_auctions",
            source_id=source_id,
            category="surplus",
            title=f"Listing {source_id}",
            detail_url="https://www.gsaauctions.gov/auctions/preview/1",
            end_date=end_date,
            is_active=is_active,
        )

    def test_visible_listings_exclude_expired_rows(self):
        from datetime import datetime, timedelta
        from app.routers.listings import _visible_listings_query

        db = self._session_with_listings()
        now = datetime.utcnow()
        db.add_all([
            self._listing("expired", now - timedelta(days=1)),
            self._listing("future", now + timedelta(days=1)),
            self._listing("ongoing", None),
            self._listing("inactive", now + timedelta(days=1), is_active=False),
        ])
        db.commit()

        visible = _visible_listings_query(db).all()
        assert {l.source_id for l in visible} == {"future", "ongoing"}
        db.close()

    def test_aggregator_deactivation_marks_only_expired_gsa_rows(self):
        from datetime import datetime, timedelta
        from app.services.listing_aggregator import deactivate_expired_gsa_listings

        db = self._session_with_listings()
        now = datetime.utcnow()
        expired = self._listing("expired", now - timedelta(minutes=1))
        future = self._listing("future", now + timedelta(days=1))
        ongoing = self._listing("ongoing", None)
        db.add_all([expired, future, ongoing])
        db.commit()

        assert deactivate_expired_gsa_listings(db, now) == 1
        assert expired.is_active is False
        assert future.is_active is True
        assert ongoing.is_active is True
        db.close()


class TestPriceIntegrity:
    """Extreme wrong-item price parses are hidden and not re-ingested."""

    def test_implausible_price_outlier_boundaries(self):
        from app.services.price_integrity import is_implausible_price_outlier

        assert is_implausible_price_outlier(1, 50)
        assert is_implausible_price_outlier(5, 100)
        assert is_implausible_price_outlier(10, 500)
        assert not is_implausible_price_outlier(1.01, 50)
        assert not is_implausible_price_outlier(5.01, 100)
        assert not is_implausible_price_outlier(10.01, 500)
        assert not is_implausible_price_outlier(5, 99.99)
        assert not is_implausible_price_outlier(0, 1000)
        assert not is_implausible_price_outlier(10, None)

    def _session_with_deals(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        engine = create_engine("sqlite:///:memory:")
        ArbitrageDeal.__table__.create(engine)
        PriceSnapshot.__table__.create(engine)
        return sessionmaker(bind=engine)()

    def _deal_row(self, asin, buy_price, reference_price, status="active"):
        return ArbitrageDeal(
            asin=asin,
            title=f"Deal {asin}",
            buy_price=buy_price,
            sell_price=reference_price,
            historical_avg=reference_price,
            is_profitable=True,
            status=status,
        )

    def test_sql_visibility_filter_hides_only_implausible_rows(self):
        from app.routers.arbitrage import _exclude_implausible_price_outliers

        db = self._session_with_deals()
        db.add_all([
            self._deal_row("bad1", 1, 1998),
            self._deal_row("bad2", 2, 770),
            self._deal_row("good1", 5.01, 100),
            self._deal_row("good2", 1499, 1999),
        ])
        db.commit()

        visible = _exclude_implausible_price_outliers(db.query(ArbitrageDeal)).all()
        assert {d.asin for d in visible} == {"good1", "good2"}
        db.close()

    def test_amazon_save_expires_implausible_existing_row(self):
        from app.services.amazon_deals_scraper import save_deals_to_database

        db = self._session_with_deals()
        existing = self._deal_row("bad-asin", 1, 1998)
        db.add(existing)
        db.commit()

        scraped = AmazonDeal(
            asin="bad-asin",
            title="Sony 77 inch OLED",
            deal_price=Decimal("1.00"),
            original_price=Decimal("1998.00"),
            url="https://www.amazon.com/dp/bad-asin",
        )
        assert save_deals_to_database([scraped], db) == 0
        db.refresh(existing)
        assert existing.status == "expired"
        assert db.query(ArbitrageDeal).filter(ArbitrageDeal.status == "active").count() == 0
        db.close()

    def test_amazon_save_accepts_plausible_deep_discount(self):
        from app.services.amazon_deals_scraper import save_deals_to_database

        db = self._session_with_deals()
        scraped = AmazonDeal(
            asin="good-asin",
            title="Plausible deep discount",
            deal_price=Decimal("20.00"),
            original_price=Decimal("100.00"),
            url="https://www.amazon.com/dp/good-asin",
        )
        assert save_deals_to_database([scraped], db) == 1
        row = db.query(ArbitrageDeal).filter(ArbitrageDeal.asin == "good-asin").one()
        assert row.status == "active"
        snapshot = db.query(PriceSnapshot).filter(
            PriceSnapshot.item_id == "good-asin",
            PriceSnapshot.retailer == "amazon",
        ).one()
        assert snapshot.price == Decimal("20.00")
        db.close()


def test_price_snapshots_dedupe_within_six_hours():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.services.price_history import record_price_snapshot

    engine = create_engine("sqlite:///:memory:")
    PriceSnapshot.__table__.create(engine)
    db = sessionmaker(bind=engine)()
    now = datetime.utcnow()

    assert record_price_snapshot(db, "item-1", "Amazon", Decimal("10.00"), now=now)
    assert not record_price_snapshot(db, "item-1", "amazon", Decimal("10.00"), now=now + timedelta(hours=1))
    assert record_price_snapshot(db, "item-1", "amazon", Decimal("9.00"), now=now + timedelta(hours=7))
    assert db.query(PriceSnapshot).count() == 2
    db.close()


class TestAffiliateDealIngestQuality:
    """Merchant-wide promo links must not enter the product deal feed as $0 rows."""

    def _session(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        engine = create_engine("sqlite:///:memory:")
        ArbitrageDeal.__table__.create(engine)
        PriceSnapshot.__table__.create(engine)
        return sessionmaker(bind=engine)()

    def _deal(self, **overrides):
        from decimal import Decimal
        from app.services.affiliate_networks import AffiliateDeal

        values = dict(
            title="Product deal",
            deal_url="https://example.com/click/123",
            original_url="https://example.com/product/123",
            retailer="stylevana",
            network="cj",
            deal_price=Decimal("20.00"),
            original_price=Decimal("40.00"),
            discount_percent=50,
        )
        values.update(overrides)
        return AffiliateDeal(**values)

    def test_valid_priced_affiliate_deal_saves(self):
        from app.services.affiliate_networks import save_affiliate_deals_to_database

        db = self._session()
        assert save_affiliate_deals_to_database([self._deal()], db) == 1
        row = db.query(ArbitrageDeal).one()
        assert row.buy_price == Decimal("20.00")
        assert row.sell_price == Decimal("40.00")
        db.close()

    def test_zero_price_and_no_spread_promos_do_not_save(self):
        from decimal import Decimal
        from app.services.affiliate_networks import save_affiliate_deals_to_database

        db = self._session()
        rows = [
            self._deal(deal_price=None, original_price=None),
            self._deal(deal_price=Decimal("0"), original_price=Decimal("0")),
            self._deal(deal_price=Decimal("40"), original_price=Decimal("40")),
        ]
        assert save_affiliate_deals_to_database(rows, db) == 0
        assert db.query(ArbitrageDeal).count() == 0
        db.close()

    def test_locale_prefixed_promo_does_not_save(self):
        from app.services.affiliate_networks import save_affiliate_deals_to_database
        from app.services.impact_api import _is_non_english_title

        assert _is_non_english_title("(MX) Stylevana - Ofertas K-Beauty Hasta 20% Off")
        db = self._session()
        row = self._deal(title="(MX) Stylevana - Ofertas K-Beauty Hasta 20% Off")
        assert save_affiliate_deals_to_database([row], db) == 0
        assert db.query(ArbitrageDeal).count() == 0
        db.close()


def test_voucher_draws_require_explicit_official_rules_gate(monkeypatch):
    """The cash-prize sweepstakes cannot run by default without published rules."""
    from app.routers.gamification import _voucher_draws_enabled

    monkeypatch.delenv("VOUCHER_DRAWS_ENABLED", raising=False)
    assert _voucher_draws_enabled() is False
    monkeypatch.setenv("VOUCHER_DRAWS_ENABLED", "false")
    assert _voucher_draws_enabled() is False
    monkeypatch.setenv("VOUCHER_DRAWS_ENABLED", "true")
    assert _voucher_draws_enabled() is True


class TestDealResponseProfitSemantics:
    """Retail discounts are savings; only comp-backed eBay rows expose resale math."""

    def _deal(self, **overrides):
        from decimal import Decimal
        import uuid

        values = dict(
            id=uuid.uuid4(),
            asin="TEST123",
            title="Deal",
            image_url=None,
            buy_url="https://example.com/item",
            buy_price=Decimal("20"),
            sell_price=Decimal("40"),
            sell_platform=None,
            historical_avg=Decimal("40"),
            discrepancy=Decimal("0.50"),
            deal_tier="clearance",
            retailer="amazon",
            buy_platform="amazon",
            deal_source="online",
            net_profit=Decimal("20"),
            roi=Decimal("1.0"),
            total_costs=None,
            platform_fee=None,
            bsr=None,
            category=None,
            niche=None,
            is_profitable=True,
            status="active",
            detected_at=None,
        )
        values.update(overrides)
        return ArbitrageDeal(**values)

    def test_retail_discount_spread_is_not_exposed_as_profit(self):
        from app.routers.arbitrage import _deal_to_response

        response = _deal_to_response(self._deal())
        assert response.sell_price == 40
        assert response.net_profit is None
        assert response.roi is None

    def test_comp_backed_ebay_row_exposes_resale_math(self):
        from decimal import Decimal
        from app.routers.arbitrage import _deal_to_response

        response = _deal_to_response(self._deal(
            sell_platform="ebay",
            platform_fee=Decimal("5"),
            total_costs=Decimal("25"),
            net_profit=Decimal("15"),
            roi=Decimal("0.60"),
        ))
        assert response.net_profit == 15
        assert response.roi == 0.60


class TestSellerPortalWorkflow:
    """Seller access is a real moderation flow, not an instant self-serve toggle."""

    def _user(self, verified=False):
        return SimpleNamespace(
            id=uuid.uuid4(),
            email="seller@test.com",
            is_verified_seller=verified,
            seller_store_name=None,
            seller_website=None,
        )

    def test_apply_creates_pending_crm_application(self, db_mock):
        from app.routers.seller import apply_as_seller, ApplySellerRequest

        user = self._user()
        result = asyncio.run(apply_as_seller(
            ApplySellerRequest(store_name="Test Store", website="https://store.example"),
            current_user=user,
            db=db_mock,
        ))

        assert result["status"] == "pending"
        assert result["profile"]["application_status"] == "pending"
        application = db_mock.added[-1]
        assert application.submission_type == "seller_application"
        assert application.status == "pending"
        assert user.is_verified_seller is False

    def test_duplicate_pending_application_does_not_create_second_row(self, db_mock):
        from app.routers.seller import apply_as_seller, ApplySellerRequest
        from app.db.models import SellerSubmission

        user = self._user()
        existing = SimpleNamespace(status="pending")
        db_mock.first_return_for(SellerSubmission, existing)
        result = asyncio.run(apply_as_seller(
            ApplySellerRequest(store_name="Test Store", website="https://store.example"),
            current_user=user,
            db=db_mock,
        ))

        assert result["status"] == "pending"
        assert db_mock.added == []

    def test_crm_approving_application_enables_seller_access(self, db_mock):
        from app.routers.crm import review_lead, SubmissionReview
        from app.db.models import SellerSubmission

        seller = self._user()
        application = SimpleNamespace(
            id=uuid.uuid4(),
            seller_id=seller.id,
            submission_type="seller_application",
            status="pending",
            title="Test Store",
            url="https://store.example",
        )
        admin = SimpleNamespace(id=uuid.uuid4())
        db_mock.first_return_for(SellerSubmission, application)
        db_mock.first_return = seller

        result = review_lead(
            "seller",
            application.id,
            SubmissionReview(action="approve"),
            db=db_mock,
            admin=admin,
        )

        assert result["status"] == "approved"
        assert application.status == "approved"
        assert seller.is_verified_seller is True
        assert seller.seller_store_name == "Test Store"

    def test_seller_coupon_is_not_market_verified_without_validation(self, db_mock):
        from app.routers.seller import submit_coupon, SubmitCouponRequest
        from app.db.models import CouponCode

        user = self._user(verified=True)
        asyncio.run(submit_coupon(
            SubmitCouponRequest(
                title="20% off",
                url="https://store.example/product",
                retailer="example",
                coupon_code="SAVE20",
                discount_type="percentage",
                discount_value=20,
            ),
            current_user=user,
            db=db_mock,
        ))

        coupon = next(obj for obj in db_mock.added if isinstance(obj, CouponCode))
        assert coupon.verified is False
        assert coupon.verified_at is None

    def test_seller_price_drop_sets_public_feed_reference_price(self, db_mock):
        from app.routers.seller import submit_price_drop, SubmitPriceDropRequest

        user = self._user(verified=True)
        asyncio.run(submit_price_drop(
            SubmitPriceDropRequest(
                title="Vacuum deal",
                url="https://store.example/vacuum",
                retailer="example",
                original_price=100,
                sale_price=70,
            ),
            current_user=user,
            db=db_mock,
        ))

        deal = next(obj for obj in db_mock.added if isinstance(obj, ArbitrageDeal))
        assert deal.historical_avg == Decimal("100")
        assert deal.sell_price == Decimal("100")
        assert deal.buy_price == Decimal("70")

    def test_seller_price_drop_below_feed_threshold_is_rejected(self, db_mock):
        from fastapi import HTTPException
        from app.routers.seller import submit_price_drop, SubmitPriceDropRequest

        user = self._user(verified=True)
        with pytest.raises(HTTPException) as exc:
            asyncio.run(submit_price_drop(
                SubmitPriceDropRequest(
                    title="Small markdown",
                    url="https://store.example/item",
                    retailer="example",
                    original_price=100,
                    sale_price=90,
                ),
                current_user=user,
                db=db_mock,
            ))
        assert exc.value.status_code == 400


class TestCouponVerificationSemantics:
    """Coupon verified badges require repeated crowd evidence, not one vote."""

    def _coupon(self, success_count=0, fail_count=0):
        return SimpleNamespace(
            id=uuid.uuid4(),
            success_count=success_count,
            fail_count=fail_count,
            verified=False,
            verified_at=None,
            status="active",
            code="SAVE20",
            retailer="example",
            title="20% off",
            description=None,
            discount_type="percentage",
            discount_value=Decimal("20"),
            min_purchase=None,
            max_discount=None,
            category=None,
            product_url=None,
            source="user",
            source_url=None,
            expires_at=None,
            times_used=0,
            scraped_at=None,
            submitted_by=None,
            submitted_at=None,
        )

    def _request(self):
        return SimpleNamespace(headers={}, client=SimpleNamespace(host="coupon-test"))

    def test_single_positive_report_does_not_verify_coupon(self, db_mock):
        from app.routers.coupons import coupon_feedback
        from app.db.models import CouponCode

        coupon = self._coupon()
        db_mock.first_return_for(CouponCode, coupon)
        asyncio.run(coupon_feedback(coupon.id, {"worked": True}, self._request(), db_mock))

        assert coupon.success_count == 1
        assert coupon.verified is False

    def test_repeated_positive_reports_verify_coupon(self, db_mock):
        from app.routers.coupons import coupon_feedback
        from app.db.models import CouponCode

        coupon = self._coupon(success_count=2)
        db_mock.first_return_for(CouponCode, coupon)
        asyncio.run(coupon_feedback(coupon.id, {"worked": True}, self._request(), db_mock))

        assert coupon.success_count == 3
        assert coupon.verified is True
        assert coupon.verified_at is not None

    def test_negative_consensus_removes_verified_badge(self, db_mock):
        from app.routers.coupons import coupon_feedback
        from app.db.models import CouponCode

        coupon = self._coupon(success_count=2, fail_count=3)
        coupon.verified = True
        db_mock.first_return_for(CouponCode, coupon)
        asyncio.run(coupon_feedback(coupon.id, {"worked": False}, self._request(), db_mock))

        assert coupon.verified is False
        assert coupon.verified_at is None

    def test_admin_approval_moderates_without_verifying(self, db_mock):
        from app.routers.coupons import approve_coupon
        from app.db.models import CouponCode

        coupon = self._coupon()
        coupon.status = "pending"
        db_mock.first_return_for(CouponCode, coupon)
        from app.db.models import User
        admin = User(role="admin")
        asyncio.run(approve_coupon(coupon.id, current_user=admin, db=db_mock))

        assert coupon.status == "active"
        assert coupon.verified is False
        assert coupon.verified_at is None
