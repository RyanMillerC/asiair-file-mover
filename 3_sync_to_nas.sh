#!/usr/bin/env bash
# Usage: 3_sync_to_nas.sh [--dry-run]
# Copy the local Astrophotography library to the NAS. Never deletes on the NAS.
set -euo pipefail

LIBRARY_ROOT="$HOME/Pictures/Astrophotography"
NAS_ROOT="/Volumes/Files/Pictures/Astrophotography/ASIAIR"

dry_run_flag=""
case "${1:-}" in
  "") ;;
  --dry-run) dry_run_flag="--dry-run" ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 1 ;;
esac

[[ -d "$LIBRARY_ROOT" ]] || { echo "Missing source: $LIBRARY_ROOT" >&2; exit 1; }

echo "$LIBRARY_ROOT -> $NAS_ROOT"
rsync -avh --progress --partial $dry_run_flag "$LIBRARY_ROOT/" "$NAS_ROOT/"
