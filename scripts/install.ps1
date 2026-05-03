$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

function Invoke-ProjectPython {
  param([string[]]$Arguments)

  if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 @Arguments
    return
  }

  if (Get-Command python -ErrorAction SilentlyContinue) {
    & python @Arguments
    return
  }

  throw "Python 3.10+ was not found. Install Python from https://www.python.org/downloads/ and retry."
}

Invoke-ProjectPython @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)")
if ($LASTEXITCODE -ne 0) {
  throw "Overlay Cat requires Python 3.10 or newer."
}

Invoke-ProjectPython @("-m", "venv", ".venv")

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e .

Write-Host ""
Write-Host "Overlay Cat installed."
Write-Host "Run:"
Write-Host "  .\scripts\run_overlay_windows.ps1"
