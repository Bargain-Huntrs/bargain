"""AI endpoint cost-amplification rate limiting."""
import uuid
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest

from app.core.rate_limit import _RATE_LIMITS, _RATE_LIMIT_STATE
from app.db.models import ArbitrageDeal, PriceSnapshot, User
from app.routers.auth import create_access_token


@pytest.fixture(autouse=True)
def clear_ai_rate_limit_state():
    _RATE_LIMIT_STATE.clear()
    yield
    _RATE_LIMIT_STATE.clear()


def _user():
    return User(
        id=uuid.uuid4(),
        email="ai@test.com",
        first_name="AI",
        last_name="Tester",
        is_active=True,
        email_verified=True,
    )


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


def test_ai_cost_endpoints_have_user_rate_limit_buckets():
    assert "ai-copilot" in _RATE_LIMITS
    assert "ai-deal-verdict" in _RATE_LIMITS
    assert "ai-arbitrage-advice" in _RATE_LIMITS
    assert "ai-describe" in _RATE_LIMITS


def test_copilot_rate_limits_after_normal_use_headroom(client, db_mock):
    user = _user()
    db_mock.first_return = user
    db_mock.all_return_for(ArbitrageDeal, [])
    max_hits, _window = _RATE_LIMITS["ai-copilot"]

    with patch("app.routers.ai.llm_client.is_configured", return_value=True), patch(
        "app.routers.ai.llm_client.chat_json",
        new=AsyncMock(return_value={"answer": "No matching live deals.", "deal_ids": []}),
    ):
        for _ in range(max_hits):
            resp = client.post(
                "/api/v1/ai/copilot",
                headers=_auth(user),
                json={"message": "find me a deal", "history": []},
            )
            assert resp.status_code == 200, resp.text

        resp = client.post(
            "/api/v1/ai/copilot",
            headers=_auth(user),
            json={"message": "find me a deal", "history": []},
        )

    assert resp.status_code == 429
    assert "Too many requests" in resp.json()["detail"]


def test_cached_deal_verdict_does_not_consume_llm_or_extra_rate_quota(client, db_mock):
    user = _user()
    deal = ArbitrageDeal(
        id=uuid.uuid4(),
        asin="B0TESTDEAL",
        title="Cached verdict test product",
        retailer="amazon",
        buy_platform="amazon",
        buy_price=Decimal("20.00"),
        sell_platform="ebay",
        sell_price=Decimal("35.00"),
        historical_avg=Decimal("30.00"),
        status="active",
        dead_report_count=0,
        detected_at=datetime.utcnow(),
    )
    db_mock.first_return = user
    db_mock.first_return_for(ArbitrageDeal, deal)
    db_mock.all_return_for(PriceSnapshot, [])

    llm = AsyncMock(return_value={
        "verdict": "monitor",
        "confidence": 55,
        "summary": "Watch the price before buying.",
        "fair_price": "Near the tracked reference range.",
        "resale_margin": "No guaranteed resale margin.",
        "risks": ["Limited price history"],
    })

    with patch("app.routers.ai.llm_client.is_configured", return_value=True), patch(
        "app.routers.ai.llm_client.chat_json", new=llm
    ), patch("app.routers.ai.calculate_deal_score", return_value=50), patch(
        "app.routers.ai._verdict_cache", {}
    ):
        first = client.get(f"/api/v1/ai/deal-verdict/{deal.id}", headers=_auth(user))
        second = client.get(f"/api/v1/ai/deal-verdict/{deal.id}", headers=_auth(user))

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json() == second.json()
    assert llm.call_count == 1
