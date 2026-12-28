"""Definitions of the Windows junk categories the app scans.

Patterns may use environment variables (``%TEMP%``) and glob wildcards
(``*``). They are expanded at scan time and filtered to the drives the user
selected.
"""

from __future__ import annotations

from .models import Category, Risk

CATEGORIES: tuple[Category, ...] = (
    Category(
        key="user_temp",
        name="User temp files",
        description="Temporary files created by your apps in %TEMP% and LocalAppData\\Temp.",
        risk=Risk.SAFE,
        patterns=(r"%TEMP%", r"%LOCALAPPDATA%\Temp"),
        default_selected=True,
    ),
    Category(
        key="system_temp",
        name="Windows temp files",
        description="The machine-wide Windows temp folder. May require administrator rights.",
        risk=Risk.CAUTION,
        patterns=(r"%WINDIR%\Temp",),
    ),
    Category(
        key="browser_cache",
        name="Browser caches",
        description="Cached web content for Chrome, Edge, Brave and Firefox. Browsers rebuild it.",
        risk=Risk.CAUTION,
        patterns=(
            r"%LOCALAPPDATA%\Google\Chrome\User Data\*\Cache",
            r"%LOCALAPPDATA%\Google\Chrome\User Data\*\Code Cache",
            r"%LOCALAPPDATA%\Google\Chrome\User Data\*\GPUCache",
            r"%LOCALAPPDATA%\Microsoft\Edge\User Data\*\Cache",
            r"%LOCALAPPDATA%\Microsoft\Edge\User Data\*\Code Cache",
            r"%LOCALAPPDATA%\Microsoft\Edge\User Data\*\GPUCache",
            r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\*\Cache",
            r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\*\Code Cache",
            r"%LOCALAPPDATA%\Mozilla\Firefox\Profiles\*\cache2",
        ),
    ),
    Category(
        key="thumbnail_cache",
        name="Thumbnail & icon cache",
        description="Explorer thumbnail and icon databases. Windows regenerates them on demand.",
        risk=Risk.SAFE,
        patterns=(
            r"%LOCALAPPDATA%\Microsoft\Windows\Explorer\thumbcache_*.db",
            r"%LOCALAPPDATA%\Microsoft\Windows\Explorer\iconcache_*.db",
        ),
        default_selected=True,
    ),
    Category(
        key="windows_update_cache",
        name="Windows Update cache",
        description="Downloaded update packages left in SoftwareDistribution\\Download.",
        risk=Risk.CAUTION,
        patterns=(r"%WINDIR%\SoftwareDistribution\Download",),
    ),
    Category(
        key="delivery_optimization",
        name="Delivery Optimization cache",
        description="Peer-to-peer update content Windows keeps for sharing.",
        risk=Risk.CAUTION,
        patterns=(r"%WINDIR%\SoftwareDistribution\DeliveryOptimization",),
    ),
    Category(
        key="windows_old",
        name="Previous Windows installation (Windows.old)",
        description="Backup of a prior Windows install. Removing it disables roll-back.",
        risk=Risk.CAUTION,
        patterns=(r"%SYSTEMDRIVE%\Windows.old",),
    ),
    Category(
        key="recycle_bin",
        name="Recycle Bin",
        description="Files you deleted that are still held in each drive's Recycle Bin.",
        risk=Risk.CAUTION,
        special="recycle_bin",
    ),
    Category(
        key="logs_dumps",
        name="Logs & crash dumps",
        description="Windows logs, crash dumps, error reports and setup logs.",
        risk=Risk.CAUTION,
        patterns=(
            r"%WINDIR%\Logs",
            r"%LOCALAPPDATA%\CrashDumps",
            r"%WINDIR%\Panther",
            r"%PROGRAMDATA%\Microsoft\Windows\WER\ReportQueue",
            r"%PROGRAMDATA%\Microsoft\Windows\WER\ReportArchive",
        ),
    ),
    Category(
        key="prefetch",
        name="Prefetch data",
        description="App launch traces Windows rebuilds over time. Clearing may slow first launches.",
        risk=Risk.CAUTION,
        patterns=(r"%WINDIR%\Prefetch",),
    ),
    Category(
        key="downloaded_installers",
        name="Downloaded installers",
        description="Setup files (.exe/.msi/.iso) sitting in your Downloads folder.",
        risk=Risk.REPORT,
        patterns=(
            r"%USERPROFILE%\Downloads\*.exe",
            r"%USERPROFILE%\Downloads\*.msi",
            r"%USERPROFILE%\Downloads\*.iso",
        ),
        deletable=False,
    ),
    Category(
        key="large_files",
        name="Large files",
        description="Files above the size threshold found across the selected drives.",
        risk=Risk.REPORT,
        special="large_files",
        deletable=False,
    ),
    Category(
        key="system_artifacts",
        name="System files (pagefile / hiberfil)",
        description="pagefile.sys, hiberfil.sys and swapfile.sys. Managed by Windows; never deleted here.",
        risk=Risk.REPORT,
        special="system_artifacts",
        deletable=False,
    ),
)
