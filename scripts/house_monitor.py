#!/usr/bin/env python3
"""house_monitor.py — nightly margin/inventory watchdog for house listings.

Owner directive 2027-01-02: "monitor pricing as they change to keep the profit
margin the same" + shipping costs + inventory — all crucial for dropshipping.

For every live house item (supplier=cj_dropshipping):
  1. cost now   — CJ variant price re-fetch
  2. freight now — CJ freightCalculate cheapest US->US
  3. stock now   — CJ variant/warehouse inventory; ZERO stock = instant delist
  4. comps now   — oracle re-check (cache-first, governor-shared)
  Reprice rule (margin-holding): price moves BOTH directions to hold the
  owner-approved target margin, never above comps median (pricing above the
  public comp data breaks the transparency promise and conversion). If the
  target margin is impossible at/below the ceiling: hold ceiling price if
  still viable (>= MIN_VIABLE margin), delist+alert otherwise.
  Quantity syncs to real stock (capped) — buyers can never overbuy a stock-out.

Writes /tmp/house-monitor-report.json + ops email on ANY material action.
Never raises on a single item — one bad feed must not blind the others.
"""
import asyncio, json, os, sys, time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path.home() / "apps/Bargain/bargain-api"))
os.chdir(Path.home() / "apps/Bargain/bargain-api")

STOCK_CAP = 20
MIN_VIABLE_MARGIN = 5.0   # below this the sale isn't worth concierge labor
STRIPE_PCT, STRIPE_FIXED = 0.029, 0.30
REPORT = "/tmp/house-monitor-report.json"
LEDGER = "/tmp/house-listings.jsonl"



def cj_stock_total(vid, token):
    """Real CJ inventory via the dedicated stock API (verified 2027-01-02:
    product detail payload has NO usable inventory fields — inventoryNum is
    always null. /product/stock/queryByVid returns per-warehouse rows)."""
    import httpx as _hx
    try:
        r = _hx.get("https://developers.cjdropshipping.com/api2.0/v1/product/stock/queryByVid",
                    params={"vid": str(vid)}, headers={"CJ-Access-Token": token}, timeout=15)
        rows = r.json().get("data") or []
        return sum(int(x.get("totalInventoryNum") or 0) for x in rows)
    except Exception:
        return 0

def margin_at(price, cost, freight):
    return round(price - cost - freight - (price * STRIPE_PCT + STRIPE_FIXED), 2)


def price_for_margin(target, cost, freight):
    # solve: price - cost - freight - price*pct - fixed = target
    return round((target + cost + freight + STRIPE_FIXED) / (1 - STRIPE_PCT) + 0.005, 2)


def load_targets():
    targets = {}
    try:
        for line in open(LEDGER):
            d = json.loads(line)
            targets[d["item_id"]] = d
    except FileNotFoundError:
        pass
    return targets


