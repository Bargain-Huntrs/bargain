"""Reseller extension (Lens) backend tests — pairing auth, scoped tokens,
cache-first comp lookups, quota enforcement, honest confidence/scoring."""
import hashlib
import secrets
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.db.models import (
    AuthSession,
    CompSnapshot,
    ExtensionAnalysis,
    ExtensionPairingToken,
    ExtensionUsageCounter,
    User,
)
from app.routers.auth import create_access_token, _hash_refresh_token
from app.services.comp_service import (
    build_comp_query,
    compute_stats,
    confidence_adjusted,
    deal_score,
    filter_comp_items,
    normalize_condition,
    normalize_title,
    select_condition_items,
)


def _mk_user(**kw):
    import uuid as _uuid
    u = User(
        email=kw.get("email", "lens@example.com"),
        hashed_password="x",
        first_name="Lens",
        last_name="Tester",
        is_active=True,
    )
    u.id = _uuid.uuid4()
    u.subscription_tier = kw.get("tier", "free")
    return u


def _ext_token(user):
    from app.routers.extension import _create_extension_access_token
    return _create_extension_access_token(str(user.id))


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


PRODUCT = {
    "retailer": "walmart",
    "canonicalUrl": "https://www.walmart.com/ip/123456",
    "retailerItemId": "123456",
    "upc": "050446964590",
    "brand": "KitchenAid",
    "mpn": "KSM150PSER",
    "title": "KitchenAid Artisan Series 5 Quart Tilt-Head Stand Mixer, Empire Red",
    "price": 279.0,
    "currency": "USD",
    "categoryHints": ["kitchen"],
    "extractionConfidence": 0.9,
    "extractorVersion": "0.1.0",
}


def _compsapi_payload(n=10):
    items = []
    for i in range(n):
        items.append({
            "item_id": f"11111111{i:02d}",
            "title": "KitchenAid KSM150PSER Artisan Stand Mixer 5-Qt Empire Red",
            "last_sold": datetime.utcnow().isoformat() + "Z",
            "price": 300.0 + i,
            "format": "FIXED_PRICE",
            "url": f"https://www.ebay.com/itm/11111111{i:02d}",
        })
    return {"ok": True, "items": items, "count": n}


# ─── unit: query building / stats / scoring ─────────────────────────────────

def test_normalize_title_strips_noise():
    t = normalize_title("KitchenAid Mixer KSM150 - Walmart.com Free Shipping!")
    assert "walmart" not in t
    assert "ksm150" in t


def test_query_prefers_mpn_over_upc():
    # validated live: eBay sellers don't put barcodes in titles, so UPC-first
    # queries come back empty — brand+mpn is the productive exact query
    q, method, conf = build_comp_query({"upc": "050446964590", "mpn": "KSM150", "brand": "KitchenAid", "title": "x"})
    assert method == "mpn_exact" and q == "KitchenAid KSM150"
    # upc still wins when no mpn/model/brand identity exists
    q2, method2, conf2 = build_comp_query({"upc": "050446964590", "title": "x y z"})
    assert method2 == "upc_exact" and conf2 >= 0.9 and "050446964590" in q2


def test_fallback_queries_chain():
    from app.services.comp_service import fallback_queries
    f = fallback_queries({"upc": "050446964590", "mpn": "KSM150", "brand": "KitchenAid", "title": "KitchenAid Artisan mixer"}, "KitchenAid KSM150")
    assert f[0] == "050446964590"  # upc cross-fallback first
    assert "KitchenAid KSM150" not in f  # primary never repeated


def test_query_mpn_then_title():
    q, method, conf = build_comp_query({"mpn": "KSM150PSER", "brand": "KitchenAid", "title": "KitchenAid Artisan mixer"})
    assert method == "mpn_exact" and q == "KitchenAid KSM150PSER"
    q2, method2, conf2 = build_comp_query({"title": "Empire Red Stand Mixer 5 quart"})
    assert method2 == "title_fuzzy" and conf2 < 0.55


def test_junk_filter_drops_accessories():
    items = [
        {"title": "Beater for KitchenAid KSM150 mixer", "price": 9.99},
        {"title": "KitchenAid KSM150PSER Stand Mixer", "price": 299.0},
        {"title": "empty box only KitchenAid", "price": 15.0},
    ]
    kept = filter_comp_items(items)
    assert len(kept) == 1 and kept[0]["price"] == 299.0


