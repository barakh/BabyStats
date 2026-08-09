#!/usr/bin/env bash
# Daily backup of Baby Snow Tracker's live data.
# Usage: ./scripts/backup.sh        (optionally run from cron)
set -euo pipefail

APP_DIR="${APP_DIR:-$HOME/Dev/BabyStats}"
DATA_DIR="${DATA_DIR:-$APP_DIR/data}"
BACKUP_DIR="${BACKUP_DIR:-$APP_DIR/backups}"
KEEP="${KEEP:-14}"

if [ ! -d "$DATA_DIR" ]; then
  echo "ERROR: data dir not found: $DATA_DIR" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="${BACKUP_DIR}/baby-data-${STAMP}.tar.gz"

tar -czf "$OUT" -C "$DATA_DIR" .
echo "Backup written: $OUT"

# Rotate: keep only the newest $KEEP backups
ls -1t "$BACKUP_DIR"/baby-data-*.tar.gz 2>/dev/null \
  | tail -n +$((KEEP + 1)) \
  | xargs -r rm --

echo "Rotated: keeping the latest $KEEP backups in $BACKUP_DIR"