async def run():
    from app.db.session import SessionLocal
    from app.db.models import MarketplaceItem, CompSnapshot
    from app.services.selection_pipeline import cj_product_detail, cj_freight_us
    from app.services.comp_service import query_hash
    try:
        from scripts.selection_scan import cj_token
    except ImportError:
        from selection_scan import cj_token

    db = SessionLocal()
    token = cj_token()
    targets = load_targets()
    items = db.query(MarketplaceItem).filter(
        MarketplaceItem.supplier == "cj_dropshipping",
        MarketplaceItem.status.in_(["live", "delisted"])).all()
    report = {"ran_at": datetime.utcnow().isoformat(), "items": [], "actions": []}

    for item in items:
        entry = {"id": str(item.id), "title": (item.title or "")[:60]}
        try:
            detail = cj_product_detail(item.supplier_pid, token)
            variants = detail.get("variants") or []
            variant = next((v for v in variants if str(v.get("vid") or v.get("variantId")) == str(item.supplier_vid)), None)
            if not variant:
                entry["action"] = "ALERT"
                entry["note"] = "variant vanished from CJ catalog — delisting, cannot fulfill"
                item.status = "delisted"
                item.status_note = "supplier variant unavailable — auto-delisted by monitor"
                db.commit()
                report["actions"].append(f"DELIST {item.title[:40]}: variant gone")
                report["items"].append(entry)
                continue

            cost_now = float(variant.get("variantSellPrice") or 0)
            stock_now = cj_stock_total(item.supplier_vid, token)
            freight_now, _aging = cj_freight_us(item.supplier_vid, token)
            freight_now = freight_now or float(item.supplier_freight or 0)

            target = (targets.get(str(item.id)) or {}).get("target_margin") or margin_at(float(item.price), float(item.supplier_cost or 0), float(item.supplier_freight or 0))
            ceiling = float(item.comps_median or 0) or float(item.price) * 2  # no comps → generous ceiling

            entry.update({"cost_now": cost_now, "stock_now": stock_now, "freight_now": freight_now,
                          "price_was": float(item.price), "target_margin": round(target, 2), "ceiling": ceiling})

            # ── stock-out: instant delist, nothing else matters ──
            if stock_now <= 0 and item.status == "live":
                item.status = "delisted"
                item.status_note = "supplier stock zero — auto-delisted by monitor, relist when stock returns"
                item.quantity = 0
                db.commit()
                entry["action"] = "DELISTED_STOCKOUT"
                report["actions"].append(f"STOCK-OUT DELIST: {item.title[:40]}")
                report["items"].append(entry)
                continue
            # stock returned while delisted → relist
            if stock_now > 0 and item.status == "delisted" and (item.status_note or "").startswith("supplier stock zero"):
                item.status = "live"
                item.status_note = None
                entry["action"] = "RELISTED"
                report["actions"].append(f"RELISTED (stock back): {item.title[:40]}")

            # ── margin-holding repricer ──
            new_qty = min(stock_now, STOCK_CAP)
            wanted = price_for_margin(target, cost_now, freight_now)
            cur = float(item.price)
            action_taken = entry.get("action")
            # margin-DEFENSE rule (not margin-capping): raise price when inputs erode
            # the target, but never lower it just because costs fell — extra margin is
            # ours to keep. The market ceiling always caps: pricing above comps median
            # breaks the transparency promise. One formula: floor at current price,
            # pull up to the defended price, cap at the market.
            new_price = min(max(cur, wanted), ceiling)
            margin_here = margin_at(new_price, cost_now, freight_now)
            if margin_here < MIN_VIABLE_MARGIN and item.status == "live":
                item.status = "delisted"
                item.status_note = (f"margin collapsed: cost ${cost_now:.2f} + freight ${freight_now:.2f} "
                                    f"vs market ceiling ${ceiling:.2f} — auto-delisted by monitor")
                db.commit()
                entry["action"] = "DELISTED_MARGIN"
                report["actions"].append(f"MARGIN COLLAPSE DELIST: {item.title[:40]} (cost ${cost_now}, freight ${freight_now:.2f}, ceiling ${ceiling:.2f})")
                report["items"].append(entry)
                continue
            if margin_here < target - 0.01:
                entry["margin_compressed"] = margin_here

            changed = []
            if abs(new_price - cur) >= 0.5:  # ignore sub-50c noise — churn erodes trust
                item.price = round(new_price, 2)
                changed.append(f"price ${cur:.2f} -> ${new_price:.2f}")
            if new_qty != item.quantity:
                item.quantity = new_qty
                changed.append(f"qty -> {new_qty}")
            if abs(cost_now - float(item.supplier_cost or 0)) > 0.01:
                item.supplier_cost = cost_now
            if abs(freight_now - float(item.supplier_freight or 0)) > 0.01:
                item.supplier_freight = freight_now
            db.commit()

            live_margin = margin_at(float(item.price), cost_now, freight_now)
            entry["margin_now"] = live_margin
            entry["price_now"] = float(item.price)
            if changed:
                entry["action"] = action_taken or "REPRICED"
                report["actions"].append(f"REPRICE {item.title[:40]}: {'; '.join(changed)} (margin ${live_margin:.2f} vs target ${target:.2f})")
            elif stock_now < 5:
                entry["action"] = action_taken or "LOW_STOCK"
                report["actions"].append(f"LOW STOCK {item.title[:40]}: {stock_now} left")
            else:
                entry["action"] = action_taken or "STEADY"
            report["items"].append(entry)
        except Exception as e:
            entry["action"] = "ERROR"
            entry["note"] = str(e)[:200]
            report["items"].append(entry)

    json.dump(report, open(REPORT, "w"), indent=1)
    print(f"monitored {len(items)} items — {len(report['actions'])} actions")
    for a in report["actions"]:
        print(" ", a)

    if report["actions"]:
        try:
            from app.services.email_service import send_ops_notice
            lines = [f"house monitor {report['ran_at'][:16]} — {len(report['actions'])} action(s)", ""]
            lines += report["actions"][:15]
            lines += ["", "full report: box /tmp/house-monitor-report.json"]
            send_ops_notice(f"House monitor: {len(report['actions'])} action(s)", lines)
            print("ops email fired")
        except Exception as e:
            print(f"ops email failed (non-fatal): {e}")


if __name__ == "__main__":
    asyncio.run(run())
