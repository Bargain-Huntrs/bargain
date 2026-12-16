import json
from urllib.parse import urlparse

cache_path = "/home/opc/apps/Bargain/bargain-api/app/data/impact_campaigns.json"
cache = json.load(open(cache_path))
links = json.load(open("/tmp/impact_links.json"))
api_camps = json.load(open("/tmp/impact_api_campaigns.json"))
api_by_id = {c["campaign_id"]: c for c in api_camps}
# also index a second copy keyed without leading zeros etc
existing_ids = {str(c.get("campaign_id")): c for c in cache}

added = updated = skipped = 0
for l in links:
    if not l.get("ok"):
        skipped += 1
        continue
    cid = str(l["campaign_id"])
    api = api_by_id.get(cid, {})
    adv_url = api.get("url", "")
    domain = ""
    try:
        domain = urlparse(adv_url).netloc.lower().replace("www.", "")
    except Exception:
        pass
    domains = [f"*{domain}*"] if domain else []
    entry = {
        "campaign_id": cid,
        "campaign_name": api.get("name") or l["campaign_name"],
        "advertiser": api.get("advertiser") or l["campaign_name"],
        "campaign_url": adv_url,
        "tracking_link": l["tracking_link"],
        "deeplinking": "true" if l.get("allows_deeplinking") else "false",
        "deeplink_domains": domains,
    }
    if cid in existing_ids:
        # keep existing domains if richer, update link
        ex = existing_ids[cid]
        if ex.get("deeplink_domains") and len(ex["deeplink_domains"]) >= len(domains):
            entry["deeplink_domains"] = ex["deeplink_domains"]
        cache[cache.index(existing_ids[cid])] = {**ex, **entry}
        updated += 1
    else:
        cache.append(entry)
        existing_ids[cid] = entry
        added += 1

json.dump(cache, open(cache_path, "w"), indent=1)
print(f"added={added} updated={updated} skipped-no-link={skipped} total-cache={len(cache)}")
