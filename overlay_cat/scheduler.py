from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging

from .config import ConfigManager
from .events import EventBus


@dataclass(frozen=True)
class ScheduleTrigger:
    time_text: str
    triggered_at: datetime


class TimeScheduler:
    def __init__(self, config: ConfigManager, bus: EventBus, logger: logging.Logger) -> None:
        self._config = config
        self._bus = bus
        self._logger = logger
        self._fired_keys: set[str] = set()
        self._last_trigger_at: datetime | None = None

    def tick(self, now: datetime | None = None) -> None:
        data = self._config.data
        schedule = data["schedule"]
        if not schedule.get("enabled", True):
            return

        now = now or datetime.now()
        current_date = now.strftime("%Y-%m-%d")
        self._fired_keys = {key for key in self._fired_keys if key.startswith(current_date)}

        trigger_window = int(schedule["trigger_window_seconds"])
        cooldown = int(schedule["cooldown_seconds"])
        for time_text in schedule.get("times", []):
            hour, minute = (int(part) for part in time_text.split(":", 1))
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            delta = (now - target).total_seconds()
            key = f"{current_date}:{time_text}"
            if delta < 0 or delta > trigger_window or key in self._fired_keys:
                continue
            if self._last_trigger_at and (now - self._last_trigger_at).total_seconds() < cooldown:
                continue

            self._fired_keys.add(key)
            self._last_trigger_at = now
            trigger = ScheduleTrigger(time_text=time_text, triggered_at=now)
            self._logger.info("Schedule trigger fired: %s", time_text)
            self._bus.emit("schedule.trigger", trigger)
