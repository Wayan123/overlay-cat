#!/usr/bin/env sh
set -eu

PROJECT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
PYTHON_BIN="${PYTHON:-python3}"

cd "$PROJECT_ROOT"

"$PYTHON_BIN" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" || {
  echo "Overlay Cat requires Python 3.10 or newer." >&2
  exit 2
}

"$PYTHON_BIN" -m venv .venv
. .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e .

cat <<'MSG'

Overlay Cat installed.

Run:
  scripts/run_overlay.sh

If Tkinter is missing on Linux/WSL2, install the OS package first:
  sudo apt install python3-tk python3-venv libx11-6 libxext6
MSG
