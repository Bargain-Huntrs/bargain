#!/usr/bin/env python3
"""Weekly feed-hygiene audit — finds active deals whose buy links point at
aggregator pages (slickdeals, bensbargains, etc. — zero commission, feeds
competitors) and rewrites them to tagged Amazon Associates links when an ASIN
is on record. Logs counts; exits nonzero if unfixable rows remain.

Established after the 2026-12-16 audit found 86 dead aggregator links in prod.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

AGGREGATORS = (
    "slickdeals.net", "bensbargains.com", "bensbargains.net", "dealnews.com",
    "hip2save.com", "bradsdeals.com", "offers.com", "retailmenot.com",
    "gottadeal.com", "dealsea.com", "techbargains.com",
)
AMAZON_TAG = "bargain0ae-20"
LOG = Path("/home/opc/apps/Bargain/logs/feed-hygiene.log")


def db_conn():
    env = {}
    for line in open("/home/opc/apps/Bargain/bargain-api/.env"):
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip("\"'")
    url = env["DATABASE_URL"]
    m = re.match(r"postgres(?:ql)?://([^:]+):([^@]+)@([^:/]+)(?::(\d+))?/([^?]+)", url)
    u, p, h, po, db = m.groups()
    return psycopg2.connect(host=h, port=po or 5432, user=u, password=p, dbname=db, sslmode="require")


def log_line(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with LOG.open("a") as fh:
        fh.write(f"{stamp} {msg}\n")
    print(msg)


def main():
    conn = db_conn()
    conn.autocommit = True
    cur = conn.cursor()
    like_clauses = " OR ".join(f"buy_url ILIKE '%{d}%'" for d in AGGREGATORS)
    cur.execute(f"""
        SELECT id, buy_url, asin, title FROM arbitrage_deals
        WHERE status = 'active' AND ({like_clauses})
    """)
    rows = cur.fetchall()
    fixed = 0
    unfixable = []
    for row_id, url, asin, title in rows:
        if asin and re.fullmatch(r"[A-Z0-9]{10}", asin.strip().upper()):
            tagged = f"https://www.amazon.com/dp/{asin.strip().upper()}?tag={AMAZON_TAG}"
            cur.execute("UPDATE arbitrage_deals SET buy_url = %s WHERE id = %s", (tagged, row_id))
            fixed += 1
        else:
            unfixable.append({"id": row_id, "url": url, "title": (title or "")[:80]})

    log_line(f"audit: {len(rows)} aggregator-linked active deal(s); fixed {fixed}; unfixable {len(unfixable)}")
    if unfixable:
        detail = Path("/home/opc/apps/Bargain/logs/feed-hygiene-unfixable.json")
        detail.write_text(json.dumps(unfixable, indent=1))
        log_line(f"unfixable rows written to {detail} — need manual review")
        conn.close()
        return 1
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
