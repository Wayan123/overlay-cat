from __future__ import annotations

import logging
import tkinter as tk
from typing import Any

import numpy as np
from PIL import Image, ImageTk

from ..config import ConfigManager
from ..events import EventBus
from ..scheduler import ScheduleTrigger
from .media import FrameSource, create_frame_source
from .monitors import Monitor, get_monitors
from .native_windows import NativeWindowsOverlay, should_use_native_windows
from .platform_window import set_click_through, set_x11_window_shape


class OverlayWindow:
    def __init__(
        self,
        root: tk.Tk,
        config: ConfigManager,
        bus: EventBus,
        logger: logging.Logger,
    ) -> None:
        self.root = root
        self.config = config
        self.bus = bus
        self.logger = logger

        self.window: tk.Toplevel | None = None
        self.label: tk.Label | None = None
        self.menu: tk.Menu | None = None
        self.source: FrameSource | None = None
        self.native_overlay = NativeWindowsOverlay(config, logger)
        self.native_poll_after_id: str | None = None
        self._last_tk_media_path = None
        self.photo: ImageTk.PhotoImage | None = None
        self.close_after_id: str | None = None
        self.drag_start: tuple[int, int] | None = None
        self._last_size: tuple[int, int] | None = None
        self._shape_cache: dict[tuple[int, int, int, int], bytes] = {}
        self._shape_status_logged = False

        self.bus.on("schedule.trigger", self.show_from_schedule)
        self.bus.on("overlay.show", self.show)
        self.bus.on("overlay.hide", self.hide)
        self.bus.on("config.changed", self.on_config_changed)
        self.root.after(10, self._drain_frames)

    def show_from_schedule(self, trigger: ScheduleTrigger) -> None:
        self.show(reason=f"schedule:{trigger.time_text}")

    def show(self, reason: str = "manual", duration_seconds: int | None = None) -> None:
        duration = self._resolve_duration(duration_seconds)
        if should_use_native_windows(self.config) and self.native_overlay.available():
            if self._show_native(reason, duration):
                return
            self.logger.warning("Falling back to Tk overlay renderer")

        self._ensure_window()
        if self.window is None:
            return

        self._cancel_auto_close()
        self._stop_source()
        self.source = create_frame_source(self.config, self.logger, previous_path=self._last_tk_media_path)
        self._last_tk_media_path = self.source.source_path
        self.source.start()

        self.window.deiconify()
        self.window.lift()
        self.window.attributes("-topmost", bool(self.config.data["overlay"].get("always_on_top", True)))
        self._apply_window_options()
        self._schedule_auto_close(duration)
        self.logger.info("Overlay shown: %s", reason)

    def hide(self, reason: str = "manual") -> None:
        self._cancel_native_poll()
        self.native_overlay.hide()
        self._cancel_auto_close()
        self._stop_source()
        if self.window is not None:
            self.window.withdraw()
        if reason == "manual":
            self.bus.emit("overlay.closed", reason)
        self.logger.info("Overlay hidden")

    def hide_manual(self) -> None:
        self.hide(reason="manual")

    def toggle_pause(self) -> None:
        if self.source is None:
            return
        if self.source.paused:
            self.source.resume()
            self.logger.info("Overlay playback resumed")
        else:
            self.source.pause()
            self.logger.info("Overlay playback paused")

    def quit_app(self) -> None:
        self.hide()
        self.root.quit()

    def on_config_changed(self, *_: Any) -> None:
        if self.window is not None:
            self._last_size = None
            self._apply_window_options()

    def _show_native(self, reason: str, duration_seconds: int) -> bool:
        self._cancel_auto_close()
        self._stop_source()
        if self.window is not None:
            self.window.withdraw()

        if self.native_overlay.show(reason, duration_seconds):
            self._start_native_poll()
            return True
        return False

    def _ensure_window(self) -> None:
        if self.window is not None:
            return

        color = self.config.data["overlay"]["transparent_color"]
        window = tk.Toplevel(self.root)
        window.withdraw()
        window.overrideredirect(True)
        window.configure(bg=color, bd=0, highlightthickness=0)
        window.attributes("-topmost", True)
        try:
            window.attributes("-transparentcolor", color)
        except tk.TclError:
            self.logger.warning("Transparent color is not supported by this display server")

        label = tk.Label(window, bg=color, bd=0, highlightthickness=0)
        label.pack(fill=tk.BOTH, expand=True)
        label.bind("<Button-3>", self._show_menu)
        label.bind("<Button-2>", self._show_menu)
        label.bind("<ButtonPress-1>", self._start_drag)
        label.bind("<B1-Motion>", self._drag)

        menu = tk.Menu(window, tearoff=False)
        menu.add_command(label="Pause / Resume", command=self.toggle_pause)
        menu.add_command(label="Close Overlay", command=self.hide_manual)
        menu.add_separator()
        menu.add_command(label="Open Settings", command=lambda: self.bus.emit("settings.open"))
        menu.add_command(label="Edit Schedule", command=lambda: self.bus.emit("settings.schedule"))
        menu.add_separator()
        menu.add_command(label="Quit App", command=self.quit_app)

        window.bind("<Button-3>", self._show_menu)
        window.bind("<Escape>", lambda _event: self.hide_manual())
        self.window = window
        self.label = label
        self.menu = menu
        self._apply_window_options()

    def _apply_window_options(self) -> None:
        if self.window is None:
            return
        overlay = self.config.data["overlay"]
        self.window.configure(bg=overlay["transparent_color"])
        if self.label is not None:
            self.label.configure(bg=overlay["transparent_color"])
        self.window.attributes("-topmost", bool(overlay.get("always_on_top", True)))
        try:
            self.window.attributes("-transparentcolor", overlay["transparent_color"])
        except tk.TclError:
            pass
        self.root.update_idletasks()
        set_click_through(int(self.window.winfo_id()), bool(overlay.get("click_through", False)), self.logger)

    def _resolve_duration(self, duration_seconds: int | None = None) -> int:
        if duration_seconds is not None:
            return max(1, int(duration_seconds))
        return max(1, int(self.config.data["schedule"]["display_duration_seconds"]))

    def _schedule_auto_close(self, duration_seconds: int) -> None:
        self.close_after_id = self.root.after(int(duration_seconds) * 1000, lambda: self.hide(reason="auto"))

    def _cancel_auto_close(self) -> None:
        if self.close_after_id:
            try:
                self.root.after_cancel(self.close_after_id)
            except tk.TclError:
                pass
            self.close_after_id = None

    def _start_native_poll(self) -> None:
        self._cancel_native_poll()
        self.native_poll_after_id = self.root.after(500, self._poll_native_overlay)

    def _cancel_native_poll(self) -> None:
        if self.native_poll_after_id:
            try:
                self.root.after_cancel(self.native_poll_after_id)
            except tk.TclError:
                pass
            self.native_poll_after_id = None

    def _poll_native_overlay(self) -> None:
        self.native_poll_after_id = None
        status = self.native_overlay.poll_closed()
        if status == "quit":
            self.root.quit()
            return
        if status == "manual":
            self.bus.emit("overlay.closed", "manual")
            return
        if self.native_overlay.running:
            self._start_native_poll()

    def _stop_source(self) -> None:
        if self.source is not None:
            self.source.stop()
            self.source = None

    def _drain_frames(self) -> None:
        try:
            if self.source is not None and self.label is not None and self.window is not None:
                packet = self.source.latest_frame()
                if packet is not None:
                    frame = self._crop_frame(packet.image)
                    image = self._prepare_frame(frame)
                    self.photo = ImageTk.PhotoImage(image)
                    self.label.configure(image=self.photo)
                    self._position_window(image.width, image.height)
                    self._apply_window_shape(packet.index, frame)
        except Exception:
            self.logger.exception("Failed to render overlay frame")
        finally:
            self.root.after(10, self._drain_frames)

    def _crop_frame(self, image: Image.Image) -> Image.Image:
        if image.mode != "RGBA":
            return image.convert("RGBA")

        overlay = self.config.data["overlay"]
        threshold = int(overlay.get("frame_alpha_threshold", 8))
        padding = int(overlay.get("crop_padding", 12))
        alpha = image.getchannel("A").point(lambda value: 255 if value > threshold else 0)
        bbox = alpha.getbbox()
        if bbox is None:
            return image

        left, top, right, bottom = bbox
        left = max(0, left - padding)
        top = max(0, top - padding)
        right = min(image.width, right + padding)
        bottom = min(image.height, bottom + padding)
        return image.crop((left, top, right, bottom))

    def _prepare_frame(self, image: Image.Image) -> Image.Image:
        overlay = self.config.data["overlay"]
        magic = overlay["transparent_color"]
        threshold = int(overlay.get("frame_alpha_threshold", 8))
        if image.mode != "RGBA":
            image = image.convert("RGBA")

        alpha = image.getchannel("A").point(lambda value: 255 if value > threshold else 0)
        output = Image.new("RGB", image.size, magic)
        output.paste(image.convert("RGB"), mask=alpha)
        return output

    def _apply_window_shape(self, frame_index: int, image: Image.Image) -> None:
        if self.window is None:
            return
        overlay = self.config.data["overlay"]
        if not overlay.get("use_shape_mask", True) or image.mode != "RGBA":
            return

        threshold = int(overlay.get("frame_alpha_threshold", 8))
        key = (frame_index, image.width, image.height, threshold)
        mask_data = self._shape_cache.get(key)
        if mask_data is None:
            alpha = np.asarray(image.getchannel("A"), dtype=np.uint8)
            mask_data = _alpha_to_xbitmap(alpha > threshold)
            if len(self._shape_cache) >= 256:
                self._shape_cache.pop(next(iter(self._shape_cache)))
            self._shape_cache[key] = mask_data

        self.window.update_idletasks()
        applied = False
        for window_id in self._shape_window_ids():
            applied = (
                set_x11_window_shape(
                    window_id=window_id,
                    mask_data=mask_data,
                    width=image.width,
                    height=image.height,
                    logger=self.logger,
                )
                or applied
            )
        if not self._shape_status_logged:
            status = "enabled" if applied else "unavailable"
            self.logger.info("X11 shape transparency %s", status)
            self._shape_status_logged = True

    def _shape_window_ids(self) -> list[int]:
        ids: list[int] = []
        for widget in (self.window, self.label):
            if widget is None:
                continue
            try:
                ids.append(int(widget.winfo_id()))
            except tk.TclError:
                pass

        if self.window is not None:
            try:
                frame_id = str(self.window.tk.call("wm", "frame", self.window._w))
                ids.append(int(frame_id, 0))
            except (tk.TclError, ValueError):
                pass

        unique: list[int] = []
        for window_id in ids:
            if window_id > 0 and window_id not in unique:
                unique.append(window_id)
        return unique

    def _position_window(self, width: int, height: int) -> None:
        if self.window is None:
            return
        if self._last_size == (width, height):
            return
        self._last_size = (width, height)

        overlay = self.config.data["overlay"]
        monitors = get_monitors(self.root, self.logger)
        monitor_index = min(int(overlay["monitor_index"]), len(monitors) - 1)
        monitor = monitors[monitor_index]
        x, y = _anchored_position(
            monitor=monitor,
            width=width,
            height=height,
            anchor=str(overlay["anchor"]),
            margin_x=int(overlay["margin_x"]),
            margin_y=int(overlay["margin_y"]),
        )
        self.window.geometry(f"{width}x{height}{x:+d}{y:+d}")

    def _show_menu(self, event: tk.Event) -> None:
        if self.menu is None:
            return
        self.menu.tk_popup(event.x_root, event.y_root)

    def _start_drag(self, event: tk.Event) -> None:
        self.drag_start = (event.x_root, event.y_root)

    def _drag(self, event: tk.Event) -> None:
        if self.window is None or self.drag_start is None:
            return
        dx = event.x_root - self.drag_start[0]
        dy = event.y_root - self.drag_start[1]
        x = self.window.winfo_x() + dx
        y = self.window.winfo_y() + dy
        self.window.geometry(f"+{x}+{y}")
        self.drag_start = (event.x_root, event.y_root)


def _anchored_position(
    monitor: Monitor,
    width: int,
    height: int,
    anchor: str,
    margin_x: int,
    margin_y: int,
) -> tuple[int, int]:
    if anchor == "bottom_left":
        return monitor.x + margin_x, monitor.y + monitor.height - height - margin_y
    if anchor == "top_right":
        return monitor.x + monitor.width - width - margin_x, monitor.y + margin_y
    if anchor == "top_left":
        return monitor.x + margin_x, monitor.y + margin_y
    if anchor == "center":
        return monitor.x + (monitor.width - width) // 2, monitor.y + (monitor.height - height) // 2
    return monitor.x + monitor.width - width - margin_x, monitor.y + monitor.height - height - margin_y


def _alpha_to_xbitmap(mask: np.ndarray) -> bytes:
    packed = np.packbits(mask, axis=1, bitorder="little")
    row_bytes = (mask.shape[1] + 7) // 8
    padded_row_bytes = ((mask.shape[1] + 15) // 16) * 2
    if padded_row_bytes == row_bytes:
        return packed.tobytes()

    padded = np.zeros((mask.shape[0], padded_row_bytes), dtype=np.uint8)
    padded[:, :row_bytes] = packed
    return padded.tobytes()
