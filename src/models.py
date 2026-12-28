"""Shared data models for DskCleanUp."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Risk(str, Enum):
    SAFE = "safe"
    CAUTION = "caution"
    REPORT = "report"


RISK_LABELS = {
    Risk.SAFE: "Safe",
    Risk.CAUTION: "Caution",
    Risk.REPORT: "Report only",
}


@dataclass(frozen=True)
class Category:
    """A kind of reclaimable data on a Windows disk."""

    key: str
    name: str
    description: str
    risk: Risk
    patterns: tuple[str, ...] = ()
    special: str | None = None
    deletable: bool = True
    default_selected: bool = False


@dataclass(frozen=True)
class Target:
    """A concrete path (or special location) that a scan found."""

    path: str
    kind: str  # "dir" | "file" | "recycle_bin"


@dataclass
class FileEntry:
    path: str
    size: int


@dataclass
class CategoryScan:
    """Aggregated result for one category across all scanned drives."""

    category: Category
    targets: list[Target] = field(default_factory=list)
    file_count: int = 0
    total_bytes: int = 0
    errors: int = 0
    top_files: list[FileEntry] = field(default_factory=list)
    note: str | None = None


@dataclass
class DiskInfo:
    drive: str
    mountpoint: str
    fstype: str
    total: int
    used: int
    free: int
    percent: float


@dataclass
class DeleteResult:
    mode: str
    freed_bytes: int = 0
    quarantined_bytes: int = 0
    removed_items: int = 0
    errors: int = 0
    quarantine_root: str | None = None


@dataclass
class QuarantineUsage:
    root: str
    total_bytes: int
    file_count: int
    exists: bool
