from __future__ import annotations

from dataclasses import dataclass
import logging
import random
from pathlib import Path
from typing import Any, Protocol

from ..config import ConfigManager


class RandomSource(Protocol):
    def choice(self, seq: list["MediaChoice"]) -> "MediaChoice":
        ...


@dataclass(frozen=True)
class MediaChoice:
    path: Path
    raw_value: str

    @property
    def is_frame_sequence(self) -> bool:
        return self.path.suffix.lower() == ".json"


def choose_media_source(
    config: ConfigManager,
    logger: logging.Logger,
    previous_path: Path | None = None,
    rng: RandomSource | None = None,
) -> MediaChoice:
    """Select one available media source, preferring configured variants."""

    candidates = _configured_variant_sources(config.data)
    existing = _existing_choices(config, candidates, logger)
    legacy_source = _legacy_media_source(config.data)
    if not existing and legacy_source and legacy_source not in candidates:
        existing = _existing_choices(config, [legacy_source], logger)

    if not existing:
        fallback = str(config.data["media"].get("fallback_video", ""))
        fallback_path = config.resolve_path(fallback)
        if not fallback_path.exists():
            raise FileNotFoundError(f"No available media source. Missing fallback: {fallback_path}")
        existing = [MediaChoice(path=fallback_path, raw_value=fallback)]

    pool = existing
    if previous_path is not None and len(existing) > 1:
        previous_resolved = previous_path.resolve()
        pool = [choice for choice in existing if choice.path.resolve() != previous_resolved]
        if not pool:
            pool = existing

    random_source = rng or random
    choice = random_source.choice(pool)
    logger.info("Selected media variant: %s", choice.raw_value)
    return choice


def _configured_variant_sources(data: dict[str, Any]) -> list[str]:
    media = data.get("media", {})
    values: list[str] = []
    quality = str(media.get("quality", "1080")).strip().lower()
    if quality in {"1k", "default", "1", "1000", "1024"}:
        quality = "1080"
    sources_by_quality = media.get("sources_by_quality", {})
    raw_sources = []
    if isinstance(sources_by_quality, dict):
        raw_sources = sources_by_quality.get(quality, []) or sources_by_quality.get("1080", [])
    if not raw_sources:
        raw_sources = media.get("sources", [])
    if isinstance(raw_sources, str):
        raw_sources = [raw_sources]

    if isinstance(raw_sources, list):
        values.extend(str(item).strip() for item in raw_sources if str(item).strip())

    unique: list[str] = []
    for value in values:
        if value not in unique:
            unique.append(value)
    return unique or ([legacy] if (legacy := _legacy_media_source(data)) else [])


def _legacy_media_source(data: dict[str, Any]) -> str:
    return str(data.get("media", {}).get("source", "")).strip()


def _existing_choices(
    config: ConfigManager,
    candidates: list[str],
    logger: logging.Logger,
) -> list[MediaChoice]:
    existing: list[MediaChoice] = []
    for candidate in candidates:
        path = config.resolve_path(candidate)
        if path.exists():
            existing.append(MediaChoice(path=path, raw_value=candidate))
        else:
            logger.debug("Media variant skipped because file is missing: %s", path)
    return existing
