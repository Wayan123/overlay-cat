$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$StartupDir = [Environment]::GetFolderPath("Startup")
$Target = Join-Path $StartupDir "OverlayCat.vbs"
$Runner = Join-Path $ProjectRoot "scripts\run_overlay_windows.ps1"

$Command = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File ""$Runner"""
$Content = @"
Set shell = CreateObject("WScript.Shell")
shell.Run "$Command", 0, False
"@

Set-Content -Path $Target -Value $Content -Encoding ASCII
Write-Host "Installed Windows autostart launcher:"
Write-Host $Target
