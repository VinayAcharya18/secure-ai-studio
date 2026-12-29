#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tag="${1:-$(cat data/previous-tag 2>/dev/null || true)}"
[[ "$tag" =~ ^[a-zA-Z0-9_.-]+$ ]] || { echo "Provide an existing known good image tag"; exit 2; }
docker image inspect "secure-ai-studio:$tag" >/dev/null
APP_TAG="$tag" docker compose up -d --no-build --wait api worker monitor edge
APP_TAG="$tag" docker compose up -d --no-deps --force-recreate edge
port="$(grep '^EDGE_PORT=' .env | cut -d= -f2)";port="${port:-8080}"
curl --retry 5 --retry-connrefused --fail --silent --show-error "http://127.0.0.1:$port/api/health"
curl --fail --silent "http://127.0.0.1:$port/app.js" | grep -F 'const API_BASE = "/api"'
printf '%s\n' "$tag" >data/current-tag
echo "Rollback smoke check passed. DB volumes retained."
