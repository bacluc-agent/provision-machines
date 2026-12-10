#!/bin/bash

set -e

CONFIG_DIR="$HOME/${PROVISION_MACHINES_DIR:-projects/provision-machines}/deploys/development_tools/ai_agent_devcontainer/files"
FINGERPRINT_FILE="$HOME/.config/ai-agent-devcontainer/build-fingerprint"

: "${WORKSPACE_DIR:=$(pwd)}"
: "${WORKSPACE_BASENAME:=$(basename "$WORKSPACE_DIR")}"
: "${COMPOSE_PROJECT_NAME:=ai_devcontainer_workspaces_${WORKSPACE_BASENAME}}"
: "${OPENCODE_PORT:=4096}"
export WORKSPACE_DIR WORKSPACE_BASENAME COMPOSE_PROJECT_NAME OPENCODE_PORT

files=(Dockerfile compose.yml devcontainer.json init-home.sh)
for file in "${files[@]}"; do
  [[ -f "$CONFIG_DIR/$file" ]] || { echo "Error: missing $CONFIG_DIR/$file" >&2; exit 1; }
done

fingerprint=$(cd "$CONFIG_DIR" && sha256sum "${files[@]}" | sha256sum | cut -d' ' -f1)
stored=$(cat "$FINGERPRINT_FILE" 2>/dev/null || true)
if [[ "$stored" == "$fingerprint" ]] && docker image inspect ai-agent-devcontainer >/dev/null 2>&1; then
  echo "ai-agent-devcontainer image is up to date"
  exit 0
fi

mkdir -p "$HOME/.config/ai-agent-devcontainer"
rm -f "$FINGERPRINT_FILE"
docker compose -f "$CONFIG_DIR/compose.yml" build
printf '%s\n' "$fingerprint" > "$FINGERPRINT_FILE"
