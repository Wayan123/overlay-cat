@echo off
setlocal

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "TARGET=%STARTUP_DIR%\OverlayCat.vbs"
set "RUNNER=%~dp0run_overlay_wsl.bat"

if not exist "%STARTUP_DIR%" mkdir "%STARTUP_DIR%"

> "%TARGET%" echo Set shell = CreateObject("WScript.Shell")
>> "%TARGET%" echo shell.Run Chr(34^) ^& "%RUNNER%" ^& Chr(34^), 0, False

echo Installed autostart launcher:
echo %TARGET%
echo This launcher starts Overlay Cat through WSL2. For native Windows Python, use scripts\install_autostart_windows.ps1.
