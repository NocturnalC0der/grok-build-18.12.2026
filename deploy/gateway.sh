#!/usr/bin/env bash
# Deploy the toolbox to Roland's gateway VPS (Hetzner, Debian 13, Pangolin's Traefik). Run from the Mac, repo root:
#   deploy/gateway.sh up       copy code, create deploy/.env once, add the Traefik route, build + start, check health
#   deploy/gateway.sh status   container state, health, last log lines
#   deploy/gateway.sh logs     follow the container log
#   deploy/gateway.sh tab-token  print the ÖBB Chrome extension token (for its popup)
#   deploy/gateway.sh demo-password  print the web-app password for demo@toolbox.local
#   deploy/gateway.sh down     stop + remove container and data volume, remove the Traefik route (teardown)
#
# Traefik on gateway reads Pangolin's HTTP provider + one file provider (dynamic_config.yml), not Docker labels.
# The route block is fenced by "# toolbox-begin" / "# toolbox-end" so `down` removes exactly it.
# Tokens: generated ON the server the first time and printed once in YOUR terminal. Nothing secret is in git.
set -euo pipefail

HOST="${TOOLBOX_SSH_HOST:-gateway}"
REMOTE_DIR="${TOOLBOX_REMOTE_DIR:-toolbox}"                 # relative to the remote home
DOMAIN="${TOOLBOX_DOMAIN:-toolbox.rolandvan.com}"
ROUTA_DOMAIN="${ROUTA_DOMAIN:-routa.rolandvan.com}"
DYN="/opt/pangolin/config/traefik/dynamic_config.yml"
CMD="${1:-}"
cd "$(dirname "$0")/.."

# ---- SSH first: one shared connection for every step (rsync, ssh, compose), checked before anything runs
CTL="${TMPDIR:-/tmp}/toolbox-ssh-%r@%h:%p"
SSH_OPTS=(-o ControlMaster=auto -o ControlPath="$CTL" -o ControlPersist=10m -o ConnectTimeout=8 -o ServerAliveInterval=30)
ssh() { command ssh "${SSH_OPTS[@]}" "$@"; }
export RSYNC_RSH="ssh ${SSH_OPTS[*]}"
case "$CMD" in up|status|logs|down|tab-token|demo-password)
  echo "== 0 ssh $HOST"
  if ! ssh "$HOST" 'echo "   connected to $(hostname) as $(whoami)"; docker info >/dev/null 2>&1 || { echo "   docker not usable"; exit 3; }'; then
    echo "Cannot use $HOST over SSH. Is WireGuard on (gateway only accepts SSH from 10.66.0.x)? Try: ssh $HOST"
    exit 1
  fi
  trap 'command ssh -o ControlPath="$CTL" -O exit "$HOST" 2>/dev/null || true' EXIT
;; esac

compose() { ssh "$HOST" "cd $REMOTE_DIR && docker compose -f deploy/compose.yml --env-file deploy/.env $*"; }

health() {
  for i in $(seq 1 30); do
    if out=$(curl -fsS --max-time 5 "https://$DOMAIN/health" 2>/dev/null); then
      echo "health OK: $out"; return 0
    fi
    sleep 4
  done
  echo "health check FAILED for https://$DOMAIN/health"; return 1
}

case "$CMD" in
up)
  echo "== 1/5 copy code to $HOST:~/$REMOTE_DIR"
  rsync -az --delete \
    --exclude '.git' --exclude '.venv' --exclude '__pycache__' --exclude '.pytest_cache' \
    --exclude 'backend/data' --exclude 'deploy/.env' --exclude 'node_modules' --exclude '*.egg-info' \
    ./backend ./deploy "$HOST:$REMOTE_DIR/"
  ssh "$HOST" "mkdir -p $REMOTE_DIR/web/dist"
  if [ -d web/dist ]; then rsync -az --delete web/dist/ "$HOST:$REMOTE_DIR/web/dist/"; fi
  rsync -az --delete ./site "$HOST:$REMOTE_DIR/"

  echo "== 2/5 deploy/.env (created once, tokens printed once)"
  ssh "$HOST" "cd $REMOTE_DIR && if [ ! -f deploy/.env ]; then
      A=\$(openssl rand -hex 24); U=\$(openssl rand -hex 24)
      umask 077
      { echo TOOLBOX_PUBLIC_URL=https://$DOMAIN
        echo TOOLBOX_TOKENS=\$A:demo
        echo TOOLBOX_UI_TOKEN=\$U
        echo TOOLBOX_TICKET_TTL_S=600
        echo TOOLBOX_BROWSER=1
        echo TRAEFIK_NETWORK=pangolin
        echo TRAEFIK_CERTRESOLVER=letsencrypt; } > deploy/.env
      echo '   created deploy/.env on the server. Save these now (shown once):'
      echo \"   agent token (MCP, user demo): \$A\"
      echo \"   phone/API token:              \$U\"
    else echo '   deploy/.env exists, kept'; fi
    if ! grep -q '^TOOLBOX_MASTER_KEY=' deploy/.env; then
      echo TOOLBOX_MASTER_KEY=\$(openssl rand -base64 32 | tr '+/' '-_') >> deploy/.env
      echo '   added TOOLBOX_MASTER_KEY (vault encryption key, never printed)'
    fi
    if ! grep -q '^TOOLBOX_DEMO_PASSWORD=' deploy/.env; then
      echo TOOLBOX_DEMO_PASSWORD=\$(openssl rand -base64 12 | tr -d '+/=') >> deploy/.env
      echo '   added TOOLBOX_DEMO_PASSWORD for demo@toolbox.local (show it with: deploy/gateway.sh demo-password)'
    fi
    if ! grep -q '^TAB_TOKEN=' deploy/.env; then
      echo TAB_TOKEN=\$(openssl rand -hex 24) >> deploy/.env
      echo '   added TAB_TOKEN for the ÖBB Chrome extension (show it with: deploy/gateway.sh tab-token)'
    fi"

  echo "== 3/5 Traefik route for $DOMAIN"
  ssh "$HOST" "python3 - '$DYN' '$DOMAIN'" <<'PY'
