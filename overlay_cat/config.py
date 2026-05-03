from __future__ import annotations

from copy import deepcopy
import json
import logging
import os
from pathlib import Path
import re
import tempfile
from typing import Any


def _project_root() -> Path:
    override = os.environ.get("OVERLAY_CAT_PROJECT_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return Path(__file__).resolve().parent.parent


def _path_from_env(name: str, default: Path) -> Path:
    override = os.environ.get(name)
    if not override:
        return default
    path = Path(override).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


PROJECT_ROOT = _project_root()
CONFIG_PATH = _path_from_env("OVERLAY_CAT_CONFIG", PROJECT_ROOT / "config" / "config.json")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
SAMPLE_MEDIA_SOURCE = "assets/processed/sample_cat_alpha/manifest.json"


DEFAULT_CONFIG: dict[str, Any] = {
    "app": {
        "start_hidden": True,
        "log_level": "INFO",
        "config_poll_ms": 1500,
        "interval_sequence": {
            "enabled": True,
            "repeat_forever": True,
            "repeat_count": 3,
            "burst_count": 3,
            "randomize_burst": True,
            "visible_seconds": 60,
            "interval_seconds": 180,
            "repeat_gap_seconds": 120,
            "start_delay_seconds": 1,
            "cancel_on_manual_close": False,
        },
    },
    "schedule": {
        "enabled": True,
        "times": ["12:00", "15:00", "18:00"],
        "display_duration_seconds": 60,
        "trigger_window_seconds": 60,
        "cooldown_seconds": 60,
    },
    "media": {
        "quality": "1080",
        "sources_by_quality": {
            "720": [
                SAMPLE_MEDIA_SOURCE,
            ],
            "1080": [
                SAMPLE_MEDIA_SOURCE,
            ],
            "2k": [
                SAMPLE_MEDIA_SOURCE,
            ],
        },
        "sources": [
            SAMPLE_MEDIA_SOURCE,
        ],
        "source": SAMPLE_MEDIA_SOURCE,
        "fallback_video": "assets/videos/cat.mp4",
        "loop": True,
        "preload_frames": False,
        "frame_cache_size": 12,
        "target_fps": 24,
    },
    "overlay": {
        "backend": "auto",
        "width": 960,
        "size_scale": 1.0,
        "monitor_index": 0,
        "anchor": "bottom_right",
        "margin_x": 48,
        "margin_y": 48,
        "always_on_top": True,
        "click_through": False,
        "use_shape_mask": True,
        "crop_padding": 12,
        "transparent_color": "#ff00ff",
        "frame_alpha_threshold": 8,
    },
    "background_removal": {
        "enabled": True,
        "preferred": "white",
    },
}


class ConfigError(ValueError):
    pass


class ConfigManager:
    def __init__(self, path: Path, logger: logging.Logger) -> None:
        self.path = path
        self._logger = logger
        self._data = deepcopy(DEFAULT_CONFIG)
        self._mtime_ns: int | None = None

    @property
    def data(self) -> dict[str, Any]:
        return deepcopy(self._data)

    def load(self) -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._data = deepcopy(DEFAULT_CONFIG)
            self.save(self._data)
            return self.data

        try:
            with self.path.open("r", encoding="utf-8-sig") as fh:
                raw = _normalize_legacy_config(json.load(fh))
            self._data = self._validate(_deep_merge(DEFAULT_CONFIG, raw))
            self._mtime_ns = self.path.stat().st_mtime_ns
        except Exception as exc:
            self._logger.exception("Config load failed, falling back to defaults")
            backup = self.path.with_suffix(".invalid.json")
            try:
                self.path.replace(backup)
                self._logger.error("Invalid config moved to %s", backup)
            except OSError:
                self._logger.exception("Failed to move invalid config")
            self._data = deepcopy(DEFAULT_CONFIG)
            self.save(self._data)
            raise ConfigError(f"Invalid config: {exc}") from exc
        return self.data

    def reload_if_changed(self) -> bool:
        if not self.path.exists():
            self.load()
            return True

        mtime = self.path.stat().st_mtime_ns
        if self._mtime_ns is not None and mtime == self._mtime_ns:
            return False
        self.load()
        return True

    def save(self, data: dict[str, Any]) -> None:
        validated = self._validate(_deep_merge(DEFAULT_CONFIG, data))
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=self.path.parent,
            prefix=".config.",
            suffix=".json",
            delete=False,
        ) as fh:
            json.dump(validated, fh, indent=2)
            fh.write("\n")
            temp_name = fh.name

        Path(temp_name).replace(self.path)
        self._data = validated
        self._mtime_ns = self.path.stat().st_mtime_ns
        self._logger.info("Config saved: %s", self.path)

    def update(self, updates: dict[str, Any]) -> dict[str, Any]:
        data = _deep_merge(self._data, updates)
        self.save(data)
        return self.data

    def resolve_path(self, value: str | Path) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return PROJECT_ROOT / path

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        app = data.setdefault("app", {})
        app["config_poll_ms"] = _positive_int(
            app.get("config_poll_ms"),
            DEFAULT_CONFIG["app"]["config_poll_ms"],
            minimum=500,
            maximum=60_000,
        )
        interval = app.setdefault("interval_sequence", {})
        interval["repeat_forever"] = bool(interval.get("repeat_forever", True))
        interval["repeat_count"] = _positive_int(
            interval.get("repeat_count"),
            DEFAULT_CONFIG["app"]["interval_sequence"]["repeat_count"],
            minimum=1,
            maximum=20,
        )
        interval["burst_count"] = _positive_int(
            interval.get("burst_count"),
            DEFAULT_CONFIG["app"]["interval_sequence"]["burst_count"],
            minimum=1,
            maximum=20,
        )
        interval["randomize_burst"] = bool(interval.get("randomize_burst", True))
        interval["visible_seconds"] = _positive_int(
            interval.get("visible_seconds"),
            DEFAULT_CONFIG["app"]["interval_sequence"]["visible_seconds"],
            minimum=1,
            maximum=3600,
        )
        interval["interval_seconds"] = _positive_int(
            interval.get("interval_seconds"),
            DEFAULT_CONFIG["app"]["interval_sequence"]["interval_seconds"],
            minimum=60,
            maximum=86_400,
        )
        interval["repeat_gap_seconds"] = _positive_int(
            interval.get("repeat_gap_seconds"),
            max(0, interval["interval_seconds"] - interval["visible_seconds"]),
            minimum=0,
            maximum=3600,
        )
        interval["start_delay_seconds"] = _positive_int(
            interval.get("start_delay_seconds"),
            DEFAULT_CONFIG["app"]["interval_sequence"]["start_delay_seconds"],
            minimum=0,
            maximum=3600,
        )
        interval["cancel_on_manual_close"] = bool(interval.get("cancel_on_manual_close", False))
        app.pop("startup_sequence", None)

        schedule = data.setdefault("schedule", {})
        schedule["times"] = _validate_times(schedule.get("times", []))
        schedule["display_duration_seconds"] = _positive_int(
            schedule.get("display_duration_seconds"),
            DEFAULT_CONFIG["schedule"]["display_duration_seconds"],
            minimum=1,
            maximum=3600,
        )
        schedule["trigger_window_seconds"] = _positive_int(
            schedule.get("trigger_window_seconds"),
            DEFAULT_CONFIG["schedule"]["trigger_window_seconds"],
            minimum=1,
            maximum=600,
        )
        schedule["cooldown_seconds"] = _positive_int(
            schedule.get("cooldown_seconds"),
            DEFAULT_CONFIG["schedule"]["cooldown_seconds"],
            minimum=0,
            maximum=3600,
        )

        overlay = data.setdefault("overlay", {})
        overlay["backend"] = str(overlay.get("backend") or "native_windows")
        if overlay["backend"] not in {"auto", "native_windows", "tk", "tkinter"}:
            overlay["backend"] = "native_windows"
        overlay["width"] = _positive_int(overlay.get("width"), 420, minimum=120, maximum=1600)
        overlay["size_scale"] = _scale_value(
            overlay.get("size_scale"),
            DEFAULT_CONFIG["overlay"]["size_scale"],
        )
        overlay["monitor_index"] = _positive_int(
            overlay.get("monitor_index"),
            0,
            minimum=0,
            maximum=32,
        )
        overlay["margin_x"] = _positive_int(overlay.get("margin_x"), 48, minimum=0, maximum=4000)
        overlay["margin_y"] = _positive_int(overlay.get("margin_y"), 48, minimum=0, maximum=4000)
        overlay["anchor"] = str(overlay.get("anchor") or "bottom_right")
        if overlay["anchor"] not in {"bottom_right", "bottom_left", "top_right", "top_left", "center"}:
            overlay["anchor"] = "bottom_right"
        overlay["transparent_color"] = _hex_color(
            overlay.get("transparent_color"),
            DEFAULT_CONFIG["overlay"]["transparent_color"],
        )
        overlay["frame_alpha_threshold"] = _positive_int(
            overlay.get("frame_alpha_threshold"),
            8,
            minimum=0,
            maximum=255,
        )
        overlay["crop_padding"] = _positive_int(
            overlay.get("crop_padding"),
            12,
            minimum=0,
            maximum=512,
        )

        media = data.setdefault("media", {})
        media["quality"] = _quality_value(media.get("quality"), DEFAULT_CONFIG["media"]["quality"])
        media["sources_by_quality"] = _sources_by_quality(
            media.get("sources_by_quality"),
            DEFAULT_CONFIG["media"]["sources_by_quality"],
        )
        media["sources"] = _string_list(
            media.get("sources"),
            media["sources_by_quality"].get(media["quality"], DEFAULT_CONFIG["media"]["sources"]),
        )
        media["source"] = str(media.get("source") or DEFAULT_CONFIG["media"]["source"])
        media["fallback_video"] = str(media.get("fallback_video") or DEFAULT_CONFIG["media"]["fallback_video"])
        media["frame_cache_size"] = _positive_int(
            media.get("frame_cache_size"),
            DEFAULT_CONFIG["media"]["frame_cache_size"],
            minimum=2,
            maximum=96,
        )
        media["target_fps"] = _positive_int(media.get("target_fps"), 24, minimum=1, maximum=120)
        return data


