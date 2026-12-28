"""Enumerate local fixed disks and their usage."""

from __future__ import annotations

import os

import psutil

from .models import DiskInfo


def list_fixed_disks() -> list[DiskInfo]:
    """Return mounted local fixed disks (skips removable and optical media)."""
    disks: list[DiskInfo] = []
    for part in psutil.disk_partitions(all=False):
        opts = getattr(part, "opts", "") or ""
        if "cdrom" in opts or "removable" in opts:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        drive = os.path.splitdrive(part.mountpoint)[0].upper() or part.mountpoint
        disks.append(
            DiskInfo(
                drive=drive,
                mountpoint=part.mountpoint,
                fstype=part.fstype,
                total=usage.total,
                used=usage.used,
                free=usage.free,
                percent=usage.percent,
            )
        )
    return disks
