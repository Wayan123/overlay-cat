# Install

Overlay Cat is designed to run from a local clone. The recommended install mode is editable Python install inside `.venv`, because the app reads local assets, scripts, config, and logs from the project directory.

## Requirements

- Python 3.10 or newer
- Git
- A desktop GUI session
- Tkinter for the Python installation

## Linux

Ubuntu/Debian:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk git libx11-6 libxext6
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
scripts/install.sh
scripts/run_overlay.sh
```

Linux uses the Tk renderer. X11 shape transparency is used when available.

## WSL2

Recommended for Windows users who already work inside WSL2.

Prerequisites:

- Windows 11 or WSLg-enabled Windows 10/11
- Ubuntu or another WSL distro
- PowerShell available from WSL as `powershell.exe`

Inside WSL2:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk git libx11-6 libxext6
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
scripts/install.sh
```

From Windows Explorer or Command Prompt, run:

```bat
scripts\run_overlay_wsl.bat
```

Optional WSL2 login autostart:

```bat
scripts\install_autostart.bat
```

Remove it with:

```bat
scripts\uninstall_autostart.bat
```

## Windows Native Python

Install Python 3.10+ from python.org or Microsoft Store, then run PowerShell:

```powershell
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
.\scripts\install.ps1
.\scripts\run_overlay_windows.ps1
```

Optional native Windows login autostart:

```powershell
.\scripts\install_autostart_windows.ps1
```

Remove it with:

```powershell
.\scripts\uninstall_autostart_windows.ps1
```

## macOS

Install Python 3.10+ with Homebrew or python.org:

```bash
brew install python git
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
scripts/install.sh
scripts/run_overlay.sh
```

macOS runs through the Tk renderer. If your Python build lacks Tkinter, install the python.org build or a Homebrew Python/Tk setup.

## Troubleshooting

- `No module named tkinter`: install the OS Tk package, then recreate `.venv`.
- `No available media source`: ensure `assets/processed/sample_cat_alpha/manifest.json` exists or update `config/config.json` to point to your generated asset.
- Purple/rectangular background on Windows through WSLg: use the default `native_windows`/`auto` backend and start through `scripts\run_overlay_wsl.bat`.
- Autostart does nothing: run the matching run script manually first and check `logs/overlay_cat.log`.
