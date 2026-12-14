#!/usr/bin/env bash
set -euo pipefail

: "${CLOUD_DEMO_DATABASE_URL:?Set the separate cloud demo PostgreSQL URL}"
: "${FRONTEND_ORIGIN:=${RENDER_EXTERNAL_URL:-}}"
: "${FRONTEND_ORIGIN:?Set the public demo origin}"
export FRONTEND_ORIGIN

: "${GOOGLE_REDIRECT_URI:=${FRONTEND_ORIGIN%/}/api/v1/auth/google/callback}"
export GOOGLE_REDIRECT_URI

alembic upgrade head
python -m app.ingestion.load seed --preserve-operator-edits
python -m app.retrieval.index chunks
python -m app.retrieval.index embed

uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log &
api=$!
PORT=3000 HOSTNAME=127.0.0.1 node /app/web/server.js &
web=$!
caddy run --config /app/deploy/public-demo.Caddyfile --adapter caddyfile &
gateway=$!

trap 'kill "$api" "$web" "$gateway" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
wait -n "$api" "$web" "$gateway"
