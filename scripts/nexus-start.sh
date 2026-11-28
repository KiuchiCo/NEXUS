#!/bin/bash
# Runs NEXUS as one local app on http://localhost:8000: database + backend serving the built frontend.
# Used by the login item (scripts/com.nexus.app.plist) and safe to run by hand.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin"
cd "$(dirname "$0")/.."

# After login Docker Desktop needs a moment; wait up to 3 minutes for it.
for _ in $(seq 1 90); do docker info >/dev/null 2>&1 && break; sleep 2; done
docker compose up -d db
until docker compose exec -T db pg_isready -U nexus >/dev/null 2>&1; do sleep 1; done

(cd backend && .venv/bin/alembic upgrade head)

# Rebuild the interface only when its source changed since the last build.
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src frontend/public frontend/index.html -newer frontend/dist/index.html -print -quit)" ]; then
  (cd frontend && npm run build)
fi

cd backend && exec .venv/bin/uvicorn nexus.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 3
