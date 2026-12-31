# Build dist\video_dl.exe (single file, no console).
# Run:  powershell -ExecutionPolicy Bypass -File scripts\build.ps1
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root
$py = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path (Join-Path $root 'vendor\ffmpeg\ffmpeg.exe'))) {
    throw 'vendor\ffmpeg\ffmpeg.exe missing - run scripts\fetch_ffmpeg.ps1 first'
}

$pyArgs = @(
    '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--noconsole',
    '--name', 'video_dl', '--paths', '.', '--collect-submodules', 'yt_dlp',
    '--add-binary', 'vendor\ffmpeg\ffmpeg.exe;vendor/ffmpeg'
)
$probe = Join-Path $root 'vendor\ffmpeg\ffprobe.exe'
if (Test-Path $probe) {
    $pyArgs += @('--add-binary', 'vendor\ffmpeg\ffprobe.exe;vendor/ffmpeg')
} else {
    Write-Host 'ffprobe.exe not found - packaged without it (only needed for diagnostics)'
}
$pyArgs += 'src\main.py'

& $py @pyArgs

$exe = Join-Path $root 'dist\video_dl.exe'
if (-not (Test-Path $exe)) { throw 'build failed: dist\video_dl.exe not found' }
$sizeMb = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "built: $exe ($sizeMb MB)"

