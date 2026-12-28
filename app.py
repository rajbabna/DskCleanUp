"""DskCleanUp — Streamlit dashboard to scan Windows disks and reclaim space."""

from __future__ import annotations

import os
import sys
import time

import streamlit as st

from src import deps

st.set_page_config(
    page_title="DskCleanUp — Disk space scanner",
    layout="wide",
)


def _render_dependency_gate() -> None:
    """Show a checklist of required software and offer to install what is missing."""
    st.title("DskCleanUp", anchor=False)
    st.caption("Required software is missing. Install it below to start.")
    checklist = deps.statuses()

    with st.container(border=True):
        st.markdown("**Dependency checklist**")
        for item in checklist:
            icon = (
                ":green[:material/check_circle:]"
                if item["installed"]
                else ":red[:material/cancel:]"
            )
            state = "installed" if item["installed"] else "**missing**"
            st.markdown(
                f"{icon} `{item['package']}` — {item['purpose']} ({state})"
            )

    missing = [item["package"] for item in checklist if not item["installed"]]
    if not missing:
        st.success("All required software is installed.", icon=":material/check_circle:")
        return

    if deps.vendor_available():
        st.caption(f"Offline installer bundle found in `{deps.VENDOR_DIR}`.")
    else:
        st.caption("No local wheel bundle found; the installer will download from PyPI.")

    st.warning("Missing: " + ", ".join(missing), icon=":material/warning:")
    if st.button(
        "Install missing dependencies",
        type="primary",
        icon=":material/download:",
    ):
        with st.status("Installing dependencies…", expanded=True) as status:
            ok, output = deps.install(missing)
            st.code(output[-5000:] or "no output", language="text")
            status.update(
                label="Installed" if ok else "Installation failed",
                state="complete" if ok else "error",
            )
        if ok:
            st.success("Done. Reloading…")
            st.rerun()

    with st.expander("Install manually"):
        st.code(
            f'"{sys.executable}" -m pip install -r "{deps.ensure_requirements_file()}"',
            language="powershell",
        )


# Gate third-party imports so the checklist can render even when they are absent.
if not deps.all_installed():
    _render_dependency_gate()
    st.stop()

import pandas as pd  # noqa: E402

from src import cleaner, disks, report  # noqa: E402
from src.models import RISK_LABELS  # noqa: E402

DEFAULT_QUARANTINE = cleaner.DEFAULT_QUARANTINE

RISK_OPTIONS = ["Safe", "Caution", "Report only"]


@st.cache_data(ttl=5, show_spinner=False)
def load_disks():
    return disks.list_fixed_disks()


