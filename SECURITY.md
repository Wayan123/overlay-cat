# Security Policy

Overlay Cat is a local desktop overlay application. It does not need server credentials, cloud tokens, or administrator/root privileges to run.

## Supported Versions

Security fixes target the current `main` branch until formal releases are created.

## Reporting a Vulnerability

Please open a GitHub issue with a clear reproduction if the issue is not sensitive. For sensitive reports, contact the maintainer privately before publishing exploit details.

## Safety Notes

- Do not commit `.env`, local config, logs, or personal media assets.
- Keep raw videos in `assets/videos/` or `assets/local/`; both are ignored by Git.
- Review PowerShell/BAT scripts before running them, especially autostart installers.
- The Windows/WSL2 launcher runs local project files only and should not be run as administrator.
- Generated frame sequences can be large; use GitHub Releases or Git LFS for public asset packs instead of normal Git history.
