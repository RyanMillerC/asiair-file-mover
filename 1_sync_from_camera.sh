#!/usr/bin/env bash
# Usage: 1_sync_from_camera.sh [--dry-run] [--targets "Name 1,Name 2"]
# Copy Autorun and Plan from the camera to <today>-Export.
# --targets limits the sync to the given names only (comma-separated).
# Each name is either a Light target folder (e.g. "M 81") or a calibration
# folder (Dark, Flat, Bias). Anything not listed is skipped. Without
# --targets, everything is copied as usual.
set -euo pipefail

CAMERA_ROOT="/Volumes/EMMC Images"
EXPORT_ROOT="$HOME/Pictures/Astrophotography/$(date +%F)-Export"
FOLDERS_TO_COPY=(Autorun Plan)
CALIBRATION_FOLDERS=(Dark Flat Bias)

dry_run_flag=""
targets=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) dry_run_flag="--dry-run"; shift ;;
    --targets) targets="${2:-}"; shift 2 ;;
    *) echo "Usage: $0 [--dry-run] [--targets \"Name 1,Name 2\"]" >&2; exit 1 ;;
  esac
done

filter_args=(--exclude="*.jpg" --exclude="*.JPG")
if [[ -n "$targets" ]]; then
  IFS=',' read -ra target_list <<< "$targets"
  selected_calibration=()
  for target in "${target_list[@]}"; do
    target="$(echo "$target" | sed 's/^ *//;s/ *$//')"
    is_calibration=""
    for cal in "${CALIBRATION_FOLDERS[@]}"; do
      if [[ "$target" == "$cal" ]]; then
        is_calibration=1
        selected_calibration+=("$cal")
      fi
    done
    [[ -n "$is_calibration" ]] || filter_args+=(--include="Light/$target/***")
  done
  filter_args+=(--exclude="Light/*")
  for cal in "${CALIBRATION_FOLDERS[@]}"; do
    skip=1
    for selected in "${selected_calibration[@]:-}"; do
      [[ "$selected" == "$cal" ]] && skip=""
    done
    [[ -n "$skip" ]] && filter_args+=(--exclude="$cal/")
  done
fi

echo "$CAMERA_ROOT -> $EXPORT_ROOT"
[[ -n "$targets" ]] && echo "Limiting sync to: $targets"

for folder_name in "${FOLDERS_TO_COPY[@]}"; do
  source_folder="$CAMERA_ROOT/$folder_name/"
  destination_folder="$EXPORT_ROOT/$folder_name/"

  [[ -d "$source_folder" ]] || { echo "Missing source: $source_folder" >&2; exit 1; }
  mkdir -p "$destination_folder"
  rsync -avh --progress --partial $dry_run_flag "${filter_args[@]}" "$source_folder" "$destination_folder"
done
