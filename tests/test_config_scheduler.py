from __future__ import annotations

from datetime import datetime
import logging
import tempfile
import unittest
from pathlib import Path

from overlay_cat.config import ConfigManager, DEFAULT_CONFIG, SAMPLE_MEDIA_SOURCE, parse_schedule_text
from overlay_cat.events import EventBus
from overlay_cat.scheduler import TimeScheduler


class ConfigSchedulerTests(unittest.TestCase):
    def test_parse_schedule_text_sorts_and_filters_invalid_values(self) -> None:
        self.assertEqual(parse_schedule_text("18:00, bad, 12:00, 12:00, 05:30"), ["05:30", "12:00", "18:00"])

    def test_scheduler_fires_once_per_schedule_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config = ConfigManager(config_path, logging.getLogger("test"))
            data = DEFAULT_CONFIG | {
                "schedule": {
                    **DEFAULT_CONFIG["schedule"],
                    "times": ["12:00"],
                    "cooldown_seconds": 0,
                }
            }
            config.save(data)

            fired: list[str] = []
            bus = EventBus(logging.getLogger("test"))
            bus.on("schedule.trigger", lambda trigger: fired.append(trigger.time_text))
            scheduler = TimeScheduler(config, bus, logging.getLogger("test"))

            scheduler.tick(datetime(2026, 4, 29, 12, 0, 5))
            scheduler.tick(datetime(2026, 4, 29, 12, 0, 20))

            self.assertEqual(fired, ["12:00"])

    def test_config_adds_interval_sequence_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text('{"app": {"start_hidden": true}}', encoding="utf-8")

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            interval = data["app"]["interval_sequence"]
            self.assertTrue(interval["enabled"])
            self.assertTrue(interval["repeat_forever"])
            self.assertEqual(interval["repeat_count"], 3)
            self.assertEqual(interval["burst_count"], 3)
            self.assertTrue(interval["randomize_burst"])
            self.assertEqual(interval["visible_seconds"], 60)
            self.assertEqual(interval["interval_seconds"], 180)
            self.assertFalse(interval["cancel_on_manual_close"])
            self.assertEqual(data["media"]["quality"], "1080")
            self.assertEqual(
                data["media"]["sources"],
                [SAMPLE_MEDIA_SOURCE],
            )
            self.assertEqual(data["overlay"]["size_scale"], 1.0)
            self.assertEqual(data["media"]["frame_cache_size"], 12)

    def test_quality_aliases_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text('{"media": {"quality": "1080p"}}', encoding="utf-8")

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            self.assertEqual(data["media"]["quality"], "1080")

    def test_legacy_1k_quality_alias_is_migrated_to_1080(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text('{"media": {"quality": "1k"}}', encoding="utf-8")

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            self.assertEqual(data["media"]["quality"], "1080")
            self.assertNotIn("1k", data["media"]["sources_by_quality"])

    def test_overlay_size_scale_is_limited_to_supported_choices(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text('{"overlay": {"size_scale": "2,5"}}', encoding="utf-8")

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            self.assertEqual(data["overlay"]["size_scale"], 2.5)

    def test_config_load_accepts_utf8_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_bytes(
                b"\xef\xbb\xbf"
                + b'{"app": {"interval_sequence": {"enabled": true, "interval_seconds": 300}}}'
            )

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            self.assertEqual(data["app"]["interval_sequence"]["interval_seconds"], 300)
            self.assertTrue(config_path.exists())
            self.assertFalse((Path(tmp) / "config.invalid.json").exists())

    def test_legacy_startup_sequence_is_migrated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text(
                '{"app": {"startup_sequence": {"repeat_count": 5, "interval_seconds": 300}}}',
                encoding="utf-8",
            )

            config = ConfigManager(config_path, logging.getLogger("test"))
            data = config.load()

            self.assertNotIn("startup_sequence", data["app"])
            self.assertEqual(data["app"]["interval_sequence"]["repeat_count"], 5)
            self.assertEqual(data["app"]["interval_sequence"]["interval_seconds"], 300)


if __name__ == "__main__":
    unittest.main()
