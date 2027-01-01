#!/bin/sh

set -e

CLEANUP_USER="${CLEANUP_USER:-}"
CLEANUP_HOME="${CLEANUP_HOME:-}"
export CLEANUP_USER CLEANUP_HOME

log() {
  systemd-cat -t update-script -p info echo "$*"
  echo "$*"
}

SCRIPT_DIR="$(dirname $(realpath "$0"))"

if [ "$(id -u)" != "0" ]; then
  echo "This script must be run with root permissions."
  exit 1
fi

log "Starting update script"
cleanup_scripts_dir=${SCRIPT_DIR}/cleanup_scripts.d
if [ ! -d "$cleanup_scripts_dir" ]; then
  exit 1
fi
for script in "$cleanup_scripts_dir"/*; do
  if [ ! -f "$script" ] || [ ! -x "$script" ]; then
    continue
  fi
  log "Running ${script}"
  if output=$("$script" 2>&1); then
    log "$output"
  else
    status=$?
    log "$output"
    exit "$status"
  fi
done
