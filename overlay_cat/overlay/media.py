from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from pathlib import Path
import queue
import threading
import time
from typing import Any

import cv2
from PIL import Image

from ..config import ConfigManager
from .media_selector import choose_media_source


@dataclass
class FramePacket:
    image: Image.Image
    index: int


class FrameSource:
    def __init__(self, logger: logging.Logger, source_path: Path | None = None) -> None:
        self._logger = logger
        self.source_path = source_path
        self._queue: queue.Queue[FramePacket] = queue.Queue(maxsize=2)
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._pause.clear()
        self._thread = threading.Thread(target=self._run_guarded, name="overlay-media", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._pause.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def pause(self) -> None:
        self._pause.set()

    def resume(self) -> None:
        self._pause.clear()

    @property
    def paused(self) -> bool:
        return self._pause.is_set()

    def latest_frame(self) -> FramePacket | None:
        latest: FramePacket | None = None
        while True:
            try:
                latest = self._queue.get_nowait()
            except queue.Empty:
                return latest

    def _put_frame(self, packet: FramePacket) -> None:
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
        try:
            self._queue.put_nowait(packet)
        except queue.Full:
            pass

    def _run_guarded(self) -> None:
        try:
            self._run()
        except Exception:
            self._logger.exception("Media source stopped after an error")

    def _run(self) -> None:
        raise NotImplementedError


class FrameSequenceSource(FrameSource):
    def __init__(
        self,
        manifest_path: Path,
        target_width: int,
        fallback_fps: int,
        loop: bool,
        logger: logging.Logger,
    ) -> None:
        super().__init__(logger, manifest_path)
        self.manifest_path = manifest_path
        self.target_width = target_width
        self.fallback_fps = fallback_fps
        self.loop = loop

    def _run(self) -> None:
        with self.manifest_path.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)

        base_dir = self.manifest_path.parent
        frames = [base_dir / item for item in manifest.get("frames", [])]
        frames = [path for path in frames if path.exists()]
        if not frames:
            raise FileNotFoundError(f"No processed frames listed in {self.manifest_path}")

        fps = float(manifest.get("fps") or self.fallback_fps or 24)
        frame_delay = 1.0 / max(1.0, fps)
        index = 0
        self._logger.info("Using processed frame sequence: %s (%d frames)", self.manifest_path, len(frames))

        while not self._stop.is_set():
            if self._pause.is_set():
                time.sleep(0.05)
                continue

            started = time.perf_counter()
            with Image.open(frames[index]) as frame:
                image = frame.convert("RGBA")
            image = _resize_to_width(image, self.target_width)
            self._put_frame(FramePacket(image=image, index=index))

            index += 1
            if index >= len(frames):
                if not self.loop:
                    break
                index = 0

            elapsed = time.perf_counter() - started
            time.sleep(max(0.001, frame_delay - elapsed))


class VideoFrameSource(FrameSource):
    def __init__(self, video_path: Path, target_width: int, fallback_fps: int, loop: bool, logger: logging.Logger):
        super().__init__(logger, video_path)
        self.video_path = video_path
        self.target_width = target_width
        self.fallback_fps = fallback_fps
        self.loop = loop

    def _run(self) -> None:
        if not self.video_path.exists():
            raise FileNotFoundError(self.video_path)

        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Failed to open video: {self.video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or self.fallback_fps or 24
        frame_delay = 1.0 / max(1.0, float(fps))
        index = 0
        self._logger.warning("Using fallback video without preprocessed alpha: %s", self.video_path)

        try:
            while not self._stop.is_set():
                if self._pause.is_set():
                    time.sleep(0.05)
                    continue

                started = time.perf_counter()
                ok, frame = cap.read()
                if not ok:
                    if not self.loop:
                        break
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    index = 0
                    continue

                rgba = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
                image = Image.fromarray(rgba)
                image = _resize_to_width(image, self.target_width)
                self._put_frame(FramePacket(image=image, index=index))
                index += 1

                elapsed = time.perf_counter() - started
                time.sleep(max(0.001, frame_delay - elapsed))
        finally:
            cap.release()


def create_frame_source(
    config: ConfigManager,
    logger: logging.Logger,
    previous_path: Path | None = None,
) -> FrameSource:
    data = config.data
    media = data["media"]
    overlay = data["overlay"]
    target_width = max(1, int(round(int(overlay["width"]) * float(overlay.get("size_scale", 1.0)))))
    fallback_fps = int(media["target_fps"])
    loop = bool(media.get("loop", True))

    source = choose_media_source(config, logger, previous_path=previous_path)
    if source.is_frame_sequence:
        return FrameSequenceSource(source.path, target_width, fallback_fps, loop, logger)

    return VideoFrameSource(source.path, target_width, fallback_fps, loop, logger)


def _resize_to_width(image: Image.Image, width: int) -> Image.Image:
    if image.width == width:
        return image
    ratio = width / max(1, image.width)
    height = max(1, int(image.height * ratio))
    return image.resize((width, height), Image.Resampling.LANCZOS)
