"""Prime same-day delivery client — the cross-portfolio moat (spec:
docs/PRIME_SAMEDAY_INTEGRATION.md).

Design rules baked in:
- same-day is an UPGRADE, never a dependency — every failure path falls
  back to the standard carrier tier silently. a dead courier network must
  never mean a dead order.
- the fleet is carrier of record; Bargain is merchant of record for the
  product only. declaredValueUsd is mandatory (prime-api hard gate).
- v1 metro gate: same-metro buyer+seller pairs in coverage zips only.
"""
import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

PRIME_API = os.environ.get("PRIME_API_URL", "https://api.primetransit.com")
PRIME_ENABLED = os.environ.get("PRIME_SAMEDAY_ENABLED", "").lower() in ("1", "true", "yes")

# v1 founding-metro coverage: Atlanta ZIP prefixes. density-first doctrine —
# expansion follows Prime fleet coverage, city by city.
COVERAGE_ZIP_PREFIXES = tuple(os.environ.get("PRIME_COVERAGE_ZIPS", "303").split(","))

# pickup/dropoff windows for the delivery-request payload
DEFAULT_VEHICLE_CLASS = "standard"


def zip_in_coverage(zipcode: Optional[str]) -> bool:
    if not zipcode:
        return False
    z = zipcode.strip()[:5]
    return any(z.startswith(p.strip()) for p in COVERAGE_ZIP_PREFIXES if p.strip())


def prime_configured() -> bool:
    return PRIME_ENABLED


async def estimate_same_day(
    pickup_address: str,
    dropoff_address: str,
    timeout: float = 15.0,
) -> Optional[dict]:
    """Ask Prime whether a courier run is coverable and what it costs.
    Returns None on ANY failure — callers treat None as 'standard tier',
    never as an error worth surfacing."""
    if not PRIME_ENABLED:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(
                f"{PRIME_API}/api/public/delivery-requests/estimate",
                json={
                    "pickup": {"address": pickup_address},
                    "dropoff": {"address": dropoff_address},
                    "requestKind": "delivery",
                },
            )
            if r.status_code != 200:
                logger.info("prime estimate non-200: %s", r.status_code)
                return None
            data = r.json()
            est = data.get("estimate") or data
            if not est or not est.get("fleetPriced"):
                return None  # no fleet coverage = standard tier, silently
            return {
                "costUsd": float(est.get("costUsd") or 0),
                "miles": est.get("miles"),
                "minutes": est.get("minutes"),
            }
    except Exception as exc:
        logger.info("prime estimate unreachable — standard tier fallback: %s", type(exc).__name__)
        return None


async def create_delivery(
    pickup_address: str,
    dropoff_address: str,
    declared_value_usd: float,
    package_description: str,
    order_id: str,
    timeout: float = 20.0,
) -> Optional[str]:
    """Create the delivery-request on Prime. Returns the delivery id or None.
    source tag lets Prime ops see marketplace-originated volume distinctly."""
    if not PRIME_ENABLED:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(
                f"{PRIME_API}/api/public/delivery-requests",
                json={
                    "pickup": {"address": pickup_address},
                    "dropoff": {"address": dropoff_address},
                    "packageDetails": {
                        "declaredValueUsd": declared_value_usd,
                        "description": package_description[:300],
                    },
                    "requestKind": "delivery",
                    "source": "bargain-marketplace",
                    "externalRef": order_id,
                },
            )
            if r.status_code not in (200, 201):
                logger.warning("prime delivery create failed: %s %s", r.status_code, r.text[:200])
                return None
            data = r.json()
            return str(data.get("id") or data.get("deliveryId") or "") or None
    except Exception as exc:
        logger.error("prime delivery create error order=%s: %s", order_id, type(exc).__name__)
        return None
