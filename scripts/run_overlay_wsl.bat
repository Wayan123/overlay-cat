@echo off
setlocal

set "WIN_PROJECT=%~dp0.."
for /f "usebackq delims=" %%i in (`wsl.exe wslpath -a "%WIN_PROJECT%"`) do set "WSL_PROJECT=%%i"

wsl.exe -e bash -lc "cd '%WSL_PROJECT%' && if [ -x .venv/bin/python ]; then .venv/bin/python -m overlay_cat; else python3 -m overlay_cat; fi"
