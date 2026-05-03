from __future__ import annotations

import math
import logging
from typing import Any, Callable, Protocol

from .config import ConfigManager
from .events import EventBus


class AfterRoot(Protocol):
    def after(self, delay_ms: int, callback: Callable[[], None]) -> str:
        ...

    def after_cancel(self, after_id: str) -> None:
        ...


class IntervalSequenceRunner:
    """Runs the non-clock interval mode, independent from fixed-time schedule triggers."""

    def __init__(
        self,
        root: AfterRoot,
        config: ConfigManager,
        bus: EventBus,
        logger: logging.Logger,
    ) -> None:
        self.root = root
        self.config = config
        self.bus = bus
        self.logger = logger
        self._after_ids: list[str] = []
        self._index = 0
        self._active = False
        self._signature: tuple[Any, ...] | None = None

        self.bus.on("config.changed", self.on_config_changed)
        self.bus.on("overlay.closed", self.on_overlay_closed)

    @property
    def active(self) -> bool:
        return self._active

    @property
    def index(self) -> int:
        return self._index

    def start(self) -> None:
        settings = self._settings()
        if not settings.get("enabled", True):
            self.cancel()
            return

        self.cancel()
        self._active = True
        self._index = 0
        self._signature = self._signature_from(settings)
        delay_ms = int(settings.get("start_delay_seconds", 1)) * 1000
        self._schedule(delay_ms, self._run_step)
        self.logger.info("Interval overlay mode scheduled")

    def cancel(self) -> None:
        self._active = False
        for after_id in self._after_ids:
            try:
                self.root.after_cancel(after_id)
            except Exception:
                pass
        self._after_ids.clear()

    def on_config_changed(self, *_: Any) -> None:
        settings = self._settings()
        signature = self._signature_from(settings)
        if signature == self._signature:
            return
        if settings.get("enabled", True):
            self.start()
        else:
            self.cancel()

    def on_overlay_closed(self, reason: str = "manual") -> None:
        settings = self._settings()
        if reason == "manual" and settings.get("cancel_on_manual_close", False):
            self.cancel()
            self.logger.info("Interval overlay mode cancelled by manual close")

    def _run_step(self) -> None:
        if not self._active:
            return

        settings = self._settings()
        if not settings.get("enabled", True):
            self.cancel()
            return

        repeat_forever = bool(settings.get("repeat_forever", True))
        repeat_count = int(settings.get("repeat_count", 3))
        burst_count = int(settings.get("burst_count", 1))
        randomize_burst = bool(settings.get("randomize_burst", True))
        visible_seconds = int(settings.get("visible_seconds", 60))
        interval_seconds = int(settings.get("interval_seconds", 180))

        if not repeat_forever and self._index >= repeat_count:
            self._active = False
            return

        self._index += 1
        total_text = "forever" if repeat_forever else str(repeat_count)
        self._emit_burst(
            burst_index=self._index,
            total_text=total_text,
            visible_seconds=visible_seconds,
            burst_count=burst_count if randomize_burst else 1,
        )

        if repeat_forever or self._index < repeat_count:
            next_delay_seconds = max(visible_seconds + 1, interval_seconds)
            self._schedule(next_delay_seconds * 1000, self._run_step)
        else:
            self._active = False

    def _emit_burst(
        self,
        burst_index: int,
        total_text: str,
        visible_seconds: int,
        burst_count: int,
    ) -> None:
        clip_count = max(1, int(burst_count))
        if clip_count == 1:
            self.bus.emit(
                "overlay.show",
                f"interval:{burst_index}/{total_text}",
                duration_seconds=visible_seconds,
            )
            return

        clip_seconds = max(1, math.ceil(visible_seconds / clip_count))
        for clip_index in range(clip_count):
            delay_seconds = clip_index * clip_seconds
            if delay_seconds >= visible_seconds:
                break
            duration_seconds = max(1, min(clip_seconds, visible_seconds - delay_seconds))
            reason = f"interval:{burst_index}/{total_text}:random:{clip_index + 1}/{clip_count}"
            if clip_index == 0:
                self.bus.emit("overlay.show", reason, duration_seconds=duration_seconds)
            else:
                self._schedule(
                    delay_seconds * 1000,
                    lambda reason=reason, duration_seconds=duration_seconds: self.bus.emit(
                        "overlay.show",
                        reason,
                        duration_seconds=duration_seconds,
                    ),
                )

    def _schedule(self, delay_ms: int, callback: Callable[[], None]) -> None:
        after_id_holder = {"value": ""}

        def run_once() -> None:
            after_id = after_id_holder["value"]
            if after_id in self._after_ids:
                self._after_ids.remove(after_id)
            callback()

        after_id = self.root.after(max(0, int(delay_ms)), run_once)
        after_id_holder["value"] = after_id
        self._after_ids.append(after_id)

    def _settings(self) -> dict[str, Any]:
        return self.config.data["app"]["interval_sequence"]

    @staticmethod
    def _signature_from(settings: dict[str, Any]) -> tuple[Any, ...]:
        return (
            bool(settings.get("enabled", True)),
            bool(settings.get("repeat_forever", True)),
            int(settings.get("repeat_count", 3)),
            int(settings.get("burst_count", 1)),
            bool(settings.get("randomize_burst", True)),
            int(settings.get("visible_seconds", 60)),
            int(settings.get("interval_seconds", 180)),
            int(settings.get("start_delay_seconds", 1)),
            bool(settings.get("cancel_on_manual_close", False)),
        )
