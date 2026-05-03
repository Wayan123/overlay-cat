# Contributing

Thanks for helping improve Overlay Cat.

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m unittest discover -s tests
```

On Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Pull Request Guidelines

- Keep changes scoped and event-driven; avoid blocking the UI thread.
- Add or update tests for scheduler, config, media selection, and path behavior.
- Do not commit local media, generated full-size frame sequences, logs, virtual environments, or runtime config.
- Prefer small sample assets in Git and large asset packs in GitHub Releases.
