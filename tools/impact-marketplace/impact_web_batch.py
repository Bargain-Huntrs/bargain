import json, time
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9227")
    page = [pg for ctx in browser.contexts for pg in ctx.pages if "app.impact.com" in pg.url][0]
    brands = [b for b in json.load(open("/tmp/impact_brands.json")) if b.get("eid")]
    out = {}
    BSIZE = 8
    for cs in range(0, len(brands), BSIZE):
        chunk = brands[cs:cs+BSIZE]
        try:
            resps = page.evaluate("""async (eids) => {
              const one = async (eid) => {
                try {
                  const res = await fetch('/secure/directory/campaignAjax2.ihtml?c=' + eid, {credentials: 'include', headers: {'Accept': 'application/json', 'isajaxrequest': 'true'}});
                  const d = await res.json();
                  return {website: (d.company && d.company.website) || '', status: res.status};
                } catch (e) { return {website: '', err: String(e).slice(0,80)}; }
              };
              return await Promise.all(eids.map(one));
            }""", [b["eid"] for b in chunk])
        except Exception as e:
            print(f"chunk exc {cs}: {str(e)[:100]}", flush=True)
            break
        for b, r in zip(chunk, resps):
            if r.get("website"):
                out[str(b["id"])] = r["website"]
        if (cs // BSIZE) % 8 == 0:
            print(f"[{cs+len(chunk)}/{len(brands)}] websites: {len(out)}", flush=True)
        time.sleep(0.9)
    json.dump(out, open("/tmp/impact_websites.json", "w"), indent=1)
    print("DONE", len(out), "of", len(brands), flush=True)
