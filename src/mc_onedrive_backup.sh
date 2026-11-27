#!/bin/bash
set -euo pipefail

# ================= CONFIGURATION =================
REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_DIR="${REPO_DIR}/server"
TEMP_DIR="${REPO_DIR}/.backups"

# Read dotenv with Python so quoted passwords and shell characters stay literal.
ENV_SETTINGS=$("${REPO_DIR}/.venv/bin/python" "${REPO_DIR}/src/tools/environment.py" --shell RCLONE_CONFIG RCLONE_REMOTE)
eval "$ENV_SETTINGS"
RCLONE_CONFIG="${RCLONE_CONFIG:-${HOME}/.config/rclone/rclone.conf}"
: "${RCLONE_REMOTE:?Set RCLONE_REMOTE in .env}"

# Screen settings (update SCREEN_SESSION to match 'screen -ls')
SCREEN_SESSION="minecraft"
# Set to "sudo " (with trailing space) if the daemon runs screen as root, otherwise leave ""
SCREEN_PREFIX=""

# Snapshot tier passed via cron argument (hourly is retained as the 6-hour tier name)
TIER="${1:-hourly}"

# Retention limits (number of snapshots to keep per tier)
KEEP_HOURLY=24
KEEP_DAILY=14
KEEP_WEEKLY=6

# Folders/files to exclude from backup
EXCLUDES=("logs/*" "cache/*")
# =================================================

case "$TIER" in
  hourly) KEEP=$KEEP_HOURLY ;;
  daily)  KEEP=$KEEP_DAILY ;;
  weekly) KEEP=$KEEP_WEEKLY ;;
  *)
    echo "Unknown backup tier: $TIER (expected hourly, daily or weekly)" >&2
    exit 1
    ;;
esac

if [[ ! "$KEEP" =~ ^[0-9]+$ ]]; then
  echo "Retention for $TIER must be a nonnegative integer." >&2
  exit 1
fi

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
ARCHIVE_NAME="mc_${TIER}_${TIMESTAMP}.tar.gz"
LOCAL_ARCHIVE="${TEMP_DIR}/${ARCHIVE_NAME}"
REMOTE_TIER_DIR="${RCLONE_REMOTE}/${TIER}"
SAVING_PAUSED=0

mkdir -p "$TEMP_DIR"

send_cmd() {
  ${SCREEN_PREFIX}screen -S "$SCREEN_SESSION" -p 0 -X stuff "$1^M"
}

# Always re-enable world saving and delete temp archive, even if an error occurs
cleanup() {
  if [ "$SAVING_PAUSED" -eq 1 ]; then
    send_cmd "save-on"
  fi
  rm -f "$LOCAL_ARCHIVE"
}
trap cleanup EXIT

# 1. Silently flush pending writes to disk and pause auto-saving
send_cmd "save-off"
SAVING_PAUSED=1
send_cmd "save-all flush"
sleep 3

# 2. Compress server directory while disk writes are safely paused
TAR_EXCLUDES=()
for item in "${EXCLUDES[@]}"; do
  TAR_EXCLUDES+=("--exclude=$item")
done

tar -czf "$LOCAL_ARCHIVE" "${TAR_EXCLUDES[@]}" -C "$SERVER_DIR" .

# 3. Immediately resume normal world saving before the slow OneDrive upload
send_cmd "save-on"
SAVING_PAUSED=0

# 4. Upload to OneDrive
rclone --config "$RCLONE_CONFIG" copyto "$LOCAL_ARCHIVE" "${REMOTE_TIER_DIR}/${ARCHIVE_NAME}"

# 5. Enforce retention policy on OneDrive

# Timestamped names sort newest first. Keep N matching archives, then prune the rest.
# A failed listing stops the script before deletion (set -e and pipefail).
ARCHIVE_PATTERN="mc_${TIER}_????-??-??_??-??-??.tar.gz"
REMOTE_FILES=$(rclone --config "$RCLONE_CONFIG" lsf "$REMOTE_TIER_DIR" --files-only --include "$ARCHIVE_PATTERN" | LC_ALL=C sort -r)
FILES_TO_DELETE=$(printf '%s\n' "$REMOTE_FILES" | awk -v keep="$KEEP" 'NR > keep && NF')

if [ -n "$FILES_TO_DELETE" ]; then
  while IFS= read -r file; do
    rclone --config "$RCLONE_CONFIG" deletefile "${REMOTE_TIER_DIR}/${file}"
  done <<< "$FILES_TO_DELETE"
fi

