"""Runtime dependency checks and installer helpers.

Kept free of third-party imports so the app can load it even when required
packages are missing, then render a checklist for the user.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = PROJECT_ROOT / "vendor" / "wheels"
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"


@dataclass(frozen=True)
class Dep:
    import_name: str
    package: str
    purpose: str


REQUIRED: tuple[Dep, ...] = (
    Dep("streamlit", "streamlit", "Web UI framework"),
    Dep("psutil", "psutil", "Disk and volume enumeration"),
    Dep("pandas", "pandas", "Results tables and formatting"),
)

_DEFAULT_REQUIREMENTS = "streamlit>=1.57\npsutil>=5.9\npandas>=2.0\n"


def is_installed(dep: Dep) -> bool:
    try:
        return importlib.util.find_spec(dep.import_name) is not None
    except (ImportError, ValueError):
        return False


def statuses() -> list[dict]:
    """Return a checklist row per required dependency."""
    return [
        {
            "module": dep.import_name,
            "package": dep.package,
            "purpose": dep.purpose,
            "installed": is_installed(dep),
        }
        for dep in REQUIRED
    ]


def missing_packages() -> list[str]:
    return [dep.package for dep in REQUIRED if not is_installed(dep)]


def all_installed() -> bool:
    return not missing_packages()


def vendor_available() -> bool:
    """True when a local wheel bundle exists that pip can install from offline."""
    return VENDOR_DIR.is_dir() and any(VENDOR_DIR.glob("*.whl"))


def ensure_requirements_file() -> Path:
    """Create requirements.txt with the default pins if it is missing."""
    if not REQUIREMENTS_FILE.exists():
        REQUIREMENTS_FILE.write_text(_DEFAULT_REQUIREMENTS, encoding="utf-8")
    return REQUIREMENTS_FILE


def install(packages: list[str] | None = None, use_vendor: bool = True) -> tuple[bool, str]:
    """Install the given (or missing) packages into the running interpreter.

    Local wheels in ``vendor/wheels`` are preferred; if a matching wheel is not
    present pip falls back to downloading from PyPI.
    """
    targets = packages if packages is not None else missing_packages()
    if not targets:
        return True, "All dependencies are already installed."

    command = [sys.executable, "-m", "pip", "install", "--upgrade"]
    if use_vendor and vendor_available():
        command += ["--find-links", str(VENDOR_DIR)]
    command += targets

    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=False
        )
    except OSError as exc:
        return False, f"Could not start pip: {exc}"

    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode == 0, output.strip()
