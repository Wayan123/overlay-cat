$ErrorActionPreference = "Stop"

$StartupDir = [Environment]::GetFolderPath("Startup")
$Target = Join-Path $StartupDir "OverlayCat.vbs"

if (Test-Path $Target) {
  Remove-Item $Target
}

Write-Host "Removed Windows autostart launcher:"
Write-Host $Target
