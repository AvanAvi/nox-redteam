# Dot-source this from the project root (. .\scripts\env.ps1) to keep every download inside .cache.
# It changes only the current PowerShell session: nothing is written to the user or system settings.

$sProjectRoot = Split-Path -Parent $PSScriptRoot
$sCache = Join-Path $sProjectRoot ".cache"

$env:UV_CACHE_DIR = Join-Path $sCache "uv-cache"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $sCache "python"
$env:HF_HOME = Join-Path $sCache "hf"
$env:FASTEMBED_CACHE_PATH = Join-Path $sCache "fastembed"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
# models pulled by an "ollama serve" started in this session (quit the Ollama tray app first)
$env:OLLAMA_MODELS = Join-Path $sCache "ollama"
# the default 4096-token window can cut off the start of a long agent prompt without any error
$env:OLLAMA_CONTEXT_LENGTH = "8192"

# a project-local uv (installed with UV_INSTALL_DIR=.cache\uv-bin) is found first in this session only
$sUvBin = Join-Path $sCache "uv-bin"
if ((Test-Path $sUvBin) -and -not ($env:PATH -split ";" -contains $sUvBin)) {
  $env:PATH = "$sUvBin;$env:PATH"
}

Write-Host "Caches point to $sCache for this session."
