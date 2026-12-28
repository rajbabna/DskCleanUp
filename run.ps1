# One-click launcher for DskCleanUp.
# Creates the virtual environment, shows a dependency checklist, installs
# anything missing (from vendor\wheels first, then online), and starts the app.

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root

$python = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host 'Creating virtual environment in .venv ...'
    python -m venv .venv
}

$requirements = Join-Path $root 'requirements.txt'
if (-not (Test-Path -LiteralPath $requirements)) {
    Write-Host 'Creating requirements.txt ...'
    @('streamlit>=1.57', 'psutil>=5.9', 'pandas>=2.0') |
        Set-Content -LiteralPath $requirements -Encoding utf8
}

$wheels = Join-Path $root 'vendor\wheels'
$required = @(
    @{ Module = 'streamlit'; Purpose = 'Web UI framework' },
    @{ Module = 'psutil';    Purpose = 'Disk and volume enumeration' },
    @{ Module = 'pandas';    Purpose = 'Results tables and formatting' }
)

Write-Host ''
Write-Host 'Dependency checklist:'
$missing = @()
foreach ($dep in $required) {
    & $python -c "import $($dep.Module)" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host ("  [x] {0,-9} - {1}" -f $dep.Module, $dep.Purpose)
    }
    else {
        Write-Host ("  [ ] {0,-9} - {1} (missing)" -f $dep.Module, $dep.Purpose)
        $missing += $dep.Module
    }
}
Write-Host ''

if ($missing.Count -gt 0) {
    $installArgs = @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check')
    if (Test-Path -LiteralPath $wheels) {
        Write-Host 'Installing from local wheel bundle (vendor\wheels) ...'
        $installArgs += @('--find-links', $wheels)
    }
    else {
        Write-Host 'Installing from PyPI ...'
    }
    $installArgs += @('-r', $requirements)
    & $python @installArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Dependency installation failed. See the messages above.'
        exit 1
    }
}

Write-Host 'Starting DskCleanUp ...'
Write-Host 'The app opens at http://localhost:8501 (press Ctrl+C to stop).'
& $python -m streamlit run app.py
