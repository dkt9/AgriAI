#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Starting AgriAI backend on http://127.0.0.1:8000 ..."
(
  cd "$ROOT_DIR/backend"
  "$ROOT_DIR/backend/.venv/bin/python" -m alembic upgrade head
  exec "$ROOT_DIR/backend/.venv/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
) &
BACKEND_PID=$!

cleanup() {
  echo "Stopping AgriAI servers..."
  kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting AgriAI frontend on http://127.0.0.1:5173 ..."
export PATH="$HOME/.local/share/mise/shims:$PATH"
cd "$ROOT_DIR/frontend"
npm run dev -- --host 127.0.0.1 --port 5173
