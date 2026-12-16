import json, time
from playwright.sync_api import sync_playwright

OUT = "/tmp/impact_join_results.json"
CSRF = "eb6dd6ix3x"
with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://localhost:9227")
    page = [pg for ctx in browser.contexts for pg in ctx.pages if "app.impact.com" in pg.url][0]
    brands = json.load(open("/tmp/impact_brands.json"))
    results = json.load(open(OUT))
    done_names = {x["name"] for x in results if x.get("ok")}
    todo = [b for b in brands if b["name"] not in done_names]
    print(f"{len(done_names)} already done — {len(todo)} remaining", flush=True)

    BSIZE = 8
    for chunk_start in range(0, len(todo), BSIZE):
        chunk = todo[chunk_start:chunk_start+BSIZE]
        try:
            resps = page.evaluate("""async (args) => {
              const one = async (eid) => {
                try {
                  const res = await fetch('/secure/nositemesh/mediapartner/applyToPublicInsertionOrder.json', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json; charset=UTF-8', 'Accept': 'application/json', 'isajaxrequest': 'true', 'uitk_csrf': args.csrf},
                    credentials: 'include',
                    body: JSON.stringify({ecid: eid, marketplace: true, comment: ''})
                  });
                  const t = await res.text();
                  return {status: res.status, body: t.slice(0, 300)};
                } catch (e) { return {status: 0, body: String(e).slice(0, 200)}; }
              };
              return await Promise.all(args.eids.map(one));
            }""", {"eids": [b["eid"] for b in chunk], "csrf": CSRF})
        except Exception as e:
            print(f"chunk exc at {chunk_start}: {str(e)[:120]}", flush=True)
            break
        fails = 0
        for b, resp in zip(chunk, resps):
            accepted = '"status":"ACCEPTED"' in resp["body"] or "auto-approved" in resp["body"]
            already = "already" in resp["body"].lower() or resp["status"] in (409, 422)
            ok = accepted or already
            if not ok:
                fails += 1
            results.append({"name": b["name"], "status": resp["status"], "ok": ok, "accepted": accepted, "body": resp["body"][:150]})
        total_ok = sum(1 for x in results if x.get("ok"))
        print(f"[{chunk_start+len(chunk)}/{len(todo)}] batch done — total joined: {total_ok}" + (f" — {fails} FAILS in batch" if fails else ""), flush=True)
        if fails >= 6:
            for b, resp in zip(chunk, resps):
                if '"status":"ACCEPTED"' not in resp["body"] and "already" not in resp["body"].lower():
                    print(f"  FAIL sample {b['name'][:40]}: {resp['status']} {resp['body'][:120]}", flush=True)
                    break
            print("ABORT: heavy failures — session/token issue", flush=True)
            break
        json.dump(results, open(OUT, "w"), indent=1)
        time.sleep(1.2)
    json.dump(results, open(OUT, "w"), indent=1)
    oks = sum(1 for x in results if x.get("ok"))
    print(f"DONE: {oks}/{len(brands)} joined-or-already total", flush=True)
