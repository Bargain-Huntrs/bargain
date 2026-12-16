"""Impact conversion sync — mark affiliate_clicks rows converted when the
network reports an action.

Click rows get their id appended to outbound tracking URLs as subId1 (Impact)
or sid (CJ) by attach_click_subid(). The Impact action report returns those
values back on each converted action, letting us join network-side sales to
the exact click row that caused them.
"""

import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

import httpx

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.models import AffiliateClick
from app.services import impact_api

logger = logging.getLogger(__name__)

LOOKBACK_DAYS = 45


async def fetch_impact_actions(days: int = LOOKBACK_DAYS) -> list[dict]:
    """Pull the Impact action listing for the trailing window."""
    sid = settings.IMPACT_ACCOUNT_SID
    if not sid or not settings.IMPACT_AUTH_TOKEN:
        logger.debug("Impact creds not configured — skipping action fetch")
        return []
    start = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00Z")
    end = datetime.utcnow().strftime("%Y-%m-%dT23:59:59Z")
    url = f"{impact_api.IMPACT_API_BASE}/Mediapartners/{sid}/Reports/mp_action_listing_fast"
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            url,
            auth=impact_api._get_auth(),
            headers=impact_api._get_headers(),
            params={"START_DATE": start, "END_DATE": end, "PageSize": "500"},
        )
    if resp.status_code != 200:
        logger.warning(f"Impact action report HTTP {resp.status_code}")
        return []
    actions = []
    if resp.text.lstrip().startswith("{"):
        try:
            data = resp.json()
        except ValueError as e:
            logger.warning(f"Impact action report JSON parse error: {e}")
            return []
        records = data.get("Records") or data.get("ActionList") or []
        for rec in records:
            actions.append({
                "subid": rec.get("SubId1") or rec.get("SubId2") or rec.get("SubId3") or rec.get("SharedId") or "",
                "payout": rec.get("Payout") or rec.get("Action_Cost") or "0",
                "status": rec.get("Status") or "",
                "campaign": rec.get("CampaignName") or rec.get("Campaign") or "",
            })
        return actions
    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError as e:
        logger.warning(f"Impact action report parse error: {e}")
        return []
    for rec in root.iter("Record"):
        def field(name: str) -> str:
            el = rec.find(name)
            return el.text.strip() if el is not None and el.text else ""
        actions.append({
            "subid": field("SubId1") or field("SubId2") or field("SubId3") or field("SharedId"),
            "payout": field("Payout") or field("Action_Cost") or "0",
            "status": field("Status"),
            "campaign": field("CampaignName") or field("Campaign"),
        })
    return actions


async def sync_impact_conversions() -> dict:
    """Mark affiliate_clicks converted for every Impact action whose sub-id
    matches a click row id. Idempotent — safe to run every few hours."""
    actions = await fetch_impact_actions()
    if not actions:
        return {"actions": 0, "matched": 0, "commission": 0.0}

    db = SessionLocal()
    matched = 0
    commission = 0.0
    try:
        for action in actions:
            subid = action.get("subid") or ""
            try:
                click_id = UUID(subid)
            except (ValueError, TypeError):
                continue
            click = db.query(AffiliateClick).filter(AffiliateClick.id == click_id).first()
            if click is None:
                continue
            try:
                payout = float(action.get("payout") or 0)
            except (ValueError, TypeError):
                payout = 0.0
            if not click.converted:
                click.converted = True
                click.commission_earned = payout
                matched += 1
                commission += payout
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Conversion sync failed: {e}", exc_info=True)
        return {"actions": len(actions), "matched": 0, "commission": 0.0, "error": str(e)}
    finally:
        db.close()

    if matched:
        logger.info(f"Impact conversion sync: {matched} clicks converted, ${commission:.2f} commission")
    return {"actions": len(actions), "matched": matched, "commission": commission}
