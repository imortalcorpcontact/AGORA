#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# Required environment:
#   AGORA_DATABASE_URL  PostgreSQL connection URI (prefer a protected EnvironmentFile)
#   AGE_RECIPIENT       age public recipient (never a private key)
# Optional:
#   AGORA_UPLOAD_DIR    directory containing user uploads; if unset, DB-only backup
#   AGORA_BACKUP_DIR    default: /var/backups/agora
#   AGORA_BACKUP_KEEP   encrypted generations to retain; default: 14
#   AGORA_RCLONE_REMOTE optional rclone destination, e.g. remote:agora-backups

: "${AGORA_DATABASE_URL:?Set AGORA_DATABASE_URL in a protected environment file}"
: "${AGE_RECIPIENT:?Set AGE_RECIPIENT to an age public recipient}"

for bin in pg_dump age sha256sum flock; do
  command -v "$bin" >/dev/null 2>&1 || { echo "Missing required command: $bin" >&2; exit 127; }
done
if [[ -n "${AGORA_UPLOAD_DIR:-}" && ! -d "$AGORA_UPLOAD_DIR" ]]; then
  echo "AGORA_UPLOAD_DIR does not exist or is not a directory." >&2
  exit 2
fi

BACKUP_DIR="${AGORA_BACKUP_DIR:-/var/backups/agora}"
KEEP="${AGORA_BACKUP_KEEP:-14}"
[[ "$KEEP" =~ ^[1-9][0-9]*$ ]] || { echo "AGORA_BACKUP_KEEP must be a positive integer." >&2; exit 2; }
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
exec 9>"$BACKUP_DIR/.backup.lock"
flock -n 9 || { echo "Another AGORA backup is already running." >&2; exit 0; }

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="$(mktemp -d "$BACKUP_DIR/.agora-backup.XXXXXX")"
cleanup() { rm -rf -- "$WORK"; }
trap cleanup EXIT

# Never enable shell tracing here: connection strings may contain credentials.
DB_DSN="$AGORA_DATABASE_URL"
case "$DB_DSN" in
  postgresql+psycopg://*) DB_DSN="postgresql://${DB_DSN#postgresql+psycopg://}" ;;
esac
PGDATABASE="$DB_DSN" pg_dump --no-owner --no-acl --format=custom --file="$WORK/agora.dump"
unset DB_DSN
if [[ -n "${AGORA_UPLOAD_DIR:-}" ]]; then
  tar --create --gzip --file="$WORK/uploads.tar.gz" --directory="$(dirname "$AGORA_UPLOAD_DIR")" "$(basename "$AGORA_UPLOAD_DIR")"
fi

tar --create --file="$WORK/agora-backup.tar" --directory="$WORK" \
  $( [[ -f "$WORK/agora.dump" ]] && printf '%s ' agora.dump ) \
  $( [[ -f "$WORK/uploads.tar.gz" ]] && printf '%s ' uploads.tar.gz )

age --recipient "$AGE_RECIPIENT" --output "$BACKUP_DIR/agora-$STAMP.tar.age" "$WORK/agora-backup.tar"
sha256sum "$BACKUP_DIR/agora-$STAMP.tar.age" > "$BACKUP_DIR/agora-$STAMP.tar.age.sha256"
chmod 600 "$BACKUP_DIR/agora-$STAMP.tar.age" "$BACKUP_DIR/agora-$STAMP.tar.age.sha256"

if [[ -n "${AGORA_RCLONE_REMOTE:-}" ]]; then
  command -v rclone >/dev/null 2>&1 || { echo "AGORA_RCLONE_REMOTE set but rclone is not installed." >&2; exit 127; }
  rclone copy "$BACKUP_DIR/agora-$STAMP.tar.age" "$AGORA_RCLONE_REMOTE"
  rclone copy "$BACKUP_DIR/agora-$STAMP.tar.age.sha256" "$AGORA_RCLONE_REMOTE"
fi

# Retain encrypted backups only; never prune until the new backup and optional copy succeeded.
mapfile -t old_files < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'agora-*.tar.age' -printf '%f\n' | sort -r | tail -n +$((KEEP + 1)))
for old in "${old_files[@]}"; do
  rm -f -- "$BACKUP_DIR/$old" "$BACKUP_DIR/$old.sha256"
done

echo "AGORA encrypted backup created: agora-$STAMP.tar.age"
