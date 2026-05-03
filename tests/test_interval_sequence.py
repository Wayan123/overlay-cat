from __future__ import annotations

from datetime import datetime
import logging
import tempfile
import unittest
from pathlib import Path
from typing import Any

from overlay_cat.config import ConfigManager, DEFAULT_CONFIG
from overlay_cat.events import EventBus
from overlay_cat.interval_sequence import IntervalSequenceRunner
from overlay_cat.scheduler import TimeScheduler


class FakeRoot:
    def __init__(self) -> None:
        self.scheduled: list[tuple[str, int, object]] = []
        self.cancelled: set[str] = set()
        self._next_id = 0

    def after(self, delay_ms: int, callback: object) -> str:
        self._next_id += 1
        after_id = f"after-{self._next_id}"
        self.scheduled.append((after_id, delay_ms, callback))
        return after_id

    def after_cancel(self, after_id: str) -> None:
        self.cancelled.add(after_id)

    def run_next(self) -> int:
        while self.scheduled:
            after_id, delay_ms, callback = self.scheduled.pop(0)
            if after_id in self.cancelled:
                continue
            callback()
            return delay_ms
        raise AssertionError("No scheduled callback")

    def pending_delays(self) -> list[int]:
        return [delay for after_id, delay, _callback in self.scheduled if after_id not in self.cancelled]


