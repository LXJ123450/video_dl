# Bootstrap the local development environment for video_dl.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

if (-not (Test-Path '.venv')) {
    Write-Host 'creating venv ...'
    python -m venv .venv
}

$py = Join-Path $root '.venv\Scripts\python.exe'
& $py -m pip install --upgrade pip
& $py -m pip install -r (Join-Path $root 'requirements.txt')
& $py -m pip install -r (Join-Path $root 'requirements-build.txt')

Write-Host "venv ready: $py"
