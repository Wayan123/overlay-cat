@echo off
setlocal

set "TARGET=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\OverlayCat.vbs"

if exist "%TARGET%" del "%TARGET%"
echo Removed autostart launcher:
echo %TARGET%
