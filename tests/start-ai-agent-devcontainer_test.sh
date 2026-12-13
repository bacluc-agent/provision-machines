#!/bin/bash

set -euo pipefail

ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
BIN="$ROOT/bin"
CONFIG="$ROOT/home/projects/provision-machines/deploys/development_tools/ai_agent_devcontainer/files"
mkdir -p "$BIN" "$CONFIG"
cp deploys/development_tools/ai_agent_devcontainer/files/start-ai-agent-devcontainer.sh "$CONFIG"

cat > "$CONFIG/check-ai-agent-devcontainer.sh" <<'EOF'
#!/bin/bash
set -e
EOF
chmod +x "$CONFIG/check-ai-agent-devcontainer.sh"

cat > "$BIN/docker" <<'EOF'
#!/bin/bash
set -e
printf '%s\n' "$*" >> "$DOCKER_LOG"
if [[ "$1" == ps ]]; then
  printf '%s\n' "${CONTAINER_ID:-}"
elif [[ "$1" == inspect ]]; then
  printf '%s\n' "${CONTAINER_IMAGE_ID:-}"
elif [[ "$1" == image ]]; then
  printf '%s\n' "${IMAGE_ID:-}"
fi
EOF

cat > "$BIN/devcontainer" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >> "$DEVCONTAINER_LOG"
EOF

cat > "$BIN/curl" <<'EOF'
#!/bin/bash
if [[ "$*" == *"/api/pair"* ]]; then
  printf '%s\n' '{"code":"test-code"}'
fi
EOF

cat > "$BIN/git" <<'EOF'
#!/bin/bash
if [[ "$1" == config ]]; then
  printf '%s\n' test
fi
EOF

cat > "$BIN/openssl" <<'EOF'
#!/bin/bash
printf '%s\n' test-password
EOF

cat > "$BIN/open" <<'EOF'
#!/bin/bash
EOF

chmod +x "$BIN"/*

run_case() {
  local name="$1"
  local container_id="$2"
  local container_image_id="$3"
  local image_id="$4"
  CONTAINER_ID="$container_id" CONTAINER_IMAGE_ID="$container_image_id" IMAGE_ID="$image_id" \
    HOME="$ROOT/home" PATH="$BIN:$PATH" PROVISION_MACHINES_DIR=projects/provision-machines \
    OPENCODE_PORT=4096 DOCKER_LOG="$ROOT/docker.log" DEVCONTAINER_LOG="$ROOT/devcontainer.log" \
    bash "$CONFIG/start-ai-agent-devcontainer.sh" > "$ROOT/$name.out"
}

assert_has() {
  grep -F -- "$2" "$1" >/dev/null
}

assert_lacks() {
  ! grep -F -- "$2" "$1" >/dev/null
}

: > "$ROOT/docker.log"
: > "$ROOT/devcontainer.log"
run_case first-build "" "" image-a
assert_lacks "$ROOT/devcontainer.log" --remove-existing-container

: > "$ROOT/devcontainer.log"
run_case matching-existing container-a image-a image-a
assert_lacks "$ROOT/devcontainer.log" --remove-existing-container

: > "$ROOT/devcontainer.log"
run_case stale-after-timer-rebuild container-a image-a image-b
assert_has "$ROOT/devcontainer.log" --remove-existing-container

: > "$ROOT/devcontainer.log"
run_case changed-input container-a image-a image-c
assert_has "$ROOT/devcontainer.log" --remove-existing-container

: > "$ROOT/devcontainer.log"
run_case missing-image "" "" image-d
assert_lacks "$ROOT/devcontainer.log" --remove-existing-container

: > "$ROOT/devcontainer.log"
run_case stale-flag-reset container-a image-a image-e
assert_has "$ROOT/devcontainer.log" --remove-existing-container
: > "$ROOT/devcontainer.log"
run_case matching-after-stale container-a image-e image-e
assert_lacks "$ROOT/devcontainer.log" --remove-existing-container
