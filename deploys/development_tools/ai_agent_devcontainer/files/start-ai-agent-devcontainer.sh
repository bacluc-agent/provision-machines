#!/bin/bash

set -e

CONFIG_DIR="$HOME/${PROVISION_MACHINES_DIR:-projects/provision-machines}/deploys/development_tools/ai_agent_devcontainer/files"

PORT_MAP_DIR="$HOME/.config/ai-agent-devcontainer"
PORT_MAP_FILE="$PORT_MAP_DIR/port_map"

export BUILDX_BAKE_ENTITLEMENTS_FS=0

find_free_port() {
  local port=4096
  local mapped_ports
  mapped_ports=$(awk '{print $2}' "$PORT_MAP_FILE" 2>/dev/null || true)
  while nc -z 127.0.0.1 "$port" 2>/dev/null || grep -qx "$port" <<< "$mapped_ports"; do
    port=$((port + 1))
    if [[ $port -gt 9999 ]]; then
      port=$((RANDOM % 60000 + 4000))
    fi
  done
  echo "$port"
}

lookup_port() {
  local dir="$1"
  if [[ -f "$PORT_MAP_FILE" ]]; then
    awk -v d="$dir" '$1 == d { print $2 }' "$PORT_MAP_FILE"
  fi
}

save_port() {
  local dir="$1"
  local port="$2"
  mkdir -p "$PORT_MAP_DIR"
  touch "$PORT_MAP_FILE"
  local existing
  existing=$(awk -v d="$dir" '$1 != d' "$PORT_MAP_FILE" 2>/dev/null || true)
  {
    printf "%s\n" "$existing"
    printf "%s %s\n" "$dir" "$port"
  } | grep -v '^$' | sort > "$PORT_MAP_FILE"
}

WORKSPACE_DIR=$(pwd)
export WORKSPACE_DIR
WORKSPACE_BASENAME=$(basename "$WORKSPACE_DIR")

WORKING_DIR="/workspaces/${WORKSPACE_BASENAME}"
export WORKING_DIR
export WORKSPACE_BASENAME

if [[ -n "$OPENCODE_PORT" ]]; then
  if ! [[ "$OPENCODE_PORT" =~ ^[0-9]+$ ]] || [[ "$OPENCODE_PORT" -lt 1024 ]] || [[ "$OPENCODE_PORT" -gt 65535 ]]; then
    echo "Error: OPENCODE_PORT must be a valid port number (1024-65535)" >&2
    exit 1
  fi
else
  OPENCODE_PORT=$(lookup_port "$WORKING_DIR")
  if [[ -z "$OPENCODE_PORT" ]]; then
    OPENCODE_PORT=$(find_free_port)
  fi
fi
save_port "$WORKING_DIR" "$OPENCODE_PORT"
export OPENCODE_PORT

if [[ -z "${OPENCODE_SERVER_PASSWORD:-}" ]]; then
  mkdir -p "$PORT_MAP_DIR"
  [[ -s "$PORT_MAP_DIR/password" ]] || openssl rand -hex 16 > "$PORT_MAP_DIR/password"
  chmod 600 "$PORT_MAP_DIR/password"
  OPENCODE_SERVER_PASSWORD=$(<"$PORT_MAP_DIR/password")
fi
export OPENCODE_SERVER_PASSWORD

SANITIZED_PATH=$(echo "$WORKING_DIR" | tr '/' '_' | sed 's/^_//' | sed 's/_$//')
COMPOSE_PROJECT_NAME="ai_devcontainer_${SANITIZED_PATH}"
export COMPOSE_PROJECT_NAME

"$CONFIG_DIR/check-ai-agent-devcontainer.sh"

export GIT_AUTHOR_NAME=$(git config user.name)
export GIT_AUTHOR_EMAIL=$(git config user.email)

mkdir -p /tmp/noworktree
if [[ -f $WORKSPACE_DIR/.git ]]; then
  if grep -q "../" $WORKSPACE_DIR/.git ; then
    WORKTREE_DIR=$(git rev-parse --git-dir)
    WORKTREE_GIT_DIR=$(basename $(realpath $WORKTREE_DIR/../../../))
    RELATIVE_WORKTREE_SOURCE=$(realpath --relative-to=. $WORKTREE_DIR)
    if echo "$RELATIVE_WORKTREE_SOURCE" | grep -q "../"; then
      export GIT_WORKTREE_SOURCE=$(realpath $WORKTREE_DIR/../../../)
      export GIT_WORKTREE_TARGET="/workspaces/$WORKTREE_GIT_DIR"
    fi
    if echo "$RELATIVE_WORKTREE_SOURCE" | grep -q "../../"; then
      export GIT_WORKTREE_TARGET="/$WORKTREE_GIT_DIR"
    fi
  fi
fi

CONTAINER=$(docker ps -aq \
  --filter "label=com.docker.compose.project=${COMPOSE_PROJECT_NAME}" \
  --filter "label=com.docker.compose.service=devcontainer" \
  | head -1)
if [[ -n "$CONTAINER" ]]; then
  CONTAINER_ENV=$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$CONTAINER")
  if ! grep -qxF "OPENCODE_PORT=${OPENCODE_PORT}" <<< "$CONTAINER_ENV" \
    || ! grep -qxF "OPENCODE_SERVER_PASSWORD=${OPENCODE_SERVER_PASSWORD}" <<< "$CONTAINER_ENV"; then
    docker rm -f "$CONTAINER" > /dev/null
  fi
fi

devcontainer up --workspace-folder . --config "$CONFIG_DIR/devcontainer.json" 1>&2 &
devcontainer_pid=$!

base_url="http://localhost:${OPENCODE_PORT}"
echo "Waiting for ${base_url} to respond..."
max_wait=1200
ready=false
for ((i = 0; i < max_wait; i++)); do
  if curl -sf -u "opencode:${OPENCODE_SERVER_PASSWORD}" "${base_url}/api/config" > /dev/null; then
    ready=true
    break
  fi
  if ! kill -0 "$devcontainer_pid" 2>/dev/null; then
    devcontainer_rc=0
    wait "$devcontainer_pid" || devcontainer_rc=$?
    echo "Error: devcontainer up exited with code ${devcontainer_rc} before ${base_url} responded" >&2
    echo "Fallback: use the password from ~/.config/ai-agent-devcontainer/password to log in at ${base_url}" >&2
    exit 1
  fi
  sleep 1
done
if [[ "$ready" != true ]]; then
  echo "Error: ${base_url} did not respond within 20 minutes" >&2
  echo "Fallback: use the password from ~/.config/ai-agent-devcontainer/password to log in at ${base_url}" >&2
  exit 1
fi

response=$(curl -sf -X POST -u "opencode:${OPENCODE_SERVER_PASSWORD}" "${base_url}/api/pair")
code=$(printf %s "$response" | sed 's/.*"code":"\([^"]*\)".*/\1/')
if [[ -z "$code" ]]; then
  echo "Error: could not extract pairing code from: $response" >&2
  echo "Fallback: use the password from ~/.config/ai-agent-devcontainer/password to log in at ${base_url}" >&2
  exit 1
fi
opencode_url="${base_url}/auth/connect/${code}"

printf %s "$opencode_url" | (xclip -selection clipboard 2>/dev/null || wl-copy 2>/dev/null || pbcopy 2>/dev/null || true)

if [[ "${ai_agent_devcontainer_open_url:-true}" = "true" ]]; then
  open "$opencode_url" || true
fi

echo "$opencode_url"
