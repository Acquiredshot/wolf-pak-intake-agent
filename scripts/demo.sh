#!/usr/bin/env bash
# One-command local demo. No API key required.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p data

export DATABASE_PATH="${DATABASE_PATH:-$ROOT/data/intake.db}"
export LLM_PROVIDER="${LLM_PROVIDER:-fallback}"

if [[ ! -x "$ROOT/.venv/bin/uvicorn" ]]; then
  echo "Missing the Python environment. Run: make install" >&2
  exit 1
fi
if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  echo "Missing frontend dependencies. Run: make install-web" >&2
  exit 1
fi

"$ROOT/.venv/bin/uvicorn" app.main:app --app-dir "$ROOT/backend" --host 127.0.0.1 --port 8000 &
API_PID=$!
(cd "$ROOT/frontend" && npm run dev) &
WEB_PID=$!

cleanup() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
  wait "$API_PID" "$WEB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for _ in 1 2 3 4 5 6 7 8 9 10; do
  if curl -sf http://127.0.0.1:8000/api/health >/dev/null; then
    break
  fi
  sleep 0.4
done

echo ""
echo "Wolf-Pak Intake Agent"
echo "  App   http://127.0.0.1:5173"
echo "  API   http://127.0.0.1:8000/docs"
echo "  Agent ${LLM_PROVIDER}"
echo ""
echo "Stop with Ctrl+C."
echo ""

wait