import shutil, sys, time
path, domain = sys.argv[1], sys.argv[2]
text = open(path).read()
if "# toolbox-begin" in text:
    new = text.replace('url: "http://toolbox:8000"', 'url: "http://172.18.0.1:18000"')
    if new != text:
        shutil.copy2(path, f"{path}.bak-toolbox-{time.strftime('%Y%m%d-%H%M%S')}")
        open(path, "w").write(new); print("   route target moved to 172.18.0.1:18000 (isolated network)")
    else:
        print("   route already present, kept")
    sys.exit(0)
shutil.copy2(path, f"{path}.bak-toolbox-{time.strftime('%Y%m%d-%H%M%S')}")
router = f"""    # toolbox-begin router (hackathon 2026-12-18; remove with deploy/gateway.sh down)
    toolbox-router:
      rule: "Host(`{domain}`)"
      service: toolbox-service
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt
    # toolbox-end router
"""
service = """    # toolbox-begin service
    toolbox-service:
      loadBalancer:
        servers:
          - url: "http://172.18.0.1:18000"
    # toolbox-end service
"""
lines = text.splitlines(keepends=True)
out = []
for line in lines:
    out.append(line)
    if line.rstrip("\n") == "  routers:":
        out.append(router)
    elif line.rstrip("\n") == "  services:":
        out.append(service)
new = "".join(out)
if new.count("# toolbox-begin") != 2:
    sys.exit("   could not find '  routers:' and '  services:' in the file; nothing changed")
open(path, "w").write(new)
print("   route added (backup saved next to the file)")
PY

  echo "== 3b/5 Traefik route for $ROUTA_DOMAIN"
  ssh "$HOST" "python3 - '$DYN' '$ROUTA_DOMAIN'" <<'PY'
import shutil, sys, time
path, domain = sys.argv[1], sys.argv[2]
text = open(path).read()
if "# routa-begin" in text:
    print("   route already present, kept"); sys.exit(0)
shutil.copy2(path, f"{path}.bak-routa-{time.strftime('%Y%m%d-%H%M%S')}")
router = f"""    # routa-begin router (hackathon 2026-12-18; remove with deploy/gateway.sh down)
    routa-router:
      rule: "Host(`{domain}`)"
      service: routa-service
      entryPoints:
        - websecure
      tls:
        certResolver: letsencrypt
    # routa-end router
"""
service = """    # routa-begin service
    routa-service:
      loadBalancer:
        servers:
          - url: "http://172.18.0.1:18001"
    # routa-end service
"""
out = []
for line in text.splitlines(keepends=True):
    out.append(line)
    if line.rstrip("\n") == "  routers:":
        out.append(router)
    elif line.rstrip("\n") == "  services:":
        out.append(service)
new = "".join(out)
if new.count("# routa-begin") != 2:
    sys.exit("   could not find '  routers:' and '  services:' in the file; nothing changed")
open(path, "w").write(new)
print("   route added (backup saved next to the file)")
PY

  echo "== 4/5 build + start (first build downloads Python + Chromium, a few minutes)"
  compose up -d --build

  echo "== 5/5 health"
  health
  echo "MCP URL for agents: https://$DOMAIN/mcp   (header: Authorization: Bearer <agent token>)"
  ;;

status)
  compose ps
  curl -fsS --max-time 5 "https://$DOMAIN/health" && echo || echo "health: not reachable"
  compose logs --tail 20
  ;;

demo-password)
  # Prints the web-app password for demo@toolbox.local in YOUR terminal.
  ssh "$HOST" "grep '^TOOLBOX_DEMO_PASSWORD=' $REMOTE_DIR/deploy/.env | cut -d= -f2"
  ;;

tab-token)
  # Prints the Chrome extension's token in YOUR terminal (paste it into the extension popup with URL https://$DOMAIN).
  ssh "$HOST" "grep '^TAB_TOKEN=' $REMOTE_DIR/deploy/.env | cut -d= -f2"
  ;;

logs)
  compose logs -f --tail 50
  ;;

down)
  echo "== stop + remove container and data volume"
  compose down -v || true
  echo "== remove Traefik routes (toolbox + routa)"
  ssh "$HOST" "python3 - '$DYN'" <<'PY'
import re, shutil, sys, time
path = sys.argv[1]
text = open(path).read()
if "# toolbox-begin" not in text and "# routa-begin" not in text:
    print("   no toolbox / routa route found"); sys.exit(0)
shutil.copy2(path, f"{path}.bak-before-toolbox-down-{time.strftime('%Y%m%d-%H%M%S')}")
for tag in ("toolbox", "routa"):
    text = re.sub(rf"    # {tag}-begin.*?    # {tag}-end[^\n]*\n", "", text, flags=re.S)
open(path, "w").write(text)
print("   route removed")
PY
  echo "Code and deploy/.env stay in ~/$REMOTE_DIR on $HOST; remove with: ssh $HOST rm -rf $REMOTE_DIR"
  ;;

*)
  sed -n 2,8p "$0"; exit 1
  ;;
esac