def parse_schedule_text(value: str) -> list[str]:
    parts = [part.strip() for part in value.replace("\n", ",").split(",")]
    return _validate_times([part for part in parts if part])


def _normalize_legacy_config(raw: dict[str, Any]) -> dict[str, Any]:
    app = raw.get("app")
    if isinstance(app, dict) and "startup_sequence" in app and "interval_sequence" not in app:
        app["interval_sequence"] = app["startup_sequence"]
    return raw


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def _validate_times(values: list[Any]) -> list[str]:
    seen: set[str] = set()
    valid: list[str] = []
    for value in values:
        item = str(value).strip()
        if TIME_RE.match(item) and item not in seen:
            seen.add(item)
            valid.append(item)
    return sorted(valid)


def _positive_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(minimum, min(maximum, parsed))


def _string_list(value: Any, default: list[str]) -> list[str]:
    if isinstance(value, str):
        raw_items: list[Any] = [value]
    elif isinstance(value, list):
        raw_items = value
    else:
        raw_items = default

    items: list[str] = []
    for item in raw_items:
        text = str(item).strip()
        if text and text not in items:
            items.append(text)
    return items or list(default)


def _sources_by_quality(value: Any, default: dict[str, list[str]]) -> dict[str, list[str]]:
    if not isinstance(value, dict):
        value = {}

    result: dict[str, list[str]] = {}
    for quality in ("720", "1080", "2k"):
        result[quality] = _string_list(value.get(quality), default[quality])
    return result


def _quality_value(value: Any, default: str) -> str:
    normalized = str(value or default).strip().lower().replace("p", "")
    if normalized in {"default", "1", "1000", "1024", "1k"}:
        return "1080"
    if normalized in {"720", "1080", "2k"}:
        return normalized
    return default


def _scale_value(value: Any, default: float) -> float:
    allowed = (1.0, 1.5, 2.0, 2.5, 3.0)
    try:
        parsed = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        parsed = default
    return min(allowed, key=lambda item: abs(item - parsed))


def _hex_color(value: Any, default: str) -> str:
    text = str(value or default).strip()
    if re.match(r"^#[0-9a-fA-F]{6}$", text):
        return text.lower()
    return default
