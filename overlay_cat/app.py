from __future__ import annotations

import logging
import sys
import tkinter as tk

from .config import CONFIG_PATH, ConfigError, ConfigManager, PROJECT_ROOT
from .events import EventBus
from .interval_sequence import IntervalSequenceRunner
from .logging_setup import configure_logging
from .overlay.window import OverlayWindow
from .scheduler import TimeScheduler
from .ui.settings import SettingsDialog


class OverlayApp:
    def __init__(self) -> None:
        bootstrap_logger = logging.getLogger("overlay_cat.bootstrap")
        self.config = ConfigManager(CONFIG_PATH, bootstrap_logger)
        try:
            config_data = self.config.load()
        except ConfigError:
            config_data = self.config.data

        self.logger = configure_logging(PROJECT_ROOT, config_data["app"].get("log_level", "INFO"))
        self.config = ConfigManager(CONFIG_PATH, self.logger)
        self.config.load()

        self.root = tk.Tk()
        self.root.title("Overlay Cat")
        self.root.withdraw()

        self.bus = EventBus(self.logger)
        self.scheduler = TimeScheduler(self.config, self.bus, self.logger)
        self.overlay = OverlayWindow(self.root, self.config, self.bus, self.logger)
        self.settings = SettingsDialog(self.root, self.config, self.bus, self.logger)
        self.interval_sequence = IntervalSequenceRunner(self.root, self.config, self.bus, self.logger)
        self._poll_after_id: str | None = None
        self._shutdown_requested = False

    def run(self) -> None:
        self.logger.info("Overlay Cat started")
        self.root.protocol("WM_DELETE_WINDOW", self.shutdown)
        self._poll()
        self.interval_sequence.start()

        self.root.mainloop()
        self.shutdown()

    def shutdown(self) -> None:
        if self._shutdown_requested:
            return
        self._shutdown_requested = True
        self.interval_sequence.cancel()
        if self._poll_after_id:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        self.bus.emit("overlay.hide")
        self.logger.info("Overlay Cat stopped")
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _poll(self) -> None:
        try:
            if self.config.reload_if_changed():
                self.logger.info("Config reloaded")
                self.bus.emit("config.changed", self.config.data)
            self.scheduler.tick()
        except Exception:
            self.logger.exception("Main poll failed")
        finally:
            poll_ms = int(self.config.data["app"].get("config_poll_ms", 1500))
            self._poll_after_id = self.root.after(max(500, poll_ms), self._poll)


def main() -> int:
    try:
        OverlayApp().run()
        return 0
    except tk.TclError as exc:
        print(f"Overlay Cat failed to start GUI: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Overlay Cat failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
