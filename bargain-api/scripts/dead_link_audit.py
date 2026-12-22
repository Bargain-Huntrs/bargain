#!/usr/bin/env python3
"""Dead-link audit — archives active deals whose buy links resolve to 404/410
or obvious soft-404 retailer pages. Dead outbound links burn real clicks:
the click counts, the commission can't.

Companion to feed_hygiene.py (which only fixes aggregator-domain links and
never checks whether the target still exists). Established 2026-12-22 after a
sampled ADOR deep link was found 404 while the deal stayed 'active'.

Run: python3 scripts/dead_link_audit.py [--dry-run] [--limit N]
Cron: daily — cheap: ~400 HEAD/GET requests against retailer CDNs.

Safety rules:
  - Only 404/410 final statuses archive a deal.
  - 403/503/timeouts → counted as "blocked/unknown", NEVER archived
    (retailers bot-block aggressively; a blocked probe isn't a dead product).
  - Soft-404 URL patterns (not-found/expired in final URL) archive only when
    the request also returned a 4xx — a redirect alone isn't proof.
"""
import argparse
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

import psycopg2

LOG = Path("/home/opc/apps/Bargain/logs/dead-link-audit.log")
DEAD_URL_PATTERNS = re.compile(
    r"(not[-_]?found|page[-_]?expired|product[-_]?unavailable|out[-_]?of[-_]?stock|error\.html|/404)",
    re.I,
)
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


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


def probe(url):
    """Return (final_status, final_url, error). status 0 = network failure."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.geturl(), None
    except urllib.error.HTTPError as e:
        return e.code, e.geturl() if hasattr(e, "geturl") else url, None
    except Exception as e:
        return 0, url, str(e)[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="report only, no archiving")
    ap.add_argument("--limit", type=int, default=400)
    args = ap.parse_args()

    conn = db_conn()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("""
        SELECT id, buy_url, retailer FROM arbitrage_deals
        WHERE status = 'active' AND buy_url IS NOT NULL AND buy_url != ''
        ORDER BY detected_at DESC
        LIMIT %s
    """, (args.limit,))
    rows = cur.fetchall()

    dead, blocked, ok = [], [], 0
    for row_id, url, retailer in rows:
        status, final_url, err = probe(url)
        if status in (404, 410):
            dead.append((row_id, url, status, final_url))
        elif status == 0:
            # one retry on network failure before counting as blocked
            status, final_url, err = probe(url)
            if status in (404, 410):
                dead.append((row_id, url, status, final_url))
            else:
                blocked.append((row_id, url, status, err))
        elif status in (401, 403, 429, 503):
            blocked.append((row_id, url, status, err))
        elif DEAD_URL_PATTERNS.search(final_url or "") and status >= 400:
            dead.append((row_id, url, status, final_url))
        else:
            ok += 1

    if not args.dry_run:
        for row_id, url, status, final_url in dead:
            # dead_report_count>0 permanently suppresses re-ingestion of the
            # same product by the impact/amazon scrapers (dead stays dead).
            cur.execute(
                "UPDATE arbitrage_deals SET status = 'archived', "
                "dead_report_count = COALESCE(dead_report_count, 0) + 1 WHERE id = %s",
                (row_id,),
            )

    # Foreign-attribution sweep — no HTTP needed. Any active deal whose
    # buy_url is an affiliate tracker NOT carrying our ids pays someone else.
    # (Found live 2026-12-22: bensbargains CJ id + foreign impact id 10531 in
    # active inventory, ingested through the RSS extraction hole.)
    cur.execute("""
        SELECT id, buy_url FROM arbitrage_deals
        WHERE status = 'active' AND (
            buy_url ILIKE ANY(ARRAY['%kqzyfj%','%dpbolvw%','%jdoqocy%','%tkqlhce%','%anrdoezrs%',
                                    '%shareasale.com%','%avantlink.com%','%awin1.com%','%linksynergy.com%',
                                    '%skimlinks.com%','%redirectingat.com%'])
            OR ((buy_url ILIKE '%sjv.io%' OR buy_url ILIKE '%pxf.io%' OR buy_url ILIKE '%goto.%')
                AND buy_url NOT ILIKE '%1208408%')
            OR (buy_url ILIKE '%amazon.com%' AND buy_url ILIKE '%tag=%' AND buy_url NOT ILIKE '%tag=bargain0ae-20%')
        )
    """)
    foreign = cur.fetchall()
    if foreign and not args.dry_run:
        for row_id, url in foreign:
            cur.execute(
                "UPDATE arbitrage_deals SET status = 'archived', "
                "dead_report_count = COALESCE(dead_report_count, 0) + 1 WHERE id = %s",
                (row_id,),
            )
    if foreign:
        log_line(f"  foreign-attribution: {len(foreign)} deal(s){' archived' if not args.dry_run else ''} paying third parties")
        for row_id, url in foreign[:10]:
            log_line(f"  foreign: id={row_id} {url[:90]}")

    mode = "DRY-RUN " if args.dry_run else ""
    log_line(
        f"{mode}audit: {len(rows)} probed — {ok} ok, {len(dead)} dead"
        f"{' (archived)' if dead and not args.dry_run else ''}, {len(blocked)} blocked/unknown"
    )
    for row_id, url, status, final_url in dead[:50]:
        log_line(f"  dead {status}: id={row_id} {url[:90]}")
    for row_id, url, status, err in blocked[:15]:
        log_line(f"  blocked {status}: id={row_id} {url[:80]} {err or ''}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
