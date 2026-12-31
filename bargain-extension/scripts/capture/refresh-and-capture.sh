#!/bin/bash
# 4PM quota-reset money-shot sequence — one command.
# 1. refreshes the lensdemo auth (access tokens live 1h)
# 2. runs capture4 (Best Buy AirPods money-shot, self-verifying)
set -e
cd "$(dirname "$0")"
RT=$(python3 -c "import json; print(json.load(open('/tmp/lens-auth.json'))['refreshToken'])")
curl -s -X POST -A "Mozilla/5.0" "https://api.bargainhuntrs.com/api/v1/auth/extension/refresh" -H "Content-Type: application/json" \
  -d "{\"token\":\"$RT\"}" -o /tmp/lens-refresh.json
python3 -c "
import json, sys
d = json.load(open('/tmp/lens-refresh.json'))
tok = d.get('accessToken','')
if not tok: print('REFRESH FAILED — re-register lensdemo or re-login'); sys.exit(1)
auth = json.load(open('/tmp/lens-auth.json'))
auth['accessToken'] = tok
if d.get('refreshToken'): auth['refreshToken'] = d['refreshToken']
json.dump(auth, open('/tmp/lens-auth.json','w'))
print('auth refreshed')"
node capture4.mjs
echo "money-shot at /tmp/lens-shot/shot-bestbuy-comps.png"
