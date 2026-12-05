#!/usr/bin/env bash
# Usage: 1_sync_from_camera.sh [--dry-run]
# Copy Autorun and Plan from the camera to <today>-Export.
set -euo pipefail

CAMERA_ROOT="/Volumes/EMMC Images"
EXPORT_ROOT="$HOME/Pictures/Astrophotography/$(date +%F)-Export"
FOLDERS_TO_COPY=(Autorun Plan)

dry_run_flag=""
case "${1:-}" in
  "") ;;
  --dry-run) dry_run_flag="--dry-run" ;;
  *) echo "Usage: $0 [--dry-run]" >&2; exit 1 ;;
esac

echo "$CAMERA_ROOT -> $EXPORT_ROOT"

for folder_name in "${FOLDERS_TO_COPY[@]}"; do
  source_folder="$CAMERA_ROOT/$folder_name/"
  destination_folder="$EXPORT_ROOT/$folder_name/"

  [[ -d "$source_folder" ]] || { echo "Missing source: $source_folder" >&2; exit 1; }
  mkdir -p "$destination_folder"
  rsync -avh --progress --partial $dry_run_flag "$source_folder" "$destination_folder"
done