def _init_state() -> None:
    defaults = {
        "results": None,
        "scanned_drives": None,
        "scanned_at": None,
        "last_result": None,
        "pending_clean": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _render_drive_cards(disk_list) -> None:
    per_row = 3
    for start in range(0, len(disk_list), per_row):
        chunk = disk_list[start : start + per_row]
        columns = st.columns(len(chunk))
        for column, disk in zip(columns, chunk):
            with column, st.container(border=True):
                st.markdown(f"**{disk.drive}** · {disk.fstype}")
                used_fraction = disk.used / disk.total if disk.total else 0.0
                st.progress(
                    min(max(used_fraction, 0.0), 1.0),
                    text=f"{disk.percent:.0f}% used",
                )
                st.caption(
                    f"{report.human_bytes(disk.free)} free of "
                    f"{report.human_bytes(disk.total)}"
                )


@st.dialog("Confirm cleanup")
def _confirm_clean_dialog() -> None:
    pending = st.session_state.get("pending_clean") or {}
    keys = pending.get("keys", [])
    mode = pending.get("mode", "quarantine")
    results = st.session_state.get("results") or []
    scans = [s for s in results if s.category.key in keys]
    total = sum(s.total_bytes for s in scans)
    names = ", ".join(s.category.name for s in scans) or "nothing"

    st.write(
        f"You are about to clean **{len(scans)}** categor"
        f"{'y' if len(scans) == 1 else 'ies'} ({report.human_bytes(total)}): {names}."
    )
    if mode == "quarantine":
        st.caption(
            "Items are moved to quarantine and can be restored until you empty it. "
            "Space is only reclaimed after the quarantine is emptied."
        )
    else:
        st.warning(
            "Permanent delete cannot be undone.",
            icon=":material/warning:",
        )

    acknowledged = st.checkbox(
        "I have reviewed the selection and want to continue", key="confirm_ack"
    )
    cancel_col, confirm_col = st.columns(2)
    if cancel_col.button("Cancel", width="stretch"):
        st.session_state.pending_clean = None
        st.rerun()
    if confirm_col.button(
        "Confirm", type="primary", width="stretch", disabled=not acknowledged
    ):
        with st.status("Cleaning…", expanded=True) as status:
            bar = st.progress(0.0, text="Starting…")

            def _progress(done: int, total_steps: int, label: str) -> None:
                bar.progress(min(done / total_steps, 1.0), text=f"Cleaning {label}")

            result = cleaner.clean(
                scans, mode, DEFAULT_QUARANTINE, progress=_progress
            )
            status.update(label="Cleanup complete", state="complete", expanded=False)

        cleaned_keys = {s.category.key for s in scans}
        for scan in results:
            if scan.category.key in cleaned_keys:
                scan.total_bytes = 0
                scan.file_count = 0
                scan.targets = []
                scan.top_files = []
        st.session_state.last_result = result
        st.session_state.pending_clean = None
        st.rerun()


@st.dialog("Empty quarantine")
def _empty_quarantine_dialog() -> None:
    usage = cleaner.quarantine_usage()
    st.warning(
        f"This permanently deletes {report.human_bytes(usage.total_bytes)} from "
        f"quarantine and cannot be undone.\n\n{usage.root}",
        icon=":material/warning:",
    )
    acknowledged = st.checkbox("Delete permanently", key="empty_ack")
    cancel_col, empty_col = st.columns(2)
    if cancel_col.button("Cancel", width="stretch"):
        st.session_state.pending_clean = None
        st.rerun()
    if empty_col.button(
        "Empty now", type="primary", width="stretch", disabled=not acknowledged
    ):
        st.session_state.last_result = cleaner.empty_quarantine()
        st.session_state.pending_clean = None
        st.rerun()


def _render_cleanup_tab(results) -> None:
    deletable = [
        s for s in results if s.category.deletable and s.total_bytes > 0
    ]
    if not deletable:
        st.info(
            "No reclaimable categories were found on the scanned drives.",
            icon=":material/check_circle:",
        )
        return

    table = pd.DataFrame(
        [
            {
                "Category": s.category.name,
                "Files": s.file_count,
                "Size": report.human_bytes(s.total_bytes),
                "Risk": [RISK_LABELS[s.category.risk]],
            }
            for s in deletable
        ]
    )
    event = st.dataframe(
        table,
        key="clean_table",
        hide_index=True,
        on_select="rerun",
        selection_mode="multi-row",
        column_config={
            "Category": st.column_config.TextColumn("Category"),
            "Files": st.column_config.NumberColumn("Files", format="%d"),
            "Size": st.column_config.TextColumn("Size"),
            "Risk": st.column_config.MultiselectColumn(
                "Risk",
                options=RISK_OPTIONS,
                color=["green", "orange", "blue"],
            ),
        },
        alt="Reclaimable categories. Select rows to include them in the cleanup.",
    )
    st.caption("Select one or more rows above to include those categories.")

    selected_indices = event.selection.rows
    selected = [deletable[i] for i in selected_indices if i < len(deletable)]
    selected_bytes = sum(s.total_bytes for s in selected)

    mode_label = st.segmented_control(
        "Cleanup mode",
        ["Quarantine (recoverable)", "Delete permanently"],
        default="Quarantine (recoverable)",
        required=True,
        key="clean_mode",
    )
    mode = "permanent" if mode_label == "Delete permanently" else "quarantine"

    if mode == "quarantine":
        st.caption(
            f"Selected items are moved to `{DEFAULT_QUARANTINE}` so you can restore them, "
            "then permanently removed when you empty the quarantine."
        )
    else:
        st.warning(
            "Selected items will be deleted immediately with no way to recover.",
            icon=":material/warning:",
        )

    acknowledged = st.checkbox(
        "I understand what will be removed", key="clean_ack"
    )
    st.markdown(
        f"Selected: **{len(selected)}** categories · "
        f"**{report.human_bytes(selected_bytes)}**"
    )
    if st.button(
        "Clean selected",
        type="primary",
        icon=":material/cleaning_services:",
        disabled=not selected or not acknowledged,
    ):
        st.session_state.pending_clean = {
            "keys": [s.category.key for s in selected],
            "mode": mode,
        }
        _confirm_clean_dialog()


def _render_files_tab(results) -> None:
    info_scans = [
        s for s in results if not s.category.deletable and s.total_bytes > 0
    ]
    if not info_scans:
        st.info(
            "No report-only items found. Enable 'Deep scan' in the sidebar to find large files.",
            icon=":material/info:",
        )
        return

    st.caption(
        "These items are shown for awareness only and are never deleted by this app. "
        "Review them yourself before removing anything."
    )
    for scan in info_scans:
        with st.container(border=True):
            header_col, size_col = st.columns([4, 1])
            header_col.markdown(f"**{scan.category.name}**")
            size_col.markdown(f"**{report.human_bytes(scan.total_bytes)}**")
            st.caption(scan.note or scan.category.description)
            if scan.top_files:
                files = pd.DataFrame(
                    [
                        {"File": entry.path, "Size": report.human_bytes(entry.size)}
                        for entry in scan.top_files
                    ]
                )
                st.dataframe(
                    files,
                    hide_index=True,
                    height=260,
                    column_config={
                        "File": st.column_config.TextColumn("File"),
                        "Size": st.column_config.TextColumn("Size"),
                    },
                    alt=f"Largest files in {scan.category.name}",
                )


def _render_quarantine_tab() -> None:
    usage = cleaner.quarantine_usage()
    with st.container(border=True):
        st.markdown("**Quarantine**")
        st.caption(f"Location: `{usage.root}`")
        metric_col, open_col, empty_col = st.columns([2, 1, 1])
        with metric_col:
            st.metric(
                "Held in quarantine",
                report.human_bytes(usage.total_bytes),
                help="Quarantined data still uses disk space until the quarantine is emptied.",
            )
        with open_col:
            if st.button(
                "Open folder",
                icon=":material/folder_open:",
                disabled=not usage.exists,
                width="stretch",
            ):
                os.startfile(usage.root)  # noqa: S606
        with empty_col:
            if st.button(
                "Empty",
                icon=":material/delete_forever:",
                disabled=not usage.exists,
                width="stretch",
            ):
                _empty_quarantine_dialog()
        if usage.exists and usage.total_bytes > 0:
            st.info(
                "Space is only reclaimed after the quarantine is emptied. "
                "Restore files by copying them out of the quarantine folder first.",
                icon=":material/info:",
            )


def main() -> None:
    _init_state()
    disk_list = load_disks()

    with st.sidebar:
        st.subheader("Scan settings")
        labels = {
            f"{d.drive}  ({report.human_bytes(d.total)} total)": d.drive
            for d in disk_list
        }
        selected_labels = st.multiselect(
            "Drives to scan",
            list(labels.keys()),
            default=list(labels.keys()),
        )
        deep = st.toggle(
            "Deep scan: find large files",
            value=False,
            help="Walks the whole drive to find files above the threshold. Slow on big drives.",
        )
        threshold_mb = st.slider(
            "Large-file threshold (MB)",
            min_value=100,
            max_value=5000,
            value=500,
            step=100,
            disabled=not deep,
        )
        scan_clicked = st.button(
            "Scan selected drives",
            type="primary",
            icon=":material/search:",
            width="stretch",
        )

        st.divider()
        usage = cleaner.quarantine_usage()
        st.caption(
            f"Quarantine: {report.human_bytes(usage.total_bytes)} held"
        )

    if scan_clicked:
        drives_to_scan = [labels[label] for label in selected_labels]
        if not drives_to_scan:
            st.warning("Select at least one drive to scan.", icon=":material/warning:")
        else:
            options = {
                "deep_scan": deep,
                "large_threshold": threshold_mb * 1024 * 1024,
            }
            with st.status("Scanning selected drives…", expanded=True) as status:
                bar = st.progress(0.0, text="Starting…")

                def _progress(done: int, total_steps: int, label: str) -> None:
                    bar.progress(
                        min(done / total_steps, 1.0) if total_steps else 1.0,
                        text=label,
                    )

                from src.scanner import scan

                results = scan(drives_to_scan, options, progress=_progress)
                status.update(
                    label="Scan complete", state="complete", expanded=False
                )
            st.session_state.results = results
            st.session_state.scanned_drives = drives_to_scan
            st.session_state.scanned_at = time.time()
            st.session_state.last_result = None

    st.title("DskCleanUp", anchor=False)
    st.caption(
        "Scan local fixed disks, see what can be reclaimed, and clean up safely."
    )

    if not disk_list:
        st.error(
            "No local fixed drives were detected.", icon=":material/error:"
        )
        return

    st.subheader("Disks")
    _render_drive_cards(disk_list)

    last_result = st.session_state.last_result
    if last_result:
        if last_result.mode == "quarantine":
            st.success(
                f"Moved {report.human_bytes(last_result.quarantined_bytes)} to quarantine. "
                "Empty the quarantine to reclaim the space.",
                icon=":material/check_circle:",
            )
        elif last_result.mode == "empty_quarantine":
            st.success(
                f"Emptied quarantine and freed {report.human_bytes(last_result.freed_bytes)}.",
                icon=":material/check_circle:",
            )
        else:
            st.success(
                f"Freed {report.human_bytes(last_result.freed_bytes)}.",
                icon=":material/check_circle:",
            )
        if last_result.errors:
            st.warning(
                f"{last_result.errors} item(s) could not be removed (in use or access denied).",
                icon=":material/warning:",
            )
        if st.button(
            "Dismiss", icon=":material/close:", type="tertiary"
        ):
            st.session_state.last_result = None
            st.rerun()

    results = st.session_state.results
    if not results:
        st.info(
            "Choose drives in the sidebar and select 'Scan selected drives' to begin.",
            icon=":material/info:",
        )
        return

    totals = report.summary(results)
    scanned = ", ".join(st.session_state.scanned_drives or [])
    st.caption(f"Last scan: {scanned}")

    with st.container(horizontal=True):
        st.metric(
            "Reclaimable now",
            report.human_bytes(totals["deletable"]),
            border=True,
            help="Safe + caution categories that can be cleaned.",
        )
        st.metric("Safe to clean", report.human_bytes(totals["safe"]), border=True)
        st.metric("Needs review", report.human_bytes(totals["caution"]), border=True)
        st.metric(
            "Report-only",
            report.human_bytes(totals["report"]),
            border=True,
            help="Large files and system files, shown for awareness only.",
        )

    st.subheader("Scan results")
    st.dataframe(
        report.to_dataframe(results),
        hide_index=True,
        column_config={
            "category": st.column_config.TextColumn("Category"),
            "files": st.column_config.NumberColumn("Files", format="%d"),
            "size": st.column_config.TextColumn("Size"),
            "risk": st.column_config.MultiselectColumn(
                "Risk",
                options=RISK_OPTIONS,
                color=["green", "orange", "blue"],
            ),
            "deletable": st.column_config.TextColumn("Deletable"),
            "key": None,
        },
        alt="Reclaimable space by category across the scanned drives",
    )

    cleanup_tab, files_tab, quarantine_tab = st.tabs(
        ["Clean up", "Large & old files", "Quarantine"]
    )
    with cleanup_tab:
        _render_cleanup_tab(results)
    with files_tab:
        _render_files_tab(results)
    with quarantine_tab:
        _render_quarantine_tab()

    with st.expander("What is scanned and how deletion is kept safe"):
        st.markdown(
            "- Only fixed local disks are scanned; removable and optical media are skipped.\n"
            "- **Safe** categories are regenerated by Windows or apps. **Caution** items "
            "are usually fine but need administrator rights or disable roll-back.\n"
            "- **Report-only** items (large files, pagefile, hiberfil) are never deleted by this app.\n"
            "- Protected paths (System32, WinSxS, boot files, pagefile/hiberfil) are always refused.\n"
            "- Quarantine is recoverable; empty it to actually reclaim the space."
        )


if __name__ == "__main__":
    main()
