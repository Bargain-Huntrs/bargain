"""CJ order routing — customer order → supplier order → tracking sync.

SAFETY MODEL (non-negotiable):
- every mutation requires live=True explicitly; default is dry-run which
  validates and returns the payload WITHOUT sending it
- order placement is money-moving — never called by automation until the
  human-review queue from the spec exists; v1 is manual-trigger only
- read endpoints (order query, tracking) are always safe

Flow per spec: TikTok/customer order lands → we build a CJ order from the
listing package (vid, qty) + customer ship-to → CJ ships direct to customer
(blind — customer never sees CJ) → tracking number syncs back to the channel
inside TikTok's 2-business-day dispatch SLA.
"""
import logging
import time
import uuid

import httpx

from app.services.selection_pipeline import CJ_BASE

logger = logging.getLogger(__name__)


def _headers(token: str) -> dict:
    return {"CJ-Access-Token": token, "Content-Type": "application/json"}


def build_order_payload(vid: str, qty: int, ship_to: dict, order_remark: str = "") -> dict:
    """ship_to keys: name, phone, country ('US'), state, city, address, zip.
    Payload mirrors CJ createOrderV2 contract; validated shape is returned
    in dry-run so wiring errors surface before money moves."""
    required = ["name", "phone", "state", "city", "address", "zip"]
    missing = [k for k in required if not ship_to.get(k)]
    if missing:
        raise ValueError(f"ship_to missing: {missing}")
    return {
        "orderNum": uuid.uuid4().hex[:20],   # our idempotency key — CJ dedupes on it
        "countryCode": "US",
        "products": [{"vid": str(vid), "quantity": qty}],
        "consignee": {
            "name": ship_to["name"][:30],
            "phone": str(ship_to["phone"])[:20],
            "country": "US",
            "province": ship_to["state"],
            "city": ship_to["city"],
            "address": ship_to["address"][:200],
            "zip": str(ship_to["zip"])[:12],
        },
        "remark": order_remark[:200],
        "fromType": 0,
    }


def place_order(payload: dict, token: str, live: bool = False) -> dict:
    """dry-run by default: validates locally, returns {'dry_run': True, 'payload'}.
    live=True actually places the order — real money, supplier ships real goods."""
    if not live:
        return {"dry_run": True, "orderNum": payload.get("orderNum"), "payload": payload}
    try:
        r = httpx.post(f"{CJ_BASE}/shopping/order/createOrderV2",
                       json=payload, headers=_headers(token), timeout=30.0)
        d = r.json()
        return {"dry_run": False, "code": d.get("code"), "message": d.get("message"), "data": d.get("data")}
    except Exception as e:
        logger.error("cj createOrder exception: %s", e)
        return {"dry_run": False, "error": str(e)}


def query_order(order_num: str, token: str) -> dict | None:
    """Order status by OUR orderNum. Read-only, always safe."""
    try:
        r = httpx.get(f"{CJ_BASE}/shopping/order/query",
                      params={"orderNum": order_num},
                      headers={"CJ-Access-Token": token}, timeout=20.0)
        d = r.json()
        return d.get("data") if d.get("code") == 200 else None
    except Exception as e:
        logger.warning("cj order query failed: %s", e)
        return None


def list_orders(token: str, page: int = 1, size: int = 10) -> list[dict]:
    """Recent CJ orders — the empty list is the correct answer today (nothing
    placed yet); non-empty after first live order. Read-only."""
    try:
        r = httpx.get(f"{CJ_BASE}/shopping/order/list",
                      params={"page": page, "size": size},
                      headers={"CJ-Access-Token": token}, timeout=20.0)
        d = r.json()
        data = d.get("data") or {}
        return data.get("list") or data.get("content") or []
    except Exception as e:
        logger.warning("cj order list failed: %s", e)
        return []


def get_tracking(order_num: str, token: str) -> dict | None:
    """Tracking number + carrier once CJ ships. Syncs back to TikTok — the
    2-business-day dispatch SLA makes this the most time-sensitive poll in
    the whole system."""
    try:
        r = httpx.get(f"{CJ_BASE}/logistic/getTrackInfo",
                      params={"orderNum": order_num},
                      headers={"CJ-Access-Token": token}, timeout=20.0)
        d = r.json()
        return d.get("data") if d.get("code") == 200 else None
    except Exception as e:
        logger.warning("cj tracking failed: %s", e)
        return None


# TODO: /payment/balance returns 1600101 interface-not-found — find correct
# balance endpoint in CJ docs before first live order. Non-blocking: order
# placement itself reports insufficient funds.
def check_balance(token: str) -> dict | None:
    """CJ wallet balance — orders fail without funds; the human-review queue
    needs this number before any live placement."""
    try:
        r = httpx.get(f"{CJ_BASE}/payment/balance", headers={"CJ-Access-Token": token}, timeout=15.0)
        d = r.json()
        return d.get("data") if d.get("code") == 200 else {"code": d.get("code"), "message": str(d.get("message"))[:80]}
    except Exception as e:
        return {"error": str(e)}
