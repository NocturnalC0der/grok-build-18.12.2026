#!/bin/sh
# On the server, inside a checkout of this repo:
#   bash deploy/deploy.sh        pull, build, start, print /health
#   bash deploy/deploy.sh down   stop and remove the container and its volume
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

if [ ! -f deploy/.env ]; then
  echo "deploy/.env is missing. Copy deploy/.env.example and fill the placeholders." >&2
  exit 1
fi

if [ "${1:-}" = "down" ]; then
  docker compose --env-file deploy/.env -f deploy/compose.yml down -v
  echo "Stopped. Container and volume toolbox-data are removed."
  exit 0
fi

if [ -n "${1:-}" ]; then
  echo "usage: bash deploy/deploy.sh [down]" >&2
  exit 2
fi

# BuildKit reads backend/.dockerignore. Older engines only read a root file.
if [ ! -f .dockerignore ]; then
  cp backend/.dockerignore .dockerignore
fi

git pull --ff-only
docker compose --env-file deploy/.env -f deploy/compose.yml up -d --build

ok=0
i=0
while [ "$i" -lt 30 ]; do
  if docker compose --env-file deploy/.env -f deploy/compose.yml exec -T toolbox \
    python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read().decode())"; then
    ok=1
    break
  fi
  i=$((i + 1))
  sleep 2
done

docker compose --env-file deploy/.env -f deploy/compose.yml ps
if [ "$ok" -ne 1 ]; then
  echo "health check failed" >&2
  docker compose --env-file deploy/.env -f deploy/compose.yml logs --tail 40 toolbox
  exit 1
fi
