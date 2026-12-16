import json, time
from playwright.sync_api import sync_playwright

OUT = "/tmp/impact_links.json"
CSRF = "eb6dd6ix3x"
with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9227")
    page = [pg for ctx in browser.contexts for pg in ctx.pages if "app.impact.com" in pg.url][0]
    brands = json.load(open("/tmp/impact_brands.json"))
    brands = [b for b in brands if b.get("id")]
    print(f"harvesting links for {len(brands)} brands", flush=True)
    links = []
    BSIZE = 8
    for cs in range(0, len(brands), BSIZE):
        chunk = brands[cs:cs+BSIZE]
        try:
            resps = page.evaluate("""async (ids) => {
              const one = async (cid) => {
                try {
                  const res = await fetch('/secure/nositemesh/publisher/link/shortLink.json?cid=' + cid, {credentials: 'include', headers: {'Accept': 'application/json', 'isajaxrequest': 'true'}});
                  const t = await res.text();
                  return {status: res.status, body: t.slice(0, 600)};
                } catch (e) { return {status: 0, body: String(e).slice(0, 150)}; }
              };
              return await Promise.all(ids.map(one));
            }""", [b["id"] for b in chunk])
        except Exception as e:
            print(f"chunk exc at {cs}: {str(e)[:120]}", flush=True)
            break
        for b, resp in zip(chunk, resps):
            entry = {"campaign_id": str(b["id"]), "campaign_name": b["name"], "ok": False}
            try:
                if resp["status"] == 200:
                    d = json.loads(resp["body"])
                    tu = d.get("trackingUrl", "")
                    if tu:
                        entry.update({"ok": True, "tracking_link": tu, "allows_deeplinking": bool(d.get("allowsDeepLinking"))})
                    else:
                        entry["err"] = "no trackingUrl"
                else:
                    entry["err"] = f"http {resp['status']}"
            except Exception as e:
                entry["err"] = str(e)[:100]
            links.append(entry)
        oks = sum(1 for x in links if x["ok"])
        print(f"[{cs+len(chunk)}/{len(brands)}] links so far: {oks}", flush=True)
        json.dump(links, open(OUT, "w"), indent=1)
        time.sleep(1.0)
    json.dump(links, open(OUT, "w"), indent=1)
    oks = sum(1 for x in links if x["ok"])
    dl = sum(1 for x in links if x.get("allows_deeplinking"))
    print(f"DONE: {oks}/{len(brands)} links, {dl} deeplink-enabled", flush=True)
