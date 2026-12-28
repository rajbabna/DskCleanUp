"""Preview and execute cleanups with a safety allow-list and quarantine."""

from __future__ import annotations

import ctypes
import os
import shutil
import stat
import time

from .fsutil import long_path, size_of, tree_stats
from .models import CategoryScan, DeleteResult, QuarantineUsage, Target

DEFAULT_QUARANTINE = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
    "DskCleanUp",
    "Quarantine",
)

_PROTECTED_BASENAMES = {
    "pagefile.sys",
    "hiberfil.sys",
    "swapfile.sys",
    "bootmgr",
    "ntldr",
    "boot.ini",
    "bcd",
}

_SYSTEM_ROOT = os.path.normcase(
    os.path.normpath(os.environ.get("SystemRoot", r"C:\Windows"))
)
_USER_PROFILE = os.path.normcase(
    os.path.normpath(os.environ.get("USERPROFILE", ""))
)
_FORBIDDEN_ROOTS = {
    os.path.join(_SYSTEM_ROOT, "system32"),
    os.path.join(_SYSTEM_ROOT, "syswow64"),
    os.path.join(_SYSTEM_ROOT, "winsxs"),
    os.path.join(_SYSTEM_ROOT, "drivers"),
    os.path.join(_SYSTEM_ROOT, "boot"),
}


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(path))).rstrip("\\")


def is_protected(path: str) -> bool:
    """Return True when a path must never be deleted."""
    if not path:
        return True
    normalized = _norm(path)
    if os.path.basename(normalized) in _PROTECTED_BASENAMES:
        return True
    if len(normalized) == 2 and normalized[1] == ":":
        return True
    if normalized in (_SYSTEM_ROOT, _USER_PROFILE):
        return True
    for forbidden in _FORBIDDEN_ROOTS:
        if normalized == forbidden or normalized.startswith(forbidden + os.sep):
            return True
    return False


def _safe_listdir(path: str) -> list[str]:
    try:
        return os.listdir(long_path(path))
    except OSError:
        return []


def _remove_tree(path: str) -> int:
    errors = [0]

    def _onerror(func, p, _exc):  # noqa: ANN001
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            errors[0] += 1

    shutil.rmtree(long_path(path), onerror=_onerror)
    return errors[0]


def _quarantine_dest(session_root: str, src: str) -> str:
    drive, rest = os.path.splitdrive(os.path.abspath(src))
    drive = drive.replace(":", "").strip("\\").upper() or "root"
    rest = rest.lstrip("\\")
    dest = os.path.join(session_root, drive, rest)
    base, ext = os.path.splitext(dest)
    counter = 1
    while os.path.exists(dest):
        dest = f"{base} ({counter}){ext}"
        counter += 1
    return dest


def _empty_recycle_bin(path: str) -> bool:
    drive = os.path.splitdrive(path)[0] + os.sep
    flags = 0x1 | 0x2 | 0x4  # no confirmation, no progress UI, no sound
    try:
        result = ctypes.windll.shell32.SHEmptyRecycleBinW(0, drive, flags)
        return result == 0
    except (AttributeError, OSError):
        return False


def _delete_path(path: str) -> int:
    """Permanently delete a file or tree; return the error count."""
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            return _remove_tree(path)
        os.remove(long_path(path))
        return 0
    except OSError:
        return 1


def _clean_target(
    target: Target, mode: str, session_root: str | None, result: DeleteResult
) -> None:
    if target.kind == "recycle_bin":
        size = size_of(target.path)
        if _empty_recycle_bin(target.path):
            result.freed_bytes += size
            result.removed_items += 1
        else:
            result.errors += 1
        return

    if is_protected(target.path):
        result.errors += 1
        return

    if target.kind == "file":
        items = [target.path]
    else:
        items = [os.path.join(target.path, name) for name in _safe_listdir(target.path)]

    for item in items:
        if is_protected(item):
            result.errors += 1
            continue
        try:
            if mode == "quarantine":
                assert session_root is not None
                size = size_of(item)
                dest = _quarantine_dest(session_root, item)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(item, dest)
                result.quarantined_bytes += size
                result.removed_items += 1
            else:
                size = size_of(item)
                result.errors += _delete_path(item)
                result.freed_bytes += size
                result.removed_items += 1
        except OSError:
            result.errors += 1


def clean(
    scans: list[CategoryScan],
    mode: str,
    quarantine_root: str = DEFAULT_QUARANTINE,
    progress=None,
) -> DeleteResult:
    """Delete (or quarantine) the targets of the given scans.

    ``mode`` is ``"quarantine"`` (recoverable) or ``"permanent"``.
    """
    result = DeleteResult(
        mode=mode,
        quarantine_root=quarantine_root if mode == "quarantine" else None,
    )
    session_root: str | None = None
    if mode == "quarantine":
        session_root = os.path.join(
            quarantine_root, time.strftime("%Y%m%d-%H%M%S")
        )

    targets = [
        (scan.category.name, target)
        for scan in scans
        if scan.category.deletable
        for target in scan.targets
    ]
    total = len(targets) or 1

    for index, (label, target) in enumerate(targets, start=1):
        _clean_target(target, mode, session_root, result)
        if progress:
            progress(index, total, label)

    return result


def quarantine_usage(root: str = DEFAULT_QUARANTINE) -> QuarantineUsage:
    """Report how much data is currently held in quarantine."""
    if not os.path.isdir(root):
        return QuarantineUsage(root=root, total_bytes=0, file_count=0, exists=False)
    total, count, _errors, _top = tree_stats(root, collect_top=0)
    return QuarantineUsage(root=root, total_bytes=total, file_count=count, exists=True)


def empty_quarantine(root: str = DEFAULT_QUARANTINE) -> DeleteResult:
    """Permanently delete everything in the quarantine folder."""
    result = DeleteResult(mode="empty_quarantine", quarantine_root=root)
    if not os.path.isdir(root):
        return result
    for name in _safe_listdir(root):
        item = os.path.join(root, name)
        size = size_of(item)
        result.errors += _delete_path(item)
        result.freed_bytes += size
        result.removed_items += 1
    return result
