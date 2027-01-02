#!/usr/bin/env python3
"""house_list.py — publish owner-approved selection candidates as house listings.

Operator-run (never cron): the approval gate is a human decision, this script
is just the mechanical execution of it. Usage:
  .venv/bin/python house_list.py "saw bare tool" "portable charger" "25w portable"

Per approved term:
  1. fresh CJ detail — vid, current cost, images, stock (never trust the scan's
     stale snapshot for money values)
  2. images downloaded into the marketplace upload dir (4-photo standard)
  3. marketplace_items row: commodity, supplier linkage frozen, comps fields
     from the scan report, status live, quantity synced to real CJ stock
  4. economics recorded in /tmp/house-listings.jsonl so house_monitor.py knows
     the margin target the owner approved ("keep the profit margin the same")

House economics (marketplace channel, conservative): collected = price
(free-shipping worst case), costs = cj_cost + freight + stripe 2.9%+$0.30.
No TikTok referral, no creator commission — the house IS the seller.
"""
import json, os, sys, time, uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path.home() / "apps/Bargain/bargain-api"))
os.chdir(Path.home() / "apps/Bargain/bargain-api")

import httpx

HOUSE_EMAIL = "house@bargainhuntrs.com"
LEDGER = "/tmp/house-listings.jsonl"
UPLOAD_DIR = os.environ.get("MARKETPLACE_UPLOAD_DIR", os.path.expanduser("~/apps/Bargain/marketplace-photos"))
STOCK_CAP = 20  # never expose more than this many units buyable at once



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

def main():
    terms = sys.argv[1:]
    if not terms:
        raise SystemExit("usage: house_list.py <term> [<term>...]")

    from app.db.session import SessionLocal
    from app.db.models import User, MarketplaceItem, MarketplacePartner
    from app.services.selection_pipeline import cj_product_detail, pick_variant, cj_freight_us
    # cj_token lives in the scan runner — layout differs repo vs box
    try:
        from scripts.selection_scan import cj_token
    except ImportError:
        sys.path.insert(0, str(Path.home() / "apps/Bargain/bargain-api"))
        from selection_scan import cj_token

    report = json.load(open("/tmp/selection-report.json"))
    cands = {c["term"]: c for c in report.get("candidates", [])}
    db = SessionLocal()
    token = cj_token()

    # house seller account — created once, agreement pre-accepted (the house
    # authored the agreement; operator execution IS the acceptance)
    house = db.query(User).filter(User.email == HOUSE_EMAIL).first()
    if not house:
        house = User(id=uuid.uuid4(), email=HOUSE_EMAIL, first_name="BargainHuntrs", last_name="House",
                     hashed_password="!disabled-no-login", is_active=True)
        db.add(house)
        db.commit()
        db.refresh(house)
        print(f"house user created: {house.id}")
    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == house.id).first()
    if not partner:
        partner = MarketplacePartner(user_id=house.id, status="approved")
        db.add(partner)
        db.commit()
    try:
        partner.agreement_version = "v1-2026-12-31"
        db.commit()
    except Exception:
        db.rollback()

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    results = []
    for term in terms:
        c = cands.get(term)
        if not c:
            print(f"SKIP {term}: not in scan report")
            continue
        pid = c["cj_pid"]
        detail = cj_product_detail(pid, token)
        if not detail:
            print(f"SKIP {term}: CJ detail fetch failed — not listing blind")
            continue
        variant = pick_variant(detail)
        if not variant:
            print(f"SKIP {term}: no priced variant")
            continue
        vid = str(variant.get("vid") or variant.get("variantId") or "")
        cost_now = float(variant.get("variantSellPrice") or 0)
        stock_now = cj_stock_total(vid, token)
        freight_now, aging = cj_freight_us(vid, token)
        if not vid or cost_now <= 0:
            print(f"SKIP {term}: vid/cost unresolved")
            continue
        if stock_now <= 0:
            print(f"SKIP {term}: CJ stock is ZERO — cannot list what we cannot fulfill")
            continue

        price = float(c.get("suggested_price") or 0)
        if price <= 0:
            print(f"SKIP {term}: no suggested price in report")
            continue

        # images — up to 4, downloaded into the upload dir like real uploads
        imgs = []
        raw_imgs = detail.get("productImageSet") or []
        if isinstance(raw_imgs, str):
            raw_imgs = [raw_imgs]
        for url in raw_imgs[:4]:
            try:
                r = httpx.get(url, timeout=25, follow_redirects=True)
                if r.status_code == 200 and len(r.content) > 1024:
                    fname = f"house-{uuid.uuid4().hex[:12]}.jpg"
                    with open(os.path.join(UPLOAD_DIR, fname), "wb") as fh:
                        fh.write(r.content)
                    imgs.append(f"/api/v1/marketplace/photos/{fname}")
            except Exception as e:
                print(f"  image fetch failed: {e}")

        # margin under conservative house economics at listing time
        stripe = price * 0.029 + 0.30
        margin_now = round(price - cost_now - freight_now - stripe, 2)
        target_margin = float(c.get("net_per_sale") or margin_now)  # owner-approved target

        item = MarketplaceItem(
            id=uuid.uuid4(),
            seller_id=house.id,
            inventory_type="commodity",
            title=(c.get("title") or term)[:500],
            description=(f"{c.get('title') or term}\n\n"
                         f"New, ships direct from our US supplier network. "
                         f"Price validated against real sold comps — median ${float(c.get('comps_median') or 0):.2f} "
                         f"across {c.get('comps_count') or 0} recent sales."),
            category="tools" if "tool" in term else "electronics",
            condition="new",
            photos=imgs,
            quantity=min(stock_now, STOCK_CAP),
            price=price,
            comps_median=c.get("comps_median"),
            comps_count=c.get("comps_count"),
            comps_checked_at=datetime.utcnow(),
            comps_query=term,
            status="live",
            supplier="cj_dropshipping",
            supplier_pid=str(pid),
            supplier_vid=vid,
            supplier_cost=cost_now,
            supplier_freight=freight_now or None,
            fulfills_demands=[term],
        )
        db.add(item)
        db.commit()
        ledger = {"ts": time.time(), "item_id": str(item.id), "term": term, "price": price,
                  "target_margin": target_margin, "listed_cost": cost_now, "listed_freight": freight_now,
                  "margin_at_listing": margin_now, "stock_at_listing": stock_now}
        with open(LEDGER, "a") as fh:
            fh.write(json.dumps(ledger) + "\n")
        print(f"LIVE {term}: price=${price} cost=${cost_now} freight=${freight_now:.2f} "
              f"stock={stock_now} margin=${margin_now} photos={len(imgs)} id={item.id}")
        results.append(str(item.id))
    print(f"done — {len(results)} live")


if __name__ == "__main__":
    main()
