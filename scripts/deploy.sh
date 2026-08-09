#!/usr/bin/env bash
# Apply & (re)start the Baby Snow Tracker service on the Pi.
#
# This runs ON the Pi. The code is synced here directly from the laptop by
# scripts/deploy_laptop.sh (which uses rsync/tar over SSH — NO git is required).
# This script only configures the systemd unit and restarts the service.
#
# Idempotent. Run as your normal user (no sudo, except enabling linger once).
set -euo pipefail

APP_DIR="${APP_DIR:-$HOME/Dev/BabyStats}"
DATA_DIR="${DATA_DIR:-$APP_DIR/data}"
SERVICE_NAME="${SERVICE_NAME:-babystats}"
PORT="${PORT:-8000}"
PYTHON="$(command -v python3)"
SERVICE_UNIT="${HOME}/.config/systemd/user/${SERVICE_NAME}.service"

echo "== Baby Snow Tracker (apply on Pi) =="
echo "  App dir:  ${APP_DIR}"
echo "  Data dir: ${DATA_DIR}"
echo "  Port:     ${PORT}"
echo "  Unit:     ${SERVICE_UNIT}"

if [ ! -f "$APP_DIR/deploy/babystats.service" ]; then
  echo "ERROR: ${APP_DIR}/deploy/babystats.service not found." >&2
  echo "       Run scripts/deploy_laptop.sh from the laptop first (it syncs the code)." >&2
  exit 1
fi

mkdir -p "$DATA_DIR" "$(dirname "$SERVICE_UNIT")"

echo "[1/3] Rendering systemd unit from repo template ..."
"$PYTHON" - "$APP_DIR" "$DATA_DIR" "$PORT" "$PYTHON" "$SERVICE_UNIT" <<'PYEOF'
import sys
app_dir, data_dir, port, python, unit_path = sys.argv[1:]
template = open(f"{app_dir}/deploy/babystats.service", encoding="utf-8").read()
unit = (template
        .replace('__APP_DIR__', app_dir)
        .replace('__DATA_DIR__', data_dir)
        .replace('__PORT__', port)
        .replace('__PYTHON__', python))
open(unit_path, "w", encoding="utf-8").write(unit)
PYEOF

echo "[2/3] (Re)starting ${SERVICE_NAME} ..."
systemctl --user daemon-reload
systemctl --user enable "${SERVICE_NAME}" >/dev/null 2>&1 || true
systemctl --user restart "${SERVICE_NAME}"

echo "[3/3] Health check ..."
sleep 1
if curl -fsS "http://127.0.0.1:${PORT}/" >/dev/null 2>&1; then
  echo "  OK: web UI is live on the Pi."
else
  echo "  WARNING: not responding yet. Logs: journalctl --user -u ${SERVICE_NAME} -f"
fi
