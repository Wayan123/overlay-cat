from __future__ import annotations

import logging
from pathlib import Path
import platform
import shutil
import subprocess
import time

from ..config import ConfigManager, PROJECT_ROOT
from .media_selector import choose_media_source


MANUAL_CLOSE_EXIT_CODE = 10
QUIT_APP_EXIT_CODE = 11


class NativeWindowsOverlay:
    def __init__(self, config: ConfigManager, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger
        self.process: subprocess.Popen[bytes] | None = None
        self._log_handle = None
        self.expected_until = 0.0
        self._last_media_path: Path | None = None

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def available(self) -> bool:
        return _powershell_path() is not None

    def show(self, reason: str, duration_seconds: int) -> bool:
        powershell = _powershell_path()
        if powershell is None:
            return False

        self.hide()
        script_path = PROJECT_ROOT / "scripts" / "native_overlay_windows.ps1"
        if not script_path.exists():
            self.logger.error("Native Windows overlay script is missing: %s", script_path)
            return False
        try:
            media_choice = choose_media_source(self.config, self.logger, previous_path=self._last_media_path)
        except Exception:
            self.logger.exception("No usable media source is available")
            return False

        command = [
            powershell,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            _to_windows_path(script_path),
            "-ProjectRoot",
            _to_windows_path(PROJECT_ROOT),
            "-ConfigPath",
            _to_windows_path(self.config.path),
            "-DurationSeconds",
            str(max(1, int(duration_seconds))),
            "-Reason",
            reason,
            "-MediaSource",
            _to_windows_path(media_choice.path),
        ]

        try:
            log_path = PROJECT_ROOT / "logs" / "native_overlay_windows.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log_handle = log_path.open("ab")
            self.process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=self._log_handle,
                stderr=subprocess.STDOUT,
                close_fds=True,
            )
            time.sleep(0.15)
            code = self.process.poll()
            if code is not None:
                self.logger.error("Native Windows overlay exited during launch: code=%s", code)
                self.process = None
                self._close_log_handle()
                return False
            self.expected_until = time.monotonic() + max(1, int(duration_seconds))
            self._last_media_path = media_choice.path
            self.logger.info("Native Windows overlay started: %s", reason)
            return True
        except Exception:
            self.process = None
            self._close_log_handle()
            self.logger.exception("Failed to start native Windows overlay")
            return False

    def hide(self) -> None:
        if self.process is None:
            return
        if self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            except Exception:
                self.logger.exception("Failed to stop native Windows overlay")
        self.process = None
        self._close_log_handle()
        self.expected_until = 0.0

    def poll_closed(self) -> str | None:
        if self.process is None:
            return None
        code = self.process.poll()
        if code is None:
            return None

        manual = code == MANUAL_CLOSE_EXIT_CODE or (code == 0 and time.monotonic() < (self.expected_until - 1.0))
        status = "quit" if code == QUIT_APP_EXIT_CODE else "manual" if manual else "auto"
        self.logger.info("Native Windows overlay exited: code=%s status=%s", code, status)
        self.process = None
        self._close_log_handle()
        self.expected_until = 0.0
        return status

    def _close_log_handle(self) -> None:
        if self._log_handle is None:
            return
        try:
            self._log_handle.close()
        except OSError:
            pass
        self._log_handle = None


def should_use_native_windows(config: ConfigManager) -> bool:
    backend = str(config.data["overlay"].get("backend", "native_windows")).lower()
    if backend in {"tk", "tkinter"}:
        return False
    if backend == "native_windows":
        return True
    return platform.system() in {"Linux", "Windows"} and _powershell_path() is not None


def _powershell_path() -> str | None:
    for name in ("powershell.exe", "pwsh.exe"):
        found = shutil.which(name)
        if found:
            return found
    if platform.system() == "Windows":
        return shutil.which("powershell") or shutil.which("pwsh")
    return None


def _to_windows_path(path: Path) -> str:
    resolved = str(path.resolve())
    if platform.system() == "Windows":
        return resolved

    if resolved.startswith("/mnt/") and len(resolved) > 6 and resolved[6] == "/":
        drive = resolved[5].upper()
        rest = resolved[7:].replace("/", "\\")
        return f"{drive}:\\{rest}"

    try:
        output = subprocess.check_output(["wslpath", "-w", resolved], text=True, stderr=subprocess.DEVNULL)
        return output.strip()
    except Exception:
        return resolved
