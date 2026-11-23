#!/usr/bin/env bash
# Continuous traffic generator. Run this in a spare terminal during the demo
# so the Grafana graphs are alive instead of flat.
#
#   ./scripts/loadgen.sh [BASE_URL] [ERROR_PERCENT]
#
# ERROR_PERCENT controls how often it requests a short code that does not
# exist -- that is what makes the 404 line visible on the dashboard.

set -euo pipefail

BASE="${1:-http://localhost:8000}"
ERROR_PCT="${2:-10}"

echo "Seeding a URL at ${BASE} ..."
CODE=$(curl -fsS -X POST "${BASE}/shorten" \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com/demo"}' | python -c 'import json,sys; print(json.load(sys.stdin)["code"])')

echo "Short code: ${CODE}"
echo "Generating load (${ERROR_PCT}% errors). Ctrl-C to stop."

while true; do
  if (( RANDOM % 100 < ERROR_PCT )); then
    curl -s -o /dev/null "${BASE}/nosuch"          # 404
  else
    curl -s -o /dev/null "${BASE}/${CODE}"         # 302
  fi
  curl -s -o /dev/null "${BASE}/health"
  sleep 0.2
done