def test_stats_compute_median_velocity():
    now = datetime.utcnow()
    items = [
        {"price": p, "last_sold": now.isoformat() + "Z", "title": "x", "item_id": str(i)}
        for i, p in enumerate([100, 110, 120, 130, 140])
    ]
    out = compute_stats(items)
    s = out["stats"]
    assert s["median"] == 120
    assert s["sold_count"] == 5
    assert s["sold_count_30d"] == 5
    assert s["sales_per_day_30d"] > 0
    assert s["sell_through_estimate"] is None  # never fabricated


def test_deal_score_caps():
    stats = {"sold_count": 10, "median": 100, "sales_per_day_30d": 0.5, "price_cv": 0.1}
    profit = {"roi": 0.6, "net_profit": 30}
    hi = deal_score(profit, stats, 0.9)
    assert hi["score"] and hi["score"] > 70
    low = deal_score(profit, stats, 0.4)
    assert low["score"] <= 49 and low["cap_reason"] == "low_match_confidence"
    none = deal_score(profit, {"sold_count": 0, "median": None}, 0.9)
    assert none["score"] is None and none["cap_reason"] == "insufficient_data"
    few = deal_score(profit, {"sold_count": 2, "median": 100, "sales_per_day_30d": 0.5, "price_cv": 0.1}, 0.9)
    assert few["score"] <= 59


def test_confidence_adjustment():
    assert confidence_adjusted(0.9, 1, None) <= 0.4
    assert confidence_adjusted(0.9, 10, 0.2) == 0.9
    assert confidence_adjusted(0.9, 10, 0.7) < 0.9


# ─── unit: condition-aware comp matching ────────────────────────────────────

def test_condition_normalization():
    assert normalize_condition("Geek Squad Certified Refurbished") == "refurbished"
    assert normalize_condition("Open Box") == "open_box"
    assert normalize_condition("pre-owned") == "used"
    assert normalize_condition("Brand New") == "new"
    assert normalize_condition(None) == "unknown"


def test_condition_filtering_prefers_matching_rows():
    rows = [
        {"title": "Apple AirPods Pro Refurbished", "price": 90.0, "condition": "Seller refurbished"},
        {"title": "Apple AirPods Pro Refurbished", "price": 95.0, "condition": "Seller refurbished"},
        {"title": "Apple AirPods Pro Refurbished", "price": 99.0, "condition": "Certified refurbished"},
        {"title": "Apple AirPods Pro New Sealed", "price": 180.0, "condition": "New"},
        {"title": "Apple AirPods Pro New Sealed", "price": 185.0, "condition": "New"},
    ]
    selected, meta = select_condition_items(rows, "refurbished")
    assert len(selected) == 3
    assert all((r.get("condition_bucket") == "refurbished") for r in selected)
    assert meta["comp_condition_state"] == "matched"
    assert meta["condition_match_count"] == 3

    unknown_selected, unknown_meta = select_condition_items(rows, None)
    assert len(unknown_selected) == len(rows)
    assert unknown_meta["comp_condition_state"] == "mixed"
    assert "mixed-condition" in unknown_meta["comp_condition_label"]


def test_new_condition_drops_explicit_secondary_market_rows():
    rows = [
        {"title": "Sony WH1000XM4 headphones", "price": 150.0},
        {"title": "Sony WH1000XM4 headphones", "price": 155.0},
        {"title": "Sony WH1000XM4 headphones", "price": 160.0},
        {"title": "Sony WH1000XM4 headphones Pre Owned", "price": 80.0},
        {"title": "Sony WH1000XM4 headphones Refurbished", "price": 85.0},
    ]
    selected, meta = select_condition_items(rows, "new")
    assert len(selected) == 3
    assert min(r["price"] for r in selected) == 150.0
    assert meta["comp_condition_state"] == "matched"


def test_condition_grade_titles_are_secondary_market_evidence():
    rows = [
        {"title": "Apple AirPods Pro 2nd Gen - A Grade - OEM Authentic", "price": 64.0},
        {"title": "Apple AirPods Pro 2nd Gen - Excellent condition", "price": 70.0},
        {"title": "Apple AirPods Pro 2nd Gen - Very good condition", "price": 72.0},
    ]
    selected, meta = select_condition_items(rows, "refurbished")
    assert len(selected) == 3
    assert meta["comp_condition_state"] == "sparse"
    assert meta["comp_condition_label"] == "refurbished/secondary-market comps"


