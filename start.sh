#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PYTHON="$ROOT_DIR/backend/.venv/bin/python"

if [[ ! -x "$BACKEND_PYTHON" ]] ||
    ! "$BACKEND_PYTHON" -c 'import uvicorn' >/dev/null 2>&1; then
  echo "Install the Python dependencies using the setup commands in README.md." >&2
  exit 1
fi
if ! command -v npm >/dev/null || [[ ! -x "$ROOT_DIR/frontend/node_modules/.bin/vite" ]]; then
  echo "Install Node.js, then run npm --prefix frontend ci." >&2
  exit 1
fi

(
  cd "$ROOT_DIR/backend"
  exec "$BACKEND_PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) &
BACKEND_PID=$!
trap 'kill "$BACKEND_PID" 2>/dev/null || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

for ((attempt = 0; attempt < 60; attempt++)); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "The invoice API exited during startup." >&2
    exit 1
  fi
  if curl -fsS --max-time 1 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    npm --prefix "$ROOT_DIR/frontend" run dev -- --host 127.0.0.1 --strictPort
    exit
  fi
  sleep 0.5
done

echo "The invoice API did not become ready. See the server log above." >&2
exit 1
