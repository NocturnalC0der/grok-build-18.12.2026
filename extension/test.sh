#!/usr/bin/env bash
# Live test (Mac/Linux): asks the toolbox for trains; the job runs in THIS laptop's Chrome extension.
# Needs an AGENT token (web app → Agents → Create agent token). Typed at the prompt, never saved.
set -euo pipefail
URL="${TOOLBOX_URL:-https://toolbox.rolandvan.com}"
read -r -s -p "Agent token: " AT; echo
curl -s --max-time 60 -X POST "$URL/agent/tools/oebb_search_connections" \
  -H "Authorization: Bearer $AT" -H 'content-type: application/json' \
  -d '{"from":"Wien Hbf","to":"Salzburg Hbf","datetime":"'"$(date -v+1d +%Y-%m-%d 2>/dev/null || date -d tomorrow +%Y-%m-%d)"'T09:00"}' \
  | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r.get("status"), "|", r.get("say"))'