class IntervalSequenceTests(unittest.TestCase):
    def make_config(self, updates: dict[str, Any]) -> ConfigManager:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = ConfigManager(Path(tmp.name) / "config.json", logging.getLogger("test"))
        data = DEFAULT_CONFIG | {
            "app": {
                **DEFAULT_CONFIG["app"],
                "interval_sequence": {
                    **DEFAULT_CONFIG["app"]["interval_sequence"],
                    "burst_count": 1,
                    **updates,
                },
            }
        }
        config.save(data)
        return config

    def test_interval_sequence_repeats_forever_by_default(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 3,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
            }
        )
        root = FakeRoot()
        events: list[tuple[str, int]] = []
        bus = EventBus(logging.getLogger("test"))
        bus.on("overlay.show", lambda reason, duration_seconds=None: events.append((reason, int(duration_seconds))))

        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))
        runner.start()

        self.assertEqual(root.run_next(), 0)
        self.assertEqual(events[-1], ("interval:1/forever", 60))
        self.assertEqual(root.pending_delays(), [180_000])

        self.assertEqual(root.run_next(), 180_000)
        self.assertEqual(events[-1], ("interval:2/forever", 60))
        self.assertEqual(root.pending_delays(), [180_000])

        self.assertEqual(root.run_next(), 180_000)
        self.assertEqual(events[-1], ("interval:3/forever", 60))
        self.assertEqual(root.pending_delays(), [180_000])

        self.assertEqual(root.run_next(), 180_000)
        self.assertEqual(events[-1], ("interval:4/forever", 60))
        self.assertTrue(runner.active)

    def test_interval_sequence_can_be_finite_when_repeat_forever_is_disabled(self) -> None:
        config = self.make_config(
            {
                "repeat_forever": False,
                "repeat_count": 3,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
            }
        )
        root = FakeRoot()
        events: list[tuple[str, int]] = []
        bus = EventBus(logging.getLogger("test"))
        bus.on("overlay.show", lambda reason, duration_seconds=None: events.append((reason, int(duration_seconds))))

        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))
        runner.start()

        root.run_next()
        self.assertEqual(events[-1], ("interval:1/3", 60))
        root.run_next()
        self.assertEqual(events[-1], ("interval:2/3", 60))
        root.run_next()
        self.assertEqual(events[-1], ("interval:3/3", 60))
        self.assertFalse(runner.active)

    def test_manual_close_does_not_cancel_pending_interval_by_default(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 3,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
                "cancel_on_manual_close": False,
            }
        )
        root = FakeRoot()
        bus = EventBus(logging.getLogger("test"))
        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))

        runner.start()
        root.run_next()
        self.assertTrue(runner.active)
        self.assertEqual(root.pending_delays(), [180_000])

        runner.on_overlay_closed("manual")

        self.assertTrue(runner.active)
        self.assertEqual(root.pending_delays(), [180_000])

    def test_manual_close_cancels_pending_interval_callbacks(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 3,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
                "cancel_on_manual_close": True,
            }
        )
        root = FakeRoot()
        bus = EventBus(logging.getLogger("test"))
        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))

        runner.start()
        root.run_next()
        self.assertTrue(runner.active)
        self.assertEqual(root.pending_delays(), [180_000])

        runner.on_overlay_closed("manual")

        self.assertFalse(runner.active)
        self.assertEqual(root.pending_delays(), [])

    def test_interval_sequence_splits_one_appearance_into_random_burst_clips(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 5,
                "burst_count": 5,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
            }
        )
        root = FakeRoot()
        events: list[tuple[str, int]] = []
        bus = EventBus(logging.getLogger("test"))
        bus.on("overlay.show", lambda reason, duration_seconds=None: events.append((reason, int(duration_seconds))))
        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))

        runner.start()
        self.assertEqual(root.run_next(), 0)

        self.assertEqual(events[-1], ("interval:1/forever:random:1/5", 12))
        self.assertEqual(root.pending_delays(), [12_000, 24_000, 36_000, 48_000, 180_000])

        self.assertEqual(root.run_next(), 12_000)
        self.assertEqual(events[-1], ("interval:1/forever:random:2/5", 12))
        self.assertEqual(root.run_next(), 24_000)
        self.assertEqual(events[-1], ("interval:1/forever:random:3/5", 12))

    def test_config_change_restarts_interval_mode_with_new_values(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 3,
                "visible_seconds": 60,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
            }
        )
        root = FakeRoot()
        events: list[tuple[str, int]] = []
        bus = EventBus(logging.getLogger("test"))
        bus.on("overlay.show", lambda reason, duration_seconds=None: events.append((reason, int(duration_seconds))))
        runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))

        runner.start()
        root.run_next()
        self.assertEqual(events[-1], ("interval:1/forever", 60))

        config.update(
            {
                "app": {
                    "interval_sequence": {
                        "repeat_count": 2,
                        "visible_seconds": 30,
                        "interval_seconds": 300,
                        "start_delay_seconds": 0,
                    }
                }
            }
        )
        bus.emit("config.changed", config.data)

        self.assertEqual(root.pending_delays(), [0])
        root.run_next()
        self.assertEqual(events[-1], ("interval:1/forever", 30))
        self.assertEqual(root.pending_delays(), [300_000])

    def test_scheduled_and_interval_modes_are_independent(self) -> None:
        config = self.make_config(
            {
                "repeat_count": 1,
                "visible_seconds": 30,
                "interval_seconds": 180,
                "start_delay_seconds": 0,
            }
        )
        config.update(
            {
                "schedule": {
                    **DEFAULT_CONFIG["schedule"],
                    "times": ["12:00"],
                    "cooldown_seconds": 0,
                }
            }
        )
        root = FakeRoot()
        bus = EventBus(logging.getLogger("test"))
        interval_events: list[str] = []
        schedule_events: list[str] = []
        bus.on("overlay.show", lambda reason, duration_seconds=None: interval_events.append(reason))
        bus.on("schedule.trigger", lambda trigger: schedule_events.append(trigger.time_text))

        interval_runner = IntervalSequenceRunner(root, config, bus, logging.getLogger("test"))
        scheduler = TimeScheduler(config, bus, logging.getLogger("test"))

        interval_runner.start()
        root.run_next()
        scheduler.tick(datetime(2026, 4, 29, 12, 0, 5))

        self.assertEqual(interval_events, ["interval:1/forever"])
        self.assertEqual(schedule_events, ["12:00"])


if __name__ == "__main__":
    unittest.main()
