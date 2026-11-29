#!/bin/bash
# Runs NEXUS: database + backend, and either the built interface on http://localhost:8000 or, with NEXUS_LIVE=1,
# the live-reloading interface on http://localhost:5173.
# Used by the login item (scripts/com.nexus.app.plist) and safe to run by hand.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin"
cd "$(dirname "$0")/.."

# After login Docker Desktop needs a moment; wait up to 3 minutes for it.
for _ in $(seq 1 90); do docker info >/dev/null 2>&1 && break; sleep 2; done
docker compose up -d db
until docker compose exec -T db pg_isready -U nexus >/dev/null 2>&1; do sleep 1; done

(cd backend && .venv/bin/alembic upgrade head)

# Live mode (NEXUS_LIVE=1, set by the login item): open http://localhost:5173. Interface edits appear in open
# pages instantly (Vite hot reload) and backend edits reload the API; nothing needs a restart.
if [ "${NEXUS_LIVE:-0}" = "1" ]; then
  (cd backend && .venv/bin/uvicorn nexus.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir nexus --timeout-graceful-shutdown 3) &
  # The phone (via Tailscale) uses the built app on :8000; keep that build current too.
  (cd frontend && npm run build -- --watch --logLevel warn) &
  cd frontend && exec npm run dev -- --port 5173 --strictPort
fi

# Rebuild the interface only when its source changed since the last build.
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src frontend/public frontend/index.html -newer frontend/dist/index.html -print -quit)" ]; then
  (cd frontend && npm run build)
fi

cd backend && exec .venv/bin/uvicorn nexus.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 3
