"""Formatting and aggregation helpers for scan results."""

from __future__ import annotations

import pandas as pd

from .models import RISK_LABELS, CategoryScan, Risk


def human_bytes(value: float) -> str:
    """Format a byte count as a short human-readable string."""
    value = float(value)
    if value < 1024:
        return f"{int(value)} B"
    for unit in ("KB", "MB", "GB", "TB", "PB"):
        value /= 1024
        if value < 1024 or unit == "PB":
            return f"{value:.1f} {unit}"
    return f"{value:.1f} PB"


def summary(scans: list[CategoryScan]) -> dict[str, int]:
    """Return byte totals grouped by risk and deletability."""
    totals = {"total": 0, "safe": 0, "caution": 0, "report": 0, "deletable": 0}
    for scan in scans:
        size = scan.total_bytes
        totals["total"] += size
        if not scan.category.deletable:
            totals["report"] += size
        elif scan.category.risk == Risk.SAFE:
            totals["safe"] += size
            totals["deletable"] += size
        elif scan.category.risk == Risk.CAUTION:
            totals["caution"] += size
            totals["deletable"] += size
    return totals


def to_dataframe(scans: list[CategoryScan]) -> pd.DataFrame:
    """Build the overview table shown in the UI."""
    rows = []
    for scan in scans:
        rows.append(
            {
                "category": scan.category.name,
                "files": scan.file_count,
                "size": human_bytes(scan.total_bytes),
                "risk": [RISK_LABELS[scan.category.risk]],
                "deletable": "Yes" if scan.category.deletable else "Report only",
                "key": scan.category.key,
            }
        )
    return pd.DataFrame(rows)
