# Dot-source this from the project root (. .\scripts\env.ps1) to keep every download inside .cache.
# It changes only the current PowerShell session: nothing is written to the user or system settings.

$sProjectRoot = Split-Path -Parent $PSScriptRoot
$sCache = Join-Path $sProjectRoot ".cache"

$env:UV_CACHE_DIR = Join-Path $sCache "uv-cache"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $sCache "python"
$env:HF_HOME = Join-Path $sCache "hf"
$env:FASTEMBED_CACHE_PATH = Join-Path $sCache "fastembed"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

# a project-local uv (installed with UV_INSTALL_DIR=.cache\uv-bin) is found first in this session only
$sUvBin = Join-Path $sCache "uv-bin"
if ((Test-Path $sUvBin) -and -not ($env:PATH -split ";" -contains $sUvBin)) {
  $env:PATH = "$sUvBin;$env:PATH"
}

Write-Host "Caches point to $sCache for this session."