def test_analyze_refurb_condition_filters_comps_and_labels(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    product = dict(PRODUCT)
    product.update({
        "retailer": "best_buy",
        "canonicalUrl": "https://www.bestbuy.com/product/apple-airpods-pro/ABCD123",
        "retailerItemId": "ABCD123",
        "brand": "Apple",
        "mpn": "MWP22AM/A",
        "upc": None,
        "title": "Geek Squad Certified Refurbished Apple AirPods Pro",
        "price": 119.0,
        "condition": "refurbished",
    })
    items = []
    for i, price in enumerate([90, 95, 99]):
        items.append({"item_id": f"r{i}", "title": "Apple AirPods Pro Refurbished", "price": price, "condition": "Seller refurbished", "last_sold": datetime.utcnow().isoformat() + "Z", "url": f"https://www.ebay.com/itm/r{i}"})
    for i, price in enumerate([180, 185, 190]):
        items.append({"item_id": f"n{i}", "title": "Apple AirPods Pro New Sealed", "price": price, "condition": "New", "last_sold": datetime.utcnow().isoformat() + "Z", "url": f"https://www.ebay.com/itm/n{i}"})
    mock = AsyncMock(return_value={"ok": True, "items": items, "count": len(items)})
    with patch("app.routers.extension.fetch_compsapi", new=mock):
        resp = client.post("/api/v1/extension/analyze", json={"product": product}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "refurbished" not in data["match"]["query_used"].lower()  # recall-safe: condition is structured, not an over-constraining keyword
    assert data["comps"]["product_condition"] == "refurbished"
    assert data["comps"]["comp_condition_state"] == "matched"
    assert data["comps"]["comp_condition_label"] == "Refurbished comps"
    assert data["comps"]["median"] == 95.0  # not contaminated by the $180+ new rows
    assert all("Refurbished" in s["title"] for s in data["comps"]["samples"])
    # upstream recall query is not over-constrained by condition wording
    upstream_q = mock.await_args.args[0]
    assert "refurbished" not in upstream_q.lower()


# ─── pairing flow ───────────────────────────────────────────────────────────

def test_pair_requires_full_token(client, db_mock):
    user = _mk_user()
    user.id = user.id or None
    db_mock.first_return = user
    pt = secrets.token_urlsafe(32)
    # extension-scoped token must be rejected from /pair
    resp = client.post(
        "/api/v1/auth/extension/pair",
        json={"pairing_token": pt, "device_label": "Chrome on Mac"},
        headers=_auth(_ext_token(user)),
    )
    assert resp.status_code == 403


def test_pair_and_claim_roundtrip(client, db_mock):
    user = _mk_user()
    db_mock.first_return = user
    pt = secrets.token_urlsafe(32)
    web_token = create_access_token(str(user.id))
    resp = client.post(
        "/api/v1/auth/extension/pair",
        json={"pairing_token": pt, "device_label": "Chrome on Mac"},
        headers=_auth(web_token),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["expires_in"] == 300

    # claim: pair row lookup + user lookup — configure per-model returns
    pair_row = ExtensionPairingToken(
        user_id=user.id,
        token_hash=hashlib.sha256(pt.encode()).hexdigest(),
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    )
    db_mock.first_return_for(ExtensionPairingToken, pair_row)
    resp = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": pt})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["scope"] == "extension"
    assert data["accessToken"] and data["refreshToken"]
    # session row persisted with extension metadata
    sessions = [o for o in db_mock.added if isinstance(o, AuthSession)]
    assert sessions and sessions[0].client_type == "extension"


def test_claim_unknown_and_consumed(client, db_mock):
    db_mock.first_return_for(ExtensionPairingToken, None)
    resp = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": secrets.token_urlsafe(32)})
    assert resp.status_code == 404

    consumed = ExtensionPairingToken(
        user_id=None,
        token_hash="x",
        expires_at=datetime.utcnow() + timedelta(minutes=5),
        claimed_at=datetime.utcnow(),
    )
    db_mock.first_return_for(ExtensionPairingToken, consumed)
    resp = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": secrets.token_urlsafe(32)})
    assert resp.status_code in (410, 404)


# ─── pair-claim rate limiting (per-token primary, per-IP brute-force only) ──

def _clear_rate_limits():
    from app.core.rate_limit import _RATE_LIMIT_STATE
    _RATE_LIMIT_STATE.clear()


def test_claim_polling_expired_token_never_429s_per_ip(client, db_mock):
    """Regression: the extension polls claim status during pairing. Legit
    polling of a REAL token (even an expired one, which 410s) must never
    consume the per-IP budget — otherwise one pairing session burns the
    shared hourly budget and 429s every other user behind the tunnel."""
    _clear_rate_limits()
    pt = secrets.token_urlsafe(32)
    expired = ExtensionPairingToken(
        user_id=None,
        token_hash=hashlib.sha256(pt.encode()).hexdigest(),
        expires_at=datetime.utcnow() - timedelta(minutes=1),
    )
    db_mock.first_return_for(ExtensionPairingToken, expired)
    # 40 polls — well past the 30/hr per-IP budget that used to 429 this
    for _ in range(40):
        resp = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": pt})
        assert resp.status_code == 410, resp.text
    _clear_rate_limits()


def test_claim_unknown_token_bruteforce_still_capped(client, db_mock):
    """Brute-force guard: guesses at tokens that never existed consume the
    per-IP budget and 429 after the limit — token brute force stays dead."""
    _clear_rate_limits()
    db_mock.first_return_for(ExtensionPairingToken, None)
    codes = set()
    for _ in range(35):
        resp = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": secrets.token_urlsafe(32)})
        codes.add(resp.status_code)
    assert 404 in codes
    assert 429 in codes  # per-IP brute-force budget eventually trips
    _clear_rate_limits()


def test_claim_per_token_limit_is_primary(client, db_mock):
    """Per-token ceiling: hammering ONE token past its generous budget 429s
    regardless of validity — self-DoS only, never affecting other tokens."""
    _clear_rate_limits()
    pt = secrets.token_urlsafe(32)
    expired = ExtensionPairingToken(
        user_id=None,
        token_hash=hashlib.sha256(pt.encode()).hexdigest(),
        expires_at=datetime.utcnow() - timedelta(minutes=1),
    )
    db_mock.first_return_for(ExtensionPairingToken, expired)
    last = None
    for _ in range(95):
        last = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": pt})
    assert last.status_code == 429
    # a DIFFERENT token is unaffected — keys are independent
    other = client.post("/api/v1/auth/extension/pair/claim", json={"pairing_token": secrets.token_urlsafe(32)})
    assert other.status_code in (404, 410), other.text
    _clear_rate_limits()


def test_full_token_rejected_on_extension_endpoints(client, db_mock):
    user = _mk_user()
    db_mock.first_return = user
    web_token = create_access_token(str(user.id))
    resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(web_token))
    assert resp.status_code == 401


# ─── analyze flow ───────────────────────────────────────────────────────────

def _prime_user(db_mock, tier="free"):
    user = _mk_user(tier=tier)
    db_mock.first_return = user
    return user


def test_analyze_cache_miss_consumes_quota(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    payload = _compsapi_payload(12)
    with patch("app.routers.extension.fetch_compsapi", new=AsyncMock(return_value=payload)):
        resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "ready"
    assert data["cache"]["state"] == "miss"
    assert data["comps"]["median"] and data["comps"]["sold_count"] >= 10
    assert data["profit"]["net_profit"] is not None
    assert data["deal_score"]["factors"]
    assert data["quota"]["used"] == 1
    # analysis row persisted
    analyses = [o for o in db_mock.added if isinstance(o, ExtensionAnalysis)]
    assert analyses


def test_analyze_cache_hit_no_quota(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    # pre-existing fresh snapshot for the upc query
    from app.services.comp_service import query_hash
    q = "050446964590 KSM150PSER"
    snap = CompSnapshot(
        query_hash=query_hash(q),
        query_text=q,
        source="compsapi",
        stats={"sold_count": 20, "median": 300.0, "p25": 280, "p75": 320, "sales_per_day_30d": 0.3, "latest_sold_at": None, "sold_count_30d": 9, "price_cv": 0.1},
        sample_comps=[],
        negative=False,
        fetched_at=datetime.utcnow(),
        expires_at=datetime.utcnow() + timedelta(hours=12),
    )
    db_mock.first_return_for(CompSnapshot, snap)
    resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["cache"]["state"] == "hit"
    assert data["quota"]["used"] == 0  # cache hits are free


def test_quota_exhausted_blocks_fresh(client, db_mock):
    user = _prime_user(db_mock, tier="free")
    token = _ext_token(user)
    usage = ExtensionUsageCounter(user_id=user.id, period_start=datetime(datetime.utcnow().year, datetime.utcnow().month, 1), fresh_lookups=25)
    db_mock.first_return_for(ExtensionUsageCounter, usage)
    db_mock.first_return_for(CompSnapshot, None)
    resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 429
    detail = resp.json()["detail"]
    assert detail["error"] == "quota_exhausted"
    assert detail["quota"]["limit"] == 25


def test_provider_outage_no_quota_consumed(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    from app.services.comp_service import CompProviderError
    with patch("app.routers.extension.fetch_compsapi", new=AsyncMock(side_effect=CompProviderError("down"))):
        resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 502
    assert resp.json()["detail"]["error"] == "provider_outage"


def test_missing_comps_honest_no_score(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    with patch("app.routers.extension.fetch_compsapi", new=AsyncMock(return_value={"ok": True, "items": [], "count": 0})):
        resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["comps"]["sold_count"] == 0
    assert data["deal_score"]["score"] is None
    assert data["deal_score"]["cap_reason"] == "insufficient_data"
    assert data["match"]["confidence"] <= 0.3


def test_extension_token_blocked_from_account_delete(client, db_mock):
    user = _mk_user()
    db_mock.first_return = user
    resp = client.delete("/api/v1/auth/me", headers=_auth(_ext_token(user)))
    assert resp.status_code == 403


def test_web_token_can_still_delete_account_shape(client, db_mock):
    """Guard must not break the normal path — non-extension tokens pass the guard."""
    user = _mk_user()
    db_mock.first_return = user
    db_mock.all_return = []
    resp = client.delete("/api/v1/auth/me", headers=_auth(create_access_token(str(user.id))))
    # not 403 — actual deletion behavior depends on related-table lookups in the mock
    assert resp.status_code != 403


# ─── refresh rotation ───────────────────────────────────────────────────────

def test_extension_refresh_rotates(client, db_mock):
    from app.routers.extension import _create_extension_refresh_token
    user = _mk_user()
    db_mock.first_return = user
    old_refresh = _create_extension_refresh_token(str(user.id), generation=1)
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=_hash_refresh_token(old_refresh),
        expires_at=datetime.utcnow() + timedelta(days=14),
        client_type="extension",
        generation=1,
    )
    db_mock.first_return_for(AuthSession, session)
    resp = client.post("/api/v1/auth/extension/refresh", json={"token": old_refresh})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["refreshToken"] != old_refresh  # rotated
    assert session.generation == 2


def test_rotated_token_reuse_revokes(client, db_mock):
    from app.routers.extension import _create_extension_refresh_token
    user = _mk_user()
    db_mock.first_return = user
    old_refresh = _create_extension_refresh_token(str(user.id), generation=1)
    # session lookup misses — token was rotated away
    db_mock.first_return_for(AuthSession, None)
    resp = client.post("/api/v1/auth/extension/refresh", json={"token": old_refresh})
    assert resp.status_code == 401
    assert "reconnect" in resp.json()["detail"].lower()


def test_web_refresh_token_rejected_by_extension_refresh(client, db_mock):
    from app.routers.auth import create_refresh_token
    user = _mk_user()
    db_mock.first_return = user
    web_refresh = create_refresh_token(str(user.id))
    resp = client.post("/api/v1/auth/extension/refresh", json={"token": web_refresh})
    assert resp.status_code == 401


def _fresh_snapshot(db_mock, fetched_at=None):
    """Install a pre-existing fresh snapshot for the PRODUCT's primary query."""
    from app.services.comp_service import query_hash
    q = "050446964590 KSM150PSER"
    snap = CompSnapshot(
        query_hash=query_hash(q),
        query_text=q,
        source="compsapi",
        stats={"sold_count": 20, "median": 300.0, "p25": 280, "p75": 320, "sales_per_day_30d": 0.3, "latest_sold_at": None, "sold_count_30d": 9, "price_cv": 0.1},
        sample_comps=[],
        negative=False,
        fetched_at=fetched_at or datetime.utcnow(),
        expires_at=datetime.utcnow() + timedelta(hours=12),
    )
    db_mock.first_return_for(CompSnapshot, snap)
    return snap


def test_force_refresh_within_cooldown_serves_snapshot_free(client, db_mock):
    """Force-refresh inside the 15-min minimum interval must NOT hit upstream
    or consume quota — the existing snapshot is the fresh data, served labeled."""
    user = _prime_user(db_mock)
    token = _ext_token(user)
    _fresh_snapshot(db_mock, fetched_at=datetime.utcnow() - timedelta(minutes=4))
    mock_fetch = AsyncMock(return_value=_compsapi_payload(12))
    with patch("app.routers.extension.fetch_compsapi", new=mock_fetch):
        resp = client.post(
            "/api/v1/extension/analyze",
            json={"product": PRODUCT, "preferences": {"force_refresh": True}},
            headers=_auth(token),
        )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert mock_fetch.await_count == 0  # no upstream call
    assert data["quota"]["used"] == 0   # no fresh-lookup credit consumed
    assert data["cache"]["force_refresh_cooled_down"] is True
    assert data["cache"]["retry_after_seconds"] > 0
    assert data["cache"]["state"] == "hit"


def test_force_refresh_after_cooldown_refetches(client, db_mock):
    """Force-refresh on a snapshot older than the minimum interval is a real
    re-fetch: upstream call happens and one fresh-lookup credit is consumed."""
    user = _prime_user(db_mock)
    token = _ext_token(user)
    _fresh_snapshot(db_mock, fetched_at=datetime.utcnow() - timedelta(minutes=20))
    mock_fetch = AsyncMock(return_value=_compsapi_payload(12))
    with patch("app.routers.extension.fetch_compsapi", new=mock_fetch):
        resp = client.post(
            "/api/v1/extension/analyze",
            json={"product": PRODUCT, "preferences": {"force_refresh": True}},
            headers=_auth(token),
        )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert mock_fetch.await_count >= 1
    assert data["quota"]["used"] == 1
    assert "force_refresh_cooled_down" not in data["cache"]


def test_force_refresh_without_snapshot_fetches(client, db_mock):
    """No cached snapshot at all — force refresh is an ordinary fresh lookup."""
    user = _prime_user(db_mock)
    token = _ext_token(user)
    db_mock.first_return_for(CompSnapshot, None)
    mock_fetch = AsyncMock(return_value=_compsapi_payload(12))
    with patch("app.routers.extension.fetch_compsapi", new=mock_fetch):
        resp = client.post(
            "/api/v1/extension/analyze",
            json={"product": PRODUCT, "preferences": {"force_refresh": True}},
            headers=_auth(token),
        )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert mock_fetch.await_count >= 1
    assert data["quota"]["used"] == 1


def test_correct_query_reruns_with_user_query(client, db_mock):
    """Correct-query reruns the original analysis input with the user's query
    override, marks the match as user-corrected, and counts the correction."""
    user = _prime_user(db_mock)
    token = _ext_token(user)
    payload = _compsapi_payload(12)
    with patch("app.routers.extension.fetch_compsapi", new=AsyncMock(return_value=payload)):
        resp = client.post("/api/v1/extension/analyze", json={"product": PRODUCT}, headers=_auth(token))
    assert resp.status_code == 200, resp.text
    analysis_id = resp.json()["analysis_id"]

    # make the original analysis retrievable by id
    analyses = [o for o in db_mock.added if isinstance(o, ExtensionAnalysis)]
    assert analyses
    db_mock.first_return_for(ExtensionAnalysis, analyses[0])

    with patch("app.routers.extension.fetch_compsapi", new=AsyncMock(return_value=payload)):
        resp2 = client.post(
            f"/api/v1/extension/analyze/{analysis_id}/correct-query",
            json={"query": "KitchenAid KSM150PSER mixer empire red"},
            headers=_auth(token),
        )
    assert resp2.status_code == 200, resp2.text
    data = resp2.json()
    assert data["match"]["method"] == "user_corrected"
    assert data["match"]["query_used"] == "KitchenAid KSM150PSER mixer empire red"
    assert data["corrected_from"] == analysis_id


def test_correct_query_rejects_other_users_analysis(client, db_mock):
    user = _prime_user(db_mock)
    token = _ext_token(user)
    db_mock.first_return_for(ExtensionAnalysis, None)  # not found for this user
    import uuid as _uuid
    resp = client.post(
        f"/api/v1/extension/analyze/{_uuid.uuid4()}/correct-query",
        json={"query": "some query"},
        headers=_auth(token),
    )
    assert resp.status_code == 404
