#!/usr/bin/env bash
# Bounded readiness check: edge may briefly reset a connection during recreation.
set -euo pipefail
port="${1:-8080}"
for attempt in {1..30}; do
  if curl -fsS --max-time 3 "http://127.0.0.1:$port/api/health" && \
     curl -fsS --max-time 3 "http://127.0.0.1:$port/app.js" | grep -F 'const API_BASE = "/api"'; then
    exit 0
  fi
  sleep 1
done
echo "Edge did not become ready within bounded smoke window" >&2
exit 1
