#!/usr/bin/env bash
# Proof of zero-downtime deploys.
#
# Run this against the service, then trigger a rollout in another terminal.
# It counts every request and prints a running failure total. If the Helm
# rolling-update settings and readiness probe are correct, failures stay at 0.
#
#   ./scripts/zero-downtime-check.sh http://localhost:8080

set -uo pipefail

BASE="${1:-http://localhost:8080}"
total=0
failed=0

trap 'echo; echo "Requests: ${total}  Failed: ${failed}"; exit 0' INT

echo "Polling ${BASE}/health -- trigger your rollout now. Ctrl-C to stop."
while true; do
  total=$((total + 1))
  if ! curl -fsS --max-time 2 "${BASE}/health" > /dev/null 2>&1; then
    failed=$((failed + 1))
  fi
  printf "\rRequests: %-6d Failed: %-6d" "${total}" "${failed}"
  sleep 0.1
done
