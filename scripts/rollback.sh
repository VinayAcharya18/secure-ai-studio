#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tag="${1:-$(cat data/previous-tag 2>/dev/null || true)}"
[[ "$tag" =~ ^[a-zA-Z0-9_.-]+$ ]] || { echo "Provide an existing known good image tag"; exit 2; }
docker image inspect "secure-ai-studio:$tag" >/dev/null
APP_TAG="$tag" docker compose up -d --no-build --wait api worker monitor edge
APP_TAG="$tag" docker compose up -d --no-deps --force-recreate edge
port="$(grep '^EDGE_PORT=' .env | cut -d= -f2)";port="${port:-8080}"
bash scripts/check-edge.sh "$port"
printf '%s\n' "$tag" >data/current-tag
echo "Rollback smoke check passed. DB volumes retained."
