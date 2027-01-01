#!/usr/bin/env python3
"""Selection pipeline runner — the wired loop, end to end.

  tier-1: user product requests (units-weighted — bulk RFQs outrank)
  tier-2: google trends firehose (product-ish terms only)
      ↓
  relevance-gated CJ catalog match (real variant cost + real freight)
      ↓
  comps oracle verdict (cache-first, scan-class governor share)
      ↓
  ranked candidates → JSON report. NOTHING auto-lists — owner approval gate.

Runs on the oracle box inside the venv:
  cd ~/apps/Bargain/bargain-api && ../../scripts/selection_scan.py
  (or: .venv/bin/python /path/to/selection_scan.py)

CJ auth: self-mints from CJ_DROPSHIP_EMAIL + CJ_DROPSHIP_APIKEY in env
(token cached in /tmp/cj-dropship-token.json; 180d validity, refresh weekly).
Comps cost: only cold-cache queries hit upstream, scan-class capped by the
governor. With a warm shared brain this can cost zero quota.
"""
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# the runner lives in repo scripts/ but imports the API app — support both layouts
HERE = Path(__file__).resolve().parent
for cand in [HERE.parent / "bargain-api", Path.home() / "apps/Bargain/bargain-api"]:
    if (cand / "app").is_dir():
        sys.path.insert(0, str(cand))
        os.chdir(cand)
        break

import httpx  # noqa: E402

CJ_BASE = "https://developers.cjdropshipping.com/api2.0/v1"
CJ_TOKEN_CACHE = "/tmp/cj-dropship-token.json"
REPORT_PATH = "/tmp/selection-report.json"
SNAPSHOT_FRESH_DAYS = 7  # scans tolerate older cache than interactive users


def cj_token() -> str:
    try:
        cached = json.load(open(CJ_TOKEN_CACHE))
        if time.time() - cached.get("minted", 0) < 7 * 86400:  # refresh weekly, well inside 180d validity
            return cached["accessToken"]
    except Exception:
        pass
    email = os.environ.get("CJ_DROPSHIP_EMAIL", "")
    apikey = os.environ.get("CJ_DROPSHIP_APIKEY", "")
    if not email or not apikey:
        # fall back to the app .env if present
        envpath = Path.home() / "apps/Bargain/bargain-api/.env"
        if envpath.exists():
            for line in envpath.read_text().splitlines():
                if line.startswith("CJ_DROPSHIP_EMAIL="):
                    email = line.split("=", 1)[1].strip()
                if line.startswith("CJ_DROPSHIP_APIKEY="):
                    apikey = line.split("=", 1)[1].strip()
    if not email or not apikey:
        raise SystemExit("CJ_DROPSHIP_EMAIL / CJ_DROPSHIP_APIKEY not in env or .env — cannot mint token")
    resp = httpx.post(f"{CJ_BASE}/authentication/getAccessToken",
                      json={"email": email, "password": apikey}, timeout=20)
    data = resp.json().get("data") or {}
    token = data.get("accessToken")
    if not token:
        raise SystemExit(f"CJ auth failed: {resp.text[:150]}")
    json.dump({"accessToken": token, "minted": time.time()}, open(CJ_TOKEN_CACHE, "w"))
    return token


