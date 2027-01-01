#!/bin/bash
# Quota-reset verification — run AFTER Jan 1 00:00 UTC (4PM PST Dec 31).
# Proves the two quota-gated happy paths in one pass:
#   1. marketplace price-check → publish → feed with priceVsMedianPct
#   2. leaves the snapshot warm for the Lens money-shot captures
# Uses the journey-test partner account (already approved).
set -e
API="https://api.bargainhuntrs.com/api/v1"
# tokens live ~1h — always re-login fresh (journey account creds are stable)
EMAIL=$(cat /tmp/jt-email.txt 2>/dev/null)
curl -s -X POST "$API/auth/login" -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"JourneyTest99!\"}" -o /tmp/qr-login.json
TOKEN=$(python3 -c "import json; print(json.load(open('/tmp/qr-login.json')).get('accessToken',''))" 2>/dev/null)
if [ -z "$TOKEN" ]; then echo "login failed — check journey account"; exit 1; fi

echo "=== 1. create fresh test item ==="
curl -s -X POST "$API/marketplace/items" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"galaxy star projector bluetooth speaker night light","condition":"like_new","price":22.99,"category":"electronics","inventory_type":"one_of_one","quantity":1}' \
  -o /tmp/qr-item.json -w "create: %{http_code}\n"
IID=$(python3 -c "import json; d=json.load(open('/tmp/qr-item.json')); print((d.get('item') or {}).get('id',''))")
echo "item: $IID"

echo "=== 2. attach photo ==="
curl -s -X POST "$API/marketplace/items/$IID/photos" -H "Authorization: Bearer $TOKEN" -F "file=@/tmp/jt-photo.png" -o /dev/null -w "photo: %{http_code}\n"

echo "=== 3. PRICE-CHECK HAPPY PATH (the quota-gated proof) ==="
curl -s -X POST "$API/marketplace/items/$IID/price-check" -H "Authorization: Bearer $TOKEN" \
  -o /tmp/qr-price.json -w "price-check: %{http_code}\n"
python3 -c "
import json
d = json.load(open('/tmp/qr-price.json'))
comps = ((d.get('item') or {}).get('comps') or {})
print(f\"  oracle: median={comps.get('median')} p25={comps.get('p25')} p75={comps.get('p75')} count={comps.get('count')}\")
print('  HAPPY PATH PROVEN' if comps.get('median') else '  STILL EMPTY — check quota upstream')"

echo "=== 3b. accept partner agreement (idempotent — required since the funnel fix) ==="
curl -s -X POST "$API/marketplace/partner/accept-agreement" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{}' -o /dev/null -w "agreement: %{http_code}\n"

echo "=== 4. publish ==="
curl -s -X POST "$API/marketplace/items/$IID/publish" -H "Authorization: Bearer $TOKEN" \
  -o /tmp/qr-pub.json -w "publish: %{http_code}\n"
head -c 200 /tmp/qr-pub.json; echo

echo "=== 5. feed verification ==="
curl -s "$API/marketplace/items?limit=5" | python3 -c "
import json, sys
items = json.load(sys.stdin).get('items', [])
for it in items:
    print(f\"  {it['title'][:40]:42} \${it.get('price')} vsMedian={it.get('priceVsMedianPct')}%\")
print('  FEED LIVE WITH ORACLE DATA' if any(i.get('priceVsMedianPct') is not None for i in items) else '  feed empty or oracle missing')"

echo "=== 6. cleanup test item (keep cache warm) ==="
echo "item id for manual cleanup if desired: $IID"
echo "NOTE: the comps snapshot for 'galaxy star projector' is now WARM — the Lens money-shot capture reuses it at zero quota cost"
