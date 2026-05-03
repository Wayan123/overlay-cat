from __future__ import annotations

import logging
from pathlib import Path
import tempfile
import unittest

from overlay_cat.config import ConfigManager
from overlay_cat.overlay.media import create_frame_source
from overlay_cat.overlay.media_selector import choose_media_source


class MediaSelectorTests(unittest.TestCase):
    def make_config(
        self,
        sources: list[Path],
        legacy_source: Path,
        fallback_video: Path,
    ) -> ConfigManager:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = ConfigManager(Path(tmp.name) / "config.json", logging.getLogger("test"))
        config.save(
            {
                "media": {
                    "quality": "1080",
                    "sources_by_quality": {
                        "1080": [str(source) for source in sources],
                    },
                    "sources": [str(source) for source in sources],
                    "source": str(legacy_source),
                    "fallback_video": str(fallback_video),
                }
            }
        )
        return config

    def test_random_selector_uses_available_variants_and_avoids_previous_choice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "bersih1.json"
            second = root / "bersih2.json"
            missing = root / "missing_variant.json"
            legacy = root / "legacy.json"
            fallback = root / "fallback.mp4"
            first.write_text("{}", encoding="utf-8")
            second.write_text("{}", encoding="utf-8")
            legacy.write_text("{}", encoding="utf-8")

            config = self.make_config([first, missing, second], legacy, fallback)
            choice = choose_media_source(config, logging.getLogger("test"), previous_path=first)

            self.assertEqual(choice.path, second)

    def test_selector_falls_back_to_legacy_source_when_variants_are_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "missing.json"
            legacy = root / "legacy.json"
            fallback = root / "fallback.mp4"
            legacy.write_text("{}", encoding="utf-8")

            config = self.make_config([missing], legacy, fallback)
            choice = choose_media_source(config, logging.getLogger("test"))

            self.assertEqual(choice.path, legacy)

    def test_selector_uses_requested_quality_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            default_1080 = root / "default_1080.json"
            two_k = root / "two_k.json"
            legacy = root / "legacy.json"
            fallback = root / "fallback.mp4"
            default_1080.write_text("{}", encoding="utf-8")
            two_k.write_text("{}", encoding="utf-8")
            legacy.write_text("{}", encoding="utf-8")

            config = self.make_config([default_1080], legacy, fallback)
            config.update(
                {
                    "media": {
                        "quality": "2k",
                        "sources_by_quality": {
                            "1080": [str(default_1080)],
                            "2k": [str(two_k)],
                        },
                    }
                }
            )

            choice = choose_media_source(config, logging.getLogger("test"))

            self.assertEqual(choice.path, two_k)

    def test_frame_source_applies_overlay_size_scale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            fallback = root / "fallback.mp4"
            config = self.make_config([manifest], manifest, fallback)
            config.update({"overlay": {"width": 200, "size_scale": 2.5}})

            source = create_frame_source(config, logging.getLogger("test"))

            self.assertEqual(getattr(source, "target_width"), 500)


if __name__ == "__main__":
    unittest.main()
