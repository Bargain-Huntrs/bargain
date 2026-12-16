import json
from urllib.parse import urlparse

cache_path = "/home/opc/apps/Bargain/bargain-api/app/data/impact_campaigns.json"
cache = json.load(open(cache_path))
websites = json.load(open("/tmp/impact_websites.json"))

fixed = 0
for c in cache:
    cid = str(c.get("campaign_id", ""))
    ws = websites.get(cid)
    if not ws:
        continue
    try:
        domain = urlparse(ws if "://" in ws else "https://" + ws).netloc.lower().replace("www.", "")
    except Exception:
        continue
    if not domain:
        continue
    new_domains = [f"*{domain}*"]
    old = c.get("deeplink_domains", [])
    if old != new_domains:
        c["deeplink_domains"] = new_domains
        # also fix campaign_url if it was wrong
        c["campaign_url"] = ws
        fixed += 1

json.dump(cache, open(cache_path, "w"), indent=1)
print(f"patched domains on {fixed} entries; total {len(cache)}")
