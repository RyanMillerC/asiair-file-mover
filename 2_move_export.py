#!/usr/bin/env python3
"""
Move files from an ASIAIR export folder into the Astrophotography library structure.

Source layout (as exported by ASIAIR), anywhere under the export folder:
    Autorun|Plan/Light/<Target>/*.fit   -> Light frames, grouped by target
    Autorun|Plan/Dark/*.fit             -> Dark frames
    Autorun|Plan/Flat/*.fit             -> Flat frames
    Autorun|Plan/Bias/*.fit             -> Bias frames

Destination layout, rooted at the Astrophotography library:
    Unprocessed/<Target>/<Date>/*.fit
    Calibration/Darks/<Date>/*.fit
    Calibration/Flats/<Date>/*.fit
    Calibration/Bias/<Date>/*.fit

Only .fit files are moved; thumbnails (_thn.jpg) and other export clutter are
left behind untouched. The export folder itself is never deleted.

ASIAIR's Dark/Flat/Bias folders are rolling libraries that accumulate frames
across many sessions, not just the frames from the current export. Each
filename embeds the real capture timestamp (e.g. ..._20261109-073906_...), so
the destination date is derived per file from that timestamp rather than from
the export folder's name. A session is assumed to start in the evening and
run past midnight, so captures taken 00:00-11:59 are attributed to the
previous calendar day's session.
"""

import argparse
import hashlib
import re
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

EXPORT_NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[-_]Export$")
CAPTURE_TIMESTAMP_RE = re.compile(r"_(\d{8})-(\d{6})_")

DEFAULT_LIBRARY_ROOT = Path.home() / "Pictures" / "Astrophotography"


def parse_session_date(filename: str) -> str:
    match = CAPTURE_TIMESTAMP_RE.search(filename)
    if not match:
        raise ValueError(f"Could not find a capture timestamp in filename '{filename}'")
    date_str, time_str = match.groups()
    captured = datetime.strptime(date_str + time_str, "%Y%m%d%H%M%S")
    session_date = captured.date()
    if captured.hour < 12:
        session_date -= timedelta(days=1)
    return session_date.isoformat()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_fit_files(directory: Path):
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() == ".fit":
            yield path


def plan_move(src: Path, dest_base: Path, moves: list, date_override: str):
    try:
        date = date_override or parse_session_date(src.name)
    except ValueError as exc:
        print(f"  ! Skipping {src.name}: {exc}", file=sys.stderr)
        return
    dest = dest_base / date / src.name
    moves.append((src, dest))


def move_light_frames(export_dir: Path, date_override: str, library_root: Path, moves: list):
    for light_dir in export_dir.rglob("Light"):
        if not light_dir.is_dir():
            continue
        for target_dir in sorted(light_dir.iterdir()):
            if not target_dir.is_dir():
                continue
            target = target_dir.name.strip()
            dest_base = library_root / "Unprocessed" / target
            for fit_file in iter_fit_files(target_dir):
                plan_move(fit_file, dest_base, moves, date_override)


def move_dark_frames(export_dir: Path, date_override: str, library_root: Path, moves: list):
    for dark_dir in export_dir.rglob("Dark"):
        if not dark_dir.is_dir():
            continue
        dest_base = library_root / "Calibration" / "Darks"
        for fit_file in iter_fit_files(dark_dir):
            plan_move(fit_file, dest_base, moves, date_override)


def move_flat_frames(export_dir: Path, date_override: str, library_root: Path, moves: list):
    for flat_dir in export_dir.rglob("Flat"):
        if not flat_dir.is_dir():
            continue
        dest_base = library_root / "Calibration" / "Flats"
        for fit_file in iter_fit_files(flat_dir):
            plan_move(fit_file, dest_base, moves, date_override)


def move_bias_frames(export_dir: Path, date_override: str, library_root: Path, moves: list):
    for bias_dir in export_dir.rglob("Bias"):
        if not bias_dir.is_dir():
            continue
        dest_base = library_root / "Calibration" / "Bias"
        for fit_file in iter_fit_files(bias_dir):
            plan_move(fit_file, dest_base, moves, date_override)


def process_export(export_dir: Path, library_root: Path, date_override: str, dry_run: bool, claimed_dests: dict):
    print(f"\n{export_dir.name}" + (f" (date override: {date_override})" if date_override else ""))

    moves = []
    move_light_frames(export_dir, date_override, library_root, moves)
    move_dark_frames(export_dir, date_override, library_root, moves)
    move_flat_frames(export_dir, date_override, library_root, moves)
    move_bias_frames(export_dir, date_override, library_root, moves)

    if not moves:
        print("  (no .fit files found)")
        return

    moved = 0
    skipped = 0
    group_examples = {}
    for src, dest in moves:
        if dest in claimed_dests:
            match = "checksums match" if sha256(src) == sha256(claimed_dests[dest]) else "CHECKSUMS DIFFER"
            print(f"  ! Skipping {src.name}: duplicate of a file already claimed earlier in this run ({dest}, {match})", file=sys.stderr)
            skipped += 1
            continue
        if dest.exists():
            match = "checksums match" if sha256(src) == sha256(dest) else "CHECKSUMS DIFFER"
            print(f"  ! Skipping {src.name}: already exists at {dest} ({match})", file=sys.stderr)
            skipped += 1
            continue
        claimed_dests[dest] = src
        if dry_run:
            group_key = (src.parent, dest.parent)
            group_examples.setdefault(group_key, []).append(src.name)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
        moved += 1

    if dry_run:
        for (src_dir, dest_dir) in sorted(group_examples, key=lambda pair: (str(pair[0]), str(pair[1]))):
            names = group_examples[(src_dir, dest_dir)]
            print(f"  Source: {src_dir}/")
            print(f"  Destination: {dest_dir}/ ({len(names)} file(s))")
            for name in names[:3]:
                print(f"    {name}")
            if len(names) > 3:
                print("    ...")

    verb = "Would move" if dry_run else "Moved"
    print(f"  {verb} {moved} file(s)" + (f", skipped {skipped}" if skipped else ""))


def discover_export_dirs(library_root: Path):
    for path in sorted(library_root.iterdir()):
        if path.is_dir() and EXPORT_NAME_RE.match(path.name):
            yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "export_dirs",
        nargs="*",
        type=Path,
        help="One or more ASIAIR export folders to process. If omitted, "
        "all '<date>_Export' / '<date>-Export' folders directly under the "
        "library root are processed.",
    )
    parser.add_argument(
        "--library",
        type=Path,
        default=DEFAULT_LIBRARY_ROOT,
        help=f"Astrophotography library root (default: {DEFAULT_LIBRARY_ROOT})",
    )
    parser.add_argument("--date", help="Force every file to this session date (YYYY-MM-DD) instead of deriving it from each file's capture timestamp")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be moved without moving anything")
    args = parser.parse_args()

    library_root = args.library.expanduser()
    if not library_root.is_dir():
        sys.exit(f"Library root not found: {library_root}")

    export_dirs = args.export_dirs or list(discover_export_dirs(library_root))
    if not export_dirs:
        sys.exit(f"No export folders found under {library_root}")

    claimed_dests = {}
    for export_dir in export_dirs:
        export_dir = export_dir.expanduser()
        if not export_dir.is_dir():
            print(f"Skipping {export_dir}: not a directory", file=sys.stderr)
            continue
        process_export(export_dir, library_root, args.date, args.dry_run, claimed_dests)


if __name__ == "__main__":
    main()
