#!/bin/bash

set -euo pipefail

AGE_THRESHOLD_DAYS=${AGE_THRESHOLD_DAYS:-60}
case "$AGE_THRESHOLD_DAYS" in
  ''|*[!0-9]*) AGE_THRESHOLD_DAYS=60 ;;
esac
DRY_RUN=${DRY_RUN:-false}

resolve_home() {
  local home_dir=""
  if [ -n "${CLEANUP_HOME:-}" ]; then
    home_dir="$CLEANUP_HOME"
  elif [ -n "${CLEANUP_USER:-}" ]; then
    home_dir=$(getent passwd "$CLEANUP_USER" 2>/dev/null | cut -d: -f6 || true)
  elif [ -n "${SUDO_USER:-}" ]; then
    home_dir=$(getent passwd "$SUDO_USER" 2>/dev/null | cut -d: -f6 || true)
  fi
  if [ -z "$home_dir" ]; then
    home_dir="${HOME}"
  fi
  echo "$home_dir"
}

HOME_DIR=$(resolve_home)
VOLUME_USAGE_DIR="${HOME_DIR}/.local/share/docker-volume-usage"
NETWORK_USAGE_DIR="${HOME_DIR}/.local/share/docker-network-usage"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

CURRENT_TIME=$(date +%s)

deleted_count=0
would_delete_count=0
kept_count=0
skipped_count=0

skip_resource() {
  local metadata_file="$1"
  local message="$2"
  echo -e "${YELLOW}[SKIP]${NC} $message"
  skipped_count=$((skipped_count + 1))
  if [ "$DRY_RUN" != "true" ]; then
    rm -f "$metadata_file"
  fi
}

cleanup_resources() {
  local kind="$1"
  local usage_dir="$2"
  local delete_detail=""
  case "$kind" in
    volume)
      echo -e "${GREEN}Starting Docker Volume Cleanup...${NC}"
      echo "Volumes must be tracked (have metadata) AND idle > ${AGE_THRESHOLD_DAYS} days to be deleted."
      delete_detail="no container references"
      ;;
    network)
      echo -e "${GREEN}Starting Docker Network Cleanup...${NC}"
      echo "Networks must be tracked (have metadata), idle > ${AGE_THRESHOLD_DAYS} days, and not in use."
      delete_detail="no container connections"
      ;;
  esac
  echo ""

  if [ ! -d "$usage_dir" ]; then
    echo "No ${kind} metadata directory found at ${usage_dir}"
    return
  fi

  local metadata_file name last_used labels containers exists age_seconds age_days
  for metadata_file in "${usage_dir}"/*.json; do
    [ -f "$metadata_file" ] || continue

    name=$(jq -r '.name // empty' "$metadata_file" 2>/dev/null || true)
    last_used=$(jq -r '.last_used // 0' "$metadata_file" 2>/dev/null || true)

    [ -z "$name" ] && continue

    if [ "$kind" = "volume" ]; then
      echo "$name" | grep -qE '^[0-9a-f]{64}$' && { skip_resource "$metadata_file" "$name (anonymous volume)"; continue; }
      labels=$(docker volume inspect "$name" --format '{{index .Labels "com.docker.compose.project"}}' 2>/dev/null || true)
      if [ -n "$labels" ]; then
        skip_resource "$metadata_file" "$name (docker-compose volume: $labels)"
        continue
      fi
      local vol_labels vol_options
      vol_labels=$(docker volume inspect "$name" --format '{{json .Labels}}' 2>/dev/null || true)
      vol_options=$(docker volume inspect "$name" --format '{{json .Options}}' 2>/dev/null || true)
      if echo "$vol_labels $vol_options" | grep -qiE '(k8s\.io|kubernetes\.io|csi)'; then
        skip_resource "$metadata_file" "$name (externally-provisioned volume)"
        continue
      fi
    else
      local is_builtin=false
      local builtin
      for builtin in $BUILTIN_NETWORKS; do
        if [ "$name" = "$builtin" ]; then
          is_builtin=true
          break
        fi
      done
      if [ "$is_builtin" = true ]; then
        skip_resource "$metadata_file" "$name (built-in network)"
        continue
      fi
      labels=$(docker network inspect "$name" --format '{{index .Labels "com.docker.compose.project"}}' 2>/dev/null || true)
      if [ -n "$labels" ]; then
        skip_resource "$metadata_file" "$name (docker-compose network: $labels)"
        continue
      fi
    fi

    if [ "$last_used" = "0" ]; then
      echo -e "${YELLOW}[KEEP]${NC} $name — no timestamp in metadata"
      kept_count=$((kept_count + 1))
      continue
    fi
    case "$last_used" in
      ''|*[!0-9]*)
        echo -e "${YELLOW}[KEEP]${NC} $name — non-numeric timestamp in metadata"
        kept_count=$((kept_count + 1))
        continue
        ;;
    esac
    age_seconds=$((CURRENT_TIME - last_used))
    age_days=$((age_seconds / 86400))
    if [ "$age_days" -lt "$AGE_THRESHOLD_DAYS" ]; then
      echo -e "${YELLOW}[KEEP]${NC} $name — only ${age_days} days old (< ${AGE_THRESHOLD_DAYS})"
      kept_count=$((kept_count + 1))
      continue
    fi

    containers=$(docker ps -a --filter "${kind}=${name}" --format "{{.Names}}" 2>/dev/null || true)
    if [ -n "$containers" ]; then
      echo -e "${YELLOW}[KEEP]${NC} $name — referenced by containers: $containers"
      kept_count=$((kept_count + 1))
      continue
    fi

    exists=$(docker "$kind" ls -q --filter "name=^${name}$" 2>/dev/null || true)
    if [ -z "$exists" ]; then
      skip_resource "$metadata_file" "$name (no longer exists)"
      continue
    fi

    would_delete_count=$((would_delete_count + 1))
    if [ "$DRY_RUN" = "true" ]; then
      echo -e "${RED}[DELETE]${NC} $name — idle ${age_days} days, ${delete_detail} (dry run)"
    else
      echo -e "${RED}[DELETE]${NC} $name — idle ${age_days} days, ${delete_detail}"
      if docker "$kind" rm "$name" > /dev/null 2>&1; then
        echo -e "  ${GREEN}✓ Deleted${NC}"
        rm -f "$metadata_file"
        deleted_count=$((deleted_count + 1))
      else
        echo -e "  ${YELLOW}⚠ Failed to delete (may be in use)${NC}"
      fi
    fi
  done
}

cleanup_resources volume "$VOLUME_USAGE_DIR"

echo ""

BUILTIN_NETWORKS="bridge host none"

cleanup_resources network "$NETWORK_USAGE_DIR"

echo ""
echo -e "${GREEN}Docker volume/network cleanup complete!${NC}"
echo "Summary: deleted=$deleted_count would_delete=$would_delete_count kept=$kept_count skipped=$skipped_count"
