#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || python3 scripts/init-env.py
tag="${1:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"
[[ "$tag" =~ ^[a-zA-Z0-9_.-]+$ ]] || exit 2
old="$(cat data/current-tag 2>/dev/null || true)"
mkdir -p data
export APP_TAG="$tag"
docker compose config --quiet
docker compose build api worker monitor
docker compose up -d --wait
docker compose up -d --no-deps --force-recreate edge
port="$(grep '^EDGE_PORT=' .env | cut -d= -f2)"; port="${port:-8080}"
if ! curl --retry 5 --retry-connrefused --fail --silent --show-error "http://127.0.0.1:$port/api/health" || ! curl --fail --silent "http://127.0.0.1:$port/app.js" | grep -F 'const API_BASE = "/api"'; then
  echo "Smoke failed. Run scripts/rollback.sh $old (if previous tag exists)." >&2
  exit 1
fi
printf '%s\n' "$old" >data/previous-tag
printf '%s\n' "$tag" >data/current-tag
echo "Deployment smoke check passed: $tag"
