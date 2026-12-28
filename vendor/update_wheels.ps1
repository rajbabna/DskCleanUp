# Re-download the offline wheel bundle for the current Python/platform.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$project = Split-Path -Parent $root
$wheels = Join-Path $root 'wheels'

$python = Join-Path $project '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $python = 'python'
}

New-Item -ItemType Directory -Force -Path $wheels | Out-Null
Write-Host "Downloading wheels into $wheels ..."
& $python -m pip download -r (Join-Path $project 'requirements.txt') `
    -d $wheels --only-binary=:all: --disable-pip-version-check
Write-Host 'Done.'
