"""Scan selected drives for reclaimable data."""

from __future__ import annotations

import glob
import os
from typing import Callable

from .categories import CATEGORIES
from .fsutil import drive_of, tree_stats
from .models import Category, CategoryScan, FileEntry, Target

_CATEGORY_BY_KEY = {c.key: c for c in CATEGORIES}

# Directory names skipped during the optional whole-disk "large files" walk.
_SKIP_DIR_NAMES = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    "recovery",
    "perflogs",
}

ProgressFn = Callable[[int, int, str], None]


def _expand(pattern: str) -> str:
    return os.path.expandvars(pattern)


def resolve_targets(category: Category, selected_drives: set[str]) -> list[Target]:
    """Resolve a category's patterns into concrete targets on the chosen drives."""
    if category.special == "recycle_bin":
        targets: list[Target] = []
        for drive in sorted(selected_drives):
            recycle = os.path.join(drive + os.sep, "$Recycle.Bin")
            if os.path.isdir(recycle):
                targets.append(Target(recycle, "recycle_bin"))
        return targets

    if category.special in ("large_files", "system_artifacts"):
        return []

    targets = []
    seen: set[str] = set()
    for pattern in category.patterns:
        expanded = _expand(pattern)
        has_wildcard = any(ch in expanded for ch in "*?[")
        if has_wildcard:
            matches = glob.glob(expanded)
        else:
            matches = [expanded] if os.path.exists(expanded) else []
        for match in matches:
            if not os.path.exists(match):
                continue
            if selected_drives and drive_of(match) not in selected_drives:
                continue
            key = os.path.normcase(os.path.abspath(match))
            if key in seen:
                continue
            seen.add(key)
            kind = "dir" if os.path.isdir(match) else "file"
            targets.append(Target(os.path.abspath(match), kind))
    return targets


def _scan_category(category: Category, selected_drives: set[str]) -> CategoryScan | None:
    targets = resolve_targets(category, selected_drives)
    if not targets:
        return None

    scan = CategoryScan(category=category, targets=targets)
    for target in targets:
        total, count, errors, top = tree_stats(target.path, collect_top=200)
        scan.total_bytes += total
        scan.file_count += count
        scan.errors += errors
        scan.top_files.extend(top)

    scan.top_files.sort(key=lambda f: f.size, reverse=True)
    del scan.top_files[200:]
    return scan


def _scan_large_files(
    selected_drives: set[str], threshold_bytes: int, limit: int = 200
) -> CategoryScan:
    category = _CATEGORY_BY_KEY["large_files"]
    scan = CategoryScan(
        category=category,
        note=f"Files larger than {threshold_bytes / (1024 * 1024):.0f} MB.",
    )
    found: list[FileEntry] = []

    for drive in sorted(selected_drives):
        root = drive + os.sep
        for dirpath, dirnames, filenames in os.walk(root, onerror=lambda _e: None):
            dirnames[:] = [
                d for d in dirnames if d.lower() not in _SKIP_DIR_NAMES
            ]
            for name in filenames:
                full = os.path.join(dirpath, name)
                try:
                    size = os.path.getsize(full)
                except OSError:
                    scan.errors += 1
                    continue
                if size >= threshold_bytes:
                    scan.total_bytes += size
                    scan.file_count += 1
                    found.append(FileEntry(full, size))

    found.sort(key=lambda f: f.size, reverse=True)
    scan.top_files = found[:limit]
    return scan


def _scan_system_artifacts(selected_drives: set[str]) -> CategoryScan:
    category = _CATEGORY_BY_KEY["system_artifacts"]
    scan = CategoryScan(
        category=category,
        note="System files managed by Windows. Reported for awareness; never deleted.",
    )
    targets: list[Target] = []
    for drive in sorted(selected_drives):
        for name in ("pagefile.sys", "hiberfil.sys", "swapfile.sys"):
            path = os.path.join(drive + os.sep, name)
            if os.path.isfile(path):
                try:
                    size = os.path.getsize(path)
                except OSError:
                    continue
                scan.total_bytes += size
                scan.file_count += 1
                scan.top_files.append(FileEntry(path, size))
                targets.append(Target(path, "file"))
    scan.targets = targets
    return scan


def scan(
    selected_drives: list[str],
    options: dict | None = None,
    progress: ProgressFn | None = None,
) -> list[CategoryScan]:
    """Scan ``selected_drives`` and return one CategoryScan per category with data."""
    options = options or {}
    drives = {d.upper() for d in selected_drives}
    deep = bool(options.get("deep_scan"))
    threshold = int(options.get("large_threshold", 500 * 1024 * 1024))

    steps = [c for c in CATEGORIES if c.special not in ("large_files",)]
    if not deep:
        steps = [c for c in steps if c.special != "system_artifacts"]
    total_steps = len(steps) + (1 if deep else 0)

    results: list[CategoryScan] = []
    done = 0

    for category in steps:
        if category.special == "system_artifacts":
            scan_result = _scan_system_artifacts(drives)
        else:
            scan_result = _scan_category(category, drives)
        if scan_result is not None:
            results.append(scan_result)
        done += 1
        if progress:
            progress(done, total_steps, f"Scanned {category.name}")

    if deep:
        results.append(_scan_large_files(drives, threshold))
        done += 1
        if progress:
            progress(done, total_steps, "Scanned large files")

    if progress:
        progress(total_steps, total_steps, "Scan complete")

    results.sort(key=lambda s: s.total_bytes, reverse=True)
    return results