async def main():
    from app.db.session import SessionLocal
    from app.services.selection_pipeline import run_pipeline, demand_scan_terms
    from app.services.trend_firehose import collect_all
    from app.services.comp_service import query_hash
    from app.db.models import CompSnapshot

    db = SessionLocal()
    token = cj_token()

    # ── terms: tier-1 demand first, tier-2 trends fill the remainder ──
    demand = demand_scan_terms(db, min_requests=1, limit=15)
    print(f"tier-1 demand terms: {len(demand)}")
    for t, units in demand[:5]:
        print(f"  {t[:50]:52} units={units}")

    from app.services.selection_pipeline import deal_signal_terms
    deals = deal_signal_terms(db, days=7, limit=20)
    print(f"tier-2 deal-feed signals: {len(deals)}")
    for t, n in deals[:5]:
        print(f"  {t[:50]:52} deals={n}")

    trends = collect_all().get("product_signals", [])[:15]
    print(f"tier-2 trend terms: {len(trends)}")

    demand_set = {t for t, _ in demand}
    deal_set = {t for t, _ in deals}
    terms = ([t for t, _ in demand]
             + [t for t, _ in deals if t not in demand_set]
             + [t["term"] for t in trends if t["term"] not in demand_set and t["term"] not in deal_set])
    terms = terms[:20]  # hard batch cap — quota discipline, scan share is finite
    print(f"evaluating {len(terms)} terms")

    # ── comps lookup: cache-first through the governor, scan class ──
    from app.routers.extension import _fetch_and_store_snapshot

    async def comps_lookup(query: str) -> dict | None:
        qhash = query_hash(query)
        snap = db.query(CompSnapshot).filter(CompSnapshot.query_hash == qhash).first()
        if snap and snap.fetched_at and (datetime.utcnow() - snap.fetched_at) < timedelta(days=SNAPSHOT_FRESH_DAYS):
            return dict(snap.stats or {})
        try:
            snap = await _fetch_and_store_snapshot(db, query, consumer="scan")
            db.commit()
            return dict(snap.stats or {})
        except Exception as e:
            print(f"  comps miss for '{query[:40]}': {e}")
            return None

    candidates = await run_pipeline(terms, token, comps_lookup, max_products=1)
    db.close()

    report = {
        "ran_at": datetime.utcnow().isoformat(),
        "terms_evaluated": len(terms),
        "candidates": [
            {
                "term": c.term, "verdict": c.verdict, "title": c.title,
                "cj_pid": c.cj_pid, "cj_cost": c.cj_cost, "est_shipping": c.est_shipping,
                "comps_median": c.comps_median, "comps_count": c.comps_count,
                "suggested_price": c.suggested_price, "net_per_sale": c.net_per_sale,
                "fbt_scale_delta": round(max(0.0, (c.est_shipping or 0) - 3.05), 2),
                "creator_headroom_pct": c.creator_headroom,
                "flags": c.flags, "note": c.confidence_note,
            }
            for c in candidates
        ],
    }
    json.dump(report, open(REPORT_PATH, "w"), indent=2)

    buys = [c for c in candidates if c.verdict == "BUY"]
    print(f"\n=== {len(candidates)} candidates: {len(buys)} BUY ===")
    for c in candidates[:12]:
        print(f"  [{c.verdict:16}] {c.term[:30]:32} cost=${c.cj_cost or 0:.2f} median=${(c.comps_median or 0):.2f} net=${(c.net_per_sale or 0):.2f} fbt+${round(max(0.0, (c.est_shipping or 0) - 3.05), 2):.2f} {','.join(c.flags[:2])}")
    print(f"\nreport: {REPORT_PATH}")
    print("NOTHING auto-lists — owner approval gate. Review then decide.")

    # approval-loop wiring: actionable verdicts reach the owner by email —
    # a report sitting unread on the box is the same as no verdict at all.
    # fires only when there is something to decide (BUY/THIN/REVIEW) — silent otherwise.
    actionable = [c for c in candidates if c.verdict in ("BUY", "THIN", "REVIEW")]
    if actionable:
        try:
            from app.services.email_service import send_ops_notice
            lines = [f"selection scan {report['ran_at'][:16]} — {len(actionable)} actionable of {len(candidates)}", ""]
            for c in actionable[:8]:
                lines.append(
                    f"[{c.verdict}] {c.term[:45]}"
                )
                lines.append(
                    f"  cost=${c.cj_cost or 0:.2f} freight=${c.est_shipping or 0:.2f} "
                    f"median=${(c.comps_median or 0):.2f} (n={c.comps_count}) "
                    f"price=${(c.suggested_price or 0):.2f} net=${(c.net_per_sale or 0):.2f} "
                    f"creator-headroom={int((c.creator_headroom or 0) * 100)}%"
                )
                if c.flags:
                    lines.append(f"  flags: {', '.join(c.flags[:3])}")
            lines += ["", "full report: box /tmp/selection-report.json",
                      "nothing auto-lists — review and decide."]
            send_ops_notice(f"Selection scan: {len(actionable)} actionable candidate(s)", lines)
            print(f"ops email fired — {len(actionable)} actionable")
        except Exception as e:
            print(f"ops email failed (non-fatal): {e}")


if __name__ == "__main__":
    asyncio.run(main())
