# Offline dependency bundle

`vendor/wheels/` contains pre-downloaded Python wheels for every package this
app needs (direct and transitive), so missing dependencies can be installed
without an internet connection.

- Wheels are built for **Windows x64 / CPython 3.11** (`win_amd64`). Re-run the
  refresh script on another Python version or platform.
- Total size is roughly 85 MB (35 wheels).

## How it is used

- `run.ps1` installs with `--find-links vendor\wheels` when the folder exists.
- The in-app dependency checklist (shown when a package is missing) offers an
  **Install missing dependencies** button that also prefers this folder.
- Manual install:

  ```powershell
  .\.venv\Scripts\python.exe -m pip install --find-links vendor\wheels -r requirements.txt
  ```

Pip uses a local wheel when a matching one is present and falls back to PyPI for
anything missing, so the bundle does not have to be complete to work online.

## Refresh the bundle

```powershell
.\vendor\update_wheels.ps1
```
