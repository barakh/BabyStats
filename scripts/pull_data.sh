#!/usr/bin/env bash
# Pull the LIVE Baby Snow Tracker data from the Pi to this laptop.
#
# Runs FROM the laptop. It copies the Pi's data/ directory over SSH into the
# local data/ dir (or into a timestamped folder with --backup), so local tools
# like generate_dashboard.py can analyse the real production data.
#
# Modes:
#   (default)  Pull Pi:data/ -> local DATA_DIR (rsync, or tar-over-SSH fallback).
#   --backup   Pull into BACKUP_DIR/pi-data-<stamp>/ instead of DATA_DIR.
#   --dry-run  Connect to the Pi and preview what WOULD change, without copying.
#   -h/--help  Show this help.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./scripts/pull_data.sh [--backup | --dry-run]   (config via env vars)

Environment:
  PI_HOST     Pi SSH target as <user>@<host|ip>        (default: burek@burekpi)
  PI_APP_DIR  absolute app dir on the Pi               (default: /home/<user>/Dev/BabyStats)
  DATA_DIR    local destination dir for pulled data     (default: <repo>/data)
  BACKUP_DIR  destination for --backup pulls            (default: <repo>/backups)

Modes:
  (default)  Pull the Pi's data/ dir into DATA_DIR (an exact copy of live data).
  --backup   Pull into BACKUP_DIR/pi-data-<stamp>/ instead of overwriting DATA_DIR.
  --dry-run  Connect to the Pi and preview what WOULD change, without copying.
  -h, --help Show this help.
EOF
}

MODE="pull"
for arg in "$@"; do
  case "$arg" in
    --backup)  MODE="backup" ;;
    --dry-run) MODE="dry-run" ;;
    -h|--help) usage; exit 0 ;;
    *)         usage; exit 1 ;;
  esac
done

# ---------- Configuration (override via environment) ----------
PI_HOST="${PI_HOST:-burek@burekpi}"     # format: <user>@<host|ip>
PI_USER="${PI_HOST%%@*}"
PI_APP_DIR="${PI_APP_DIR:-/home/${PI_USER}/Dev/BabyStats}"
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR="${DATA_DIR:-$SRC_DIR/data}"
BACKUP_DIR="${BACKUP_DIR:-$SRC_DIR/backups}"

PI_DATA_DIR="${PI_APP_DIR}/data"

if [ "${PI_USER}" = "${PI_HOST}" ]; then
  echo "ERROR: PI_HOST must be '<user>@<host>', e.g. PI_HOST=pi@192.168.1.50" >&2
  exit 1
fi

# ---------- --dry-run / real pull both need the Pi ----------
echo "== Baby Snow Tracker pull: Pi -> laptop (over SSH, no git) =="
echo "  Mode:    ${MODE}"
echo "  Pi:      ${PI_HOST}:${PI_DATA_DIR}"
echo "  Local:   ${DATA_DIR}"

echo "[1/3] Checking the Pi data dir exists ..."
ssh "${PI_HOST}" "test -d '${PI_DATA_DIR}'" \
  || { echo "ERROR: data dir not found on the Pi: ${PI_DATA_DIR}" >&2; exit 1; }

# ---------- 2. Pull (or preview) the data ----------
DEST_DIR="${DATA_DIR}"
if [ "$MODE" = "backup" ]; then
  STAMP="$(date +%Y%m%d-%H%M%S)"
  DEST_DIR="${BACKUP_DIR}/pi-data-${STAMP}"
fi

echo "[2/3] Pulling data -> ${DEST_DIR} ..."
mkdir -p "${DEST_DIR}"

if command -v rsync >/dev/null 2>&1 && ssh "${PI_HOST}" 'command -v rsync >/dev/null 2>&1'; then
  if [ "$MODE" = "dry-run" ]; then
    echo "  DRY RUN — showing what WOULD change (no copy):"
    rsync -az -n -e ssh "${PI_HOST}:${PI_DATA_DIR}/" "${DATA_DIR}/"
    echo ""
    echo "Dry run complete. Nothing was copied."
    exit 0
  fi
  echo "  using rsync"
  rsync -az -e ssh "${PI_HOST}:${PI_DATA_DIR}/" "${DEST_DIR}/"
else
  echo "  using tar-over-SSH (rsync not installed on both ends)"
  if [ "$MODE" = "dry-run" ]; then
    echo "  DRY RUN — rsync unavailable, listing remote files instead:"
    ssh "${PI_HOST}" "cd '${PI_DATA_DIR}' && ls -la"
    echo ""
    echo "Dry run complete. Nothing was copied."
    exit 0
  fi
  ssh "${PI_HOST}" "tar -C '${PI_DATA_DIR}' -cf - ." | tar -C "${DEST_DIR}" -xf -
fi

# ---------- 3. Summary ----------
echo "[3/3] Done."
FILES_PULLED="$(find "${DEST_DIR}" -type f | wc -l)"
echo "  ${FILES_PULLED} files in ${DEST_DIR}"
if [ "$MODE" = "backup" ]; then
  echo "  Backed up into a timestamped folder; your local data/ was left untouched."
else
  echo "  Local data/ is now a copy of the Pi's live data."
fi