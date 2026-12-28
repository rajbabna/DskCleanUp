"""Filesystem helpers shared by the scanner and cleaner."""

from __future__ import annotations

import os

from .models import FileEntry


def drive_of(path: str) -> str:
    """Return the normalized drive of a path, e.g. ``C:``."""
    return os.path.splitdrive(os.path.abspath(path))[0].upper()


def long_path(path: str) -> str:
    """Return a Windows extended-length path (``\\\\?\\...``) for deep paths."""
    p = os.path.abspath(path)
    if p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + p


def tree_stats(root: str, collect_top: int = 0) -> tuple[int, int, int, list[FileEntry]]:
    """Return ``(total_bytes, file_count, errors, top_files)`` for a file or tree.

    Walk is iterative and never follows symlinks. Permission and IO errors are
    counted and skipped so a scan of a live disk keeps going.
    """
    if os.path.isfile(root):
        try:
            size = os.path.getsize(root)
        except OSError:
            return 0, 0, 1, []
        entries = [FileEntry(root, size)] if collect_top else []
        return size, 1, 0, entries

    total = 0
    count = 0
    errors = 0
    top: list[FileEntry] = []
    stack = [root]

    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as iterator:
                for entry in iterator:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            size = entry.stat(follow_symlinks=False).st_size
                            total += size
                            count += 1
                            if collect_top:
                                top.append(FileEntry(entry.path, size))
                                if len(top) >= collect_top * 2:
                                    top.sort(key=lambda f: f.size, reverse=True)
                                    del top[collect_top:]
                    except OSError:
                        errors += 1
        except OSError:
            errors += 1

    if collect_top:
        top.sort(key=lambda f: f.size, reverse=True)
        top = top[:collect_top]
    return total, count, errors, top


def size_of(path: str) -> int:
    """Return the byte size of a file or directory tree (errors ignored)."""
    total, _, _, _ = tree_stats(path, collect_top=0)
    return total
