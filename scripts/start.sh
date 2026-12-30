#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "==> Starting SmartMushroom-Ethiopia (SCBM-PMS)..."

if [ ! -d "$FRONTEND_DIR/dist" ]; then
  echo "==> Building React frontend bundle..."
  (cd "$FRONTEND_DIR" && npm run build)
fi

if [ ! -x "$BACKEND_DIR/.venv/bin/uvicorn" ]; then
  echo "==> Backend venv missing; creating..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$BACKEND_DIR/.venv/bin/pip" install -r "$BACKEND_DIR/requirements.txt"
fi

PORT="${PORT:-8000}"
echo "==> Serving API + Web Dashboard at http://127.0.0.1:${PORT}"
echo "==> Interactive API Docs at        http://127.0.0.1:${PORT}/docs"
exec "$BACKEND_DIR/.venv/bin/uvicorn" app.main:app --app-dir "$BACKEND_DIR" --host 0.0.0.0 --port "$PORT"

