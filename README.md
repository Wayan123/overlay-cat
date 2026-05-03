# Overlay Cat

Overlay Cat is a lightweight desktop overlay app that shows an animated cat on a configurable schedule. It supports fixed clock triggers, interval mode, transparent overlay rendering, and a right-click menu for settings.

The repo is prepared for public use: raw videos, local config, logs, virtual environments, and large generated assets are ignored. A small processed sample asset is included so a fresh clone can run immediately.

## Features

- Fixed-time scheduler, for example `12:00`, `15:00`, `18:00`
- Interval mode, for example every 3 or 5 minutes
- Transparent always-on-top overlay
- Native Windows/WSL2 renderer for clean alpha playback
- Tk fallback for Linux, macOS, and non-native environments
- Right-click menu for close, pause, settings, schedule, quality, and size options
- JSON config with validation and automatic reload
- Rotating local logs

## Quick Start

```bash
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
scripts/install.sh
scripts/run_overlay.sh
```

Windows PowerShell:

```powershell
git clone https://github.com/Wayan123/overlay-cat.git
cd overlay-cat
.\scripts\install.ps1
.\scripts\run_overlay_windows.ps1
```

WSL2 from Windows:

```bat
scripts\run_overlay_wsl.bat
```

Detailed Linux, WSL2, Windows, and macOS setup is in [docs/INSTALL.md](docs/INSTALL.md).

## Project Layout

```text
overlay_cat/              Python package
  overlay/                Windowing, media playback, monitor placement
  ui/                     Tk settings dialog
assets/
  processed/              Versioned sample + local generated frame sequences
  videos/                 Local raw videos, ignored by Git
config/                   Example config + ignored runtime config
docs/                     Install and asset documentation
scripts/                  Install, run, and autostart launchers
tests/                    Unit tests for config, scheduler, media selection
tools/                    Local media preprocessing utilities
```

## Config

Runtime config lives at `config/config.json` and is ignored by Git. The app creates it on first run. Use [config/config.example.json](config/config.example.json) as the public reference.

Useful environment variables:

- `OVERLAY_CAT_PROJECT_ROOT`: override the project root used for assets, scripts, logs, and default config.
- `OVERLAY_CAT_CONFIG`: use a custom config path.

## Assets

The repository includes only `assets/processed/sample_cat_alpha`, a small processed frame sequence. Keep raw videos in `assets/videos/` and generated full-quality sequences in `assets/processed/`; both are ignored except for the sample.

See [docs/ASSETS.md](docs/ASSETS.md) for regenerating transparent frame sequences and publishing large asset packs safely.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m unittest discover -s tests
```

## Security

Overlay Cat does not require admin/root privileges or secrets. Review [SECURITY.md](SECURITY.md) before publishing assets or enabling autostart scripts.

## License

MIT License. See [LICENSE](LICENSE).
