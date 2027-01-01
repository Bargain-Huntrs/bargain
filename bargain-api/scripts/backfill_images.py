"""Backfill missing deal images — owner directive 2027-01-01: no imageless posts.

Recovery ladder per row:
  1. amazon with ASIN -> images-na CDN pattern (no scraping, no bot-gate).
     Fake ASINs return a 43-byte placeholder — anything under 500b is treated as missing.
  2. everything else  -> og:image scraped off the buy_url page with a browser UA.
Runs hourly via cron; ingestion gaps get healed within the hour.
"""
import sys, re, time
sys.path.insert(0, ".")
import urllib.request
from app.db.session import SessionLocal
from sqlalchemy import text

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml"}

def fetch(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read()

def amazon_image(asin):
    for tmpl in ("https://images-na.ssl-images-amazon.com/images/P/%s.jpg",
                 "https://m.media-amazon.com/images/P/%s.01.MZZZZZZZ.jpg"):
        try:
            data = fetch(tmpl % asin)
            if len(data) > 500:
                return tmpl % asin
        except Exception:
            pass
    return None

OG_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', re.I)
OG_RE2 = re.compile(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', re.I)

def og_image(url):
    try:
        html = fetch(url, timeout=12).decode("utf-8", errors="ignore")[:400000]
        m = OG_RE.search(html) or OG_RE2.search(html)
        if m and m.group(1).startswith("http"):
            return m.group(1)
    except Exception:
        pass
    return None

def main():
    db = SessionLocal()
    rows = db.execute(text("""
      SELECT id, asin, retailer, buy_url FROM arbitrage_deals
      WHERE (image_url IS NULL OR image_url='') AND status='active'
      ORDER BY created_at DESC LIMIT 120
    """)).fetchall()
    print(f"imageless active rows: {len(rows)}")
    healed, failed = 0, 0
    for r in rows:
        iid, asin, retailer, buy_url = r[0], (r[1] or "").strip(), (r[2] or "").lower(), (r[3] or "").strip()
        img = None
        if retailer == "amazon" and asin:
            img = amazon_image(asin)
        if not img and buy_url.startswith("http"):
            img = og_image(buy_url)
        if img:
            db.execute(text("UPDATE arbitrage_deals SET image_url=:u WHERE id=:i"), {"u": img, "i": str(iid)})
            healed += 1
        else:
            failed += 1
        time.sleep(0.3)
    db.commit()
    print(f"healed: {healed}, unrecoverable this pass: {failed}")
    db.close()

if __name__ == "__main__":
    main()
