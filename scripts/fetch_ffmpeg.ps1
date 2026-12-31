# Download ffmpeg essentials build into vendor\ffmpeg (git-ignored).
# Run:  powershell -ExecutionPolicy Bypass -File scripts\fetch_ffmpeg.ps1
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$target = Join-Path $root 'vendor\ffmpeg'
$tmp = Join-Path $root '.tmp'
New-Item -ItemType Directory -Force -Path $target, $tmp | Out-Null

$zip = Join-Path $tmp 'ffmpeg-release-essentials.zip'
$url = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'

Write-Host "downloading $url"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing

Write-Host 'extracting ...'
Expand-Archive -Path $zip -DestinationPath $tmp -Force

$buildDir = Get-ChildItem -Path $tmp -Directory -Filter 'ffmpeg-*-essentials_build' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $buildDir) { throw 'ffmpeg build directory not found' }

Copy-Item (Join-Path $buildDir.FullName 'bin\ffmpeg.exe') $target -Force
Copy-Item (Join-Path $buildDir.FullName 'bin\ffprobe.exe') $target -Force
Remove-Item $zip -Force -ErrorAction SilentlyContinue

& (Join-Path $target 'ffmpeg.exe') -version | Select-Object -First 1
Write-Host "ffmpeg ready: $target"
