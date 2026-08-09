#!/usr/bin/env bash
# Deploy the CURRENT state of this laptop to the Raspberry Pi ("prod").
#
# Runs FROM the laptop. It directly syncs the working tree to the Pi over SSH
# (rsync, or a tar-over-SSH pipe as a fallback) and then restarts the service there.
# NO git is required on the Pi.
#
# Whatever is currently on this laptop becomes what runs on the Pi.
#
# Modes:
#   (default)  Sync the laptop to the Pi and restart the service.
#   --list     Print the files that WOULD be synced (local only, no SSH). Exit.
#   --dry-run  Connect to the Pi and preview what WOULD change, without transferring
#              or restarting. (Requires a reachable Pi.)
#   -h/--help  Show this help.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./scripts/deploy_laptop.sh [--list | --dry-run]   (config via env vars)

Environment:
  PI_HOST     Pi SSH target as <user>@<host|ip>   (default: burek@burekpi)
  PI_APP_DIR  absolute app dir on the Pi          (default: /home/<user>/Dev/BabyStats)
  PORT        web UI port                         (default: 8000)

Modes:
  (default)  Sync the laptop to the Pi and restart the service.
  --list     Print the files that WOULD be synced (local only, no SSH). Exit.
  --dry-run  Connect to the Pi and preview what WOULD change, without transferring.
  -h, --help Show this help.
EOF
}

MODE="deploy"
for arg in "$@"; do
  case "$arg" in
    --list)    MODE="list" ;;
    --dry-run) MODE="dry-run" ;;
    -h|--help) usage; exit 0 ;;
    *)         usage; exit 1 ;;
  esac
done

# ---------- Configuration (override via environment) ----------
PI_HOST="${PI_HOST:-burek@burekpi}"     # format: <user>@<host|ip>
PI_USER="${PI_HOST%%@*}"
PI_APP_DIR="${PI_APP_DIR:-/home/${PI_USER}/Dev/BabyStats}"
PORT="${PORT:-8000}"
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Files synced to the Pi are the working tree minus these (never touch data etc.)
EXCLUDES=(--exclude='.git' --exclude='node_modules' --exclude='data'
          --exclude='backups' --exclude='__pycache__' --exclude='*.pyc'
          --exclude='baby_status_analysis.html')

# Exact set of files/entries the real deploy would transfer.
list_files() {
  tar -C "${SRC_DIR}" "${EXCLUDES[@]}" -cf - . 2>/dev/null \
    | tar -tf - | sed 's#^\./##' | grep -v '^$' | sort
}

# ---------- --list: local manifest, no SSH ----------
if [ "$MODE" = "list" ]; then
  echo "== Files that the deploy would sync to the Pi =="
  list_files
  echo ""
  echo "Total: $(list_files | grep -cv '/$') entries (directories marked with trailing '/')"
  echo "(--list is local only; nothing connected to or changed on the Pi.)"
  exit 0
fi

# ---------- Deploy / dry-run both need the Pi ----------
if [ "${PI_USER}" = "${PI_HOST}" ]; then
  echo "ERROR: PI_HOST must be '<user>@<host>', e.g. PI_HOST=pi@192.168.1.50" >&2
  exit 1
fi

echo "== Baby Snow Tracker deploy: laptop -> Pi (no git) =="
echo "  Mode:    ${MODE}"
echo "  Source:  ${SRC_DIR}"
echo "  Pi:      ${PI_HOST}:${PI_APP_DIR}"
echo "  Port:    ${PORT}"

echo "[1/3] Ensuring target dir exists ..."
ssh "${PI_HOST}" "mkdir -p '${PI_APP_DIR}'"

# ---------- 2. Sync (or preview) the code ----------
echo "[2/3] Syncing code to Pi ..."

if command -v rsync >/dev/null 2>&1 && ssh "${PI_HOST}" 'command -v rsync >/dev/null 2>&1'; then
  if [ "$MODE" = "dry-run" ]; then
    echo "  DRY RUN — showing what would change (no transfer):"
    rsync -az --delete -n "${EXCLUDES[@]}" -e ssh "${SRC_DIR}/" "${PI_HOST}:${PI_APP_DIR}/"
    echo ""
    echo "Dry run complete. Nothing was transferred and the service was NOT restarted."
    exit 0
  fi
  echo "  using rsync"
  rsync -az --delete "${EXCLUDES[@]}" -e ssh "${SRC_DIR}/" "${PI_HOST}:${PI_APP_DIR}/"
else
  echo "  using tar-over-SSH (rsync not installed on both ends)"
  if [ "$MODE" = "dry-run" ]; then
    echo "  DRY RUN — rsync unavailable, falling back to local file manifest:"
    list_files
    echo ""
    echo "Dry run complete. Nothing was transferred and the service was NOT restarted."
    exit 0
  fi
  tar -C "${SRC_DIR}" "${EXCLUDES[@]}" -cf - . \
    | ssh "${PI_HOST}" "tar -C '${PI_APP_DIR}' -xf -"
fi

# ---------- 3. Apply on the Pi (configure + restart the service) ----------
echo "[3/3] Configuring & restarting service on Pi ..."
ssh "${PI_HOST}" "PORT='${PORT}' APP_DIR='${PI_APP_DIR}' bash -lc 'cd \"\${APP_DIR}\" && bash scripts/deploy.sh'"

# ---------- Health check from the laptop ----------
PI_IP="${PI_HOST#*@}"
echo -n "Health check http://${PI_IP}:${PORT}/ ... "
for _ in $(seq 1 20); do
  if curl -fsS "http://${PI_IP}:${PORT}/" >/dev/null 2>&1; then
    echo "OK"
    break
  fi
  sleep 0.5
done

cat <<EOF

Deploy complete.
  Prod is live at:  http://${PI_IP}:${PORT}/
  (Will start on boot once 'sudo loginctl enable-linger ${PI_USER}' has been run once.)
EOF
