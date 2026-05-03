from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from ..config import ConfigManager, parse_schedule_text
from ..events import EventBus


class SettingsDialog:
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
        self.schedule_entry: ttk.Entry | None = None
        self.vars: dict[str, tk.Variable] = {}

        self.bus.on("settings.open", lambda *_: self.open(False))
        self.bus.on("settings.schedule", lambda *_: self.open(True))

    def open(self, focus_schedule: bool = False) -> None:
        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            if focus_schedule and self.schedule_entry is not None:
                self.schedule_entry.focus_set()
            return

        data = self.config.data
        app = data["app"]
        interval = app["interval_sequence"]
        media = data["media"]
        schedule = data["schedule"]
        overlay = data["overlay"]

        window = tk.Toplevel(self.root)
        window.title("Overlay Cat Settings")
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", self._close)
        self.window = window

        self.vars = {
            "enabled": tk.BooleanVar(value=bool(schedule.get("enabled", True))),
            "times": tk.StringVar(value=", ".join(schedule.get("times", []))),
            "duration": tk.IntVar(value=int(schedule.get("display_duration_seconds", 45))),
            "interval_enabled": tk.BooleanVar(value=bool(interval.get("enabled", True))),
            "interval_forever": tk.BooleanVar(value=bool(interval.get("repeat_forever", True))),
            "interval_count": tk.IntVar(value=int(interval.get("burst_count", interval.get("repeat_count", 3)))),
            "interval_visible": tk.IntVar(value=int(interval.get("visible_seconds", 60))),
            "interval_minutes": tk.StringVar(value=str(max(1, int(interval.get("interval_seconds", 180)) // 60))),
            "quality": tk.StringVar(value=_format_quality(str(media.get("quality", "1080")))),
            "width": tk.IntVar(value=int(overlay.get("width", 420))),
            "size_scale": tk.StringVar(value=_format_scale(float(overlay.get("size_scale", 1.0)))),
            "monitor": tk.IntVar(value=int(overlay.get("monitor_index", 0))),
            "anchor": tk.StringVar(value=str(overlay.get("anchor", "bottom_right"))),
            "margin_x": tk.IntVar(value=int(overlay.get("margin_x", 48))),
            "margin_y": tk.IntVar(value=int(overlay.get("margin_y", 48))),
        }

        frame = ttk.Frame(window, padding=14)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(1, weight=1)

        ttk.Checkbutton(frame, text="Schedule Enabled", variable=self.vars["enabled"]).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 8),
        )
        ttk.Label(frame, text="Trigger Times").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        schedule_entry = ttk.Entry(frame, name="schedule_entry", textvariable=self.vars["times"], width=34)
        self.schedule_entry = schedule_entry
        schedule_entry.grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(frame, text="Duration").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Spinbox(frame, textvariable=self.vars["duration"], from_=1, to=3600, width=8).grid(
            row=2,
            column=1,
            sticky="w",
            pady=4,
        )

        ttk.Separator(frame).grid(row=3, column=0, columnspan=2, sticky="ew", pady=10)

        ttk.Checkbutton(frame, text="Interval Mode", variable=self.vars["interval_enabled"]).grid(
            row=4,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 8),
        )
        ttk.Checkbutton(frame, text="Repeat Forever", variable=self.vars["interval_forever"]).grid(
            row=5,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 8),
        )
        ttk.Label(frame, text="Random Clips").grid(row=6, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Spinbox(frame, textvariable=self.vars["interval_count"], from_=1, to=20, width=8).grid(
            row=6,
            column=1,
            sticky="w",
            pady=4,
        )
        ttk.Label(frame, text="Show Seconds").grid(row=7, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Spinbox(frame, textvariable=self.vars["interval_visible"], from_=1, to=3600, width=8).grid(
            row=7,
            column=1,
            sticky="w",
            pady=4,
        )
        ttk.Label(frame, text="Repeat Every").grid(row=8, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Combobox(
            frame,
            textvariable=self.vars["interval_minutes"],
            values=("3", "5"),
            width=8,
        ).grid(row=8, column=1, sticky="w", pady=4)

        ttk.Separator(frame).grid(row=9, column=0, columnspan=2, sticky="ew", pady=10)

        ttk.Label(frame, text="Quality").grid(row=10, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Combobox(
            frame,
            textvariable=self.vars["quality"],
            values=("720", "1080", "2K"),
            state="readonly",
            width=10,
        ).grid(row=10, column=1, sticky="w", pady=4)

        ttk.Label(frame, text="Width").grid(row=11, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Spinbox(frame, textvariable=self.vars["width"], from_=120, to=1600, increment=20, width=8).grid(
            row=11,
            column=1,
            sticky="w",
            pady=4,
        )
        ttk.Label(frame, text="Size Scale").grid(row=12, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Combobox(
            frame,
            textvariable=self.vars["size_scale"],
            values=("Default", "1.5x", "2x", "2.5x", "3x"),
            state="readonly",
            width=8,
        ).grid(row=12, column=1, sticky="w", pady=4)
        ttk.Label(frame, text="Monitor").grid(row=13, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Spinbox(frame, textvariable=self.vars["monitor"], from_=0, to=32, width=8).grid(
            row=13,
            column=1,
            sticky="w",
            pady=4,
        )
        ttk.Label(frame, text="Anchor").grid(row=14, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Combobox(
            frame,
            textvariable=self.vars["anchor"],
            values=("bottom_right", "bottom_left", "top_right", "top_left", "center"),
            state="readonly",
            width=18,
        ).grid(row=14, column=1, sticky="w", pady=4)

        margin_frame = ttk.Frame(frame)
        margin_frame.grid(row=15, column=1, sticky="w", pady=4)
        ttk.Spinbox(margin_frame, textvariable=self.vars["margin_x"], from_=0, to=4000, width=8).grid(
            row=0,
            column=0,
            padx=(0, 8),
        )
        ttk.Spinbox(margin_frame, textvariable=self.vars["margin_y"], from_=0, to=4000, width=8).grid(row=0, column=1)
        ttk.Label(frame, text="Margin X/Y").grid(row=15, column=0, sticky="w", padx=(0, 10), pady=4)

        actions = ttk.Frame(frame)
        actions.grid(row=16, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(actions, text="Test Overlay", command=lambda: self.bus.emit("overlay.show", "settings")).grid(
            row=0,
            column=0,
            padx=(0, 8),
        )
        ttk.Button(actions, text="Save", command=self._save).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(actions, text="Close", command=self._close).grid(row=0, column=2)

        if focus_schedule:
            schedule_entry.focus_set()

    def _save(self) -> None:
        try:
            times = parse_schedule_text(str(self.vars["times"].get()))
            if not times:
                raise ValueError("At least one HH:MM schedule time is required")
            interval_minutes = int(str(self.vars["interval_minutes"].get()).strip())
            if interval_minutes not in {3, 5}:
                raise ValueError("Repeat Every must be 3 or 5 minutes")
            interval_visible = int(self.vars["interval_visible"].get())
            interval_seconds = interval_minutes * 60

            updates: dict[str, Any] = {
                "app": {
                    "interval_sequence": {
                        "enabled": bool(self.vars["interval_enabled"].get()),
                        "repeat_forever": bool(self.vars["interval_forever"].get()),
                        "repeat_count": int(self.vars["interval_count"].get()),
                        "burst_count": int(self.vars["interval_count"].get()),
                        "randomize_burst": True,
                        "visible_seconds": interval_visible,
                        "interval_seconds": interval_seconds,
                        "repeat_gap_seconds": max(0, interval_seconds - interval_visible),
                        "cancel_on_manual_close": False,
                    },
                },
                "schedule": {
                    "enabled": bool(self.vars["enabled"].get()),
                    "times": times,
                    "display_duration_seconds": int(self.vars["duration"].get()),
                },
                "media": {
                    "quality": _parse_quality(str(self.vars["quality"].get())),
                },
                "overlay": {
                    "width": int(self.vars["width"].get()),
                    "size_scale": _parse_scale(str(self.vars["size_scale"].get())),
                    "monitor_index": int(self.vars["monitor"].get()),
                    "anchor": str(self.vars["anchor"].get()),
                    "margin_x": int(self.vars["margin_x"].get()),
                    "margin_y": int(self.vars["margin_y"].get()),
                },
            }
            self.config.update(updates)
            self.bus.emit("config.changed", self.config.data)
            self.logger.info("Settings saved from UI")
        except Exception as exc:
            self.logger.exception("Failed to save settings")
            messagebox.showerror("Settings Error", str(exc), parent=self.window)

    def _close(self) -> None:
        if self.window is not None:
            self.window.destroy()
            self.window = None


def _format_scale(value: float) -> str:
    if abs(value - 1.0) < 0.01:
        return "Default"
    if abs(value - round(value)) < 0.01:
        return f"{int(round(value))}x"
    return f"{value:g}x"


def _format_quality(value: str) -> str:
    normalized = value.strip().lower()
    if normalized == "720":
        return "720"
    if normalized == "2k":
        return "2K"
    return "1080"


def _parse_quality(value: str) -> str:
    normalized = value.strip().lower().replace("p", "")
    if normalized in {"", "default", "default 1k", "default 1080", "1k", "1", "1000", "1024"}:
        return "1080"
    if normalized in {"720", "1080", "2k"}:
        return normalized
    raise ValueError("Quality must be 720, 1080, or 2K")


def _parse_scale(value: str) -> float:
    normalized = value.strip().lower().replace(",", ".")
    if normalized in {"", "default", "1", "1x"}:
        return 1.0
    if normalized.endswith("x"):
        normalized = normalized[:-1]
    parsed = float(normalized)
    allowed = (1.0, 1.5, 2.0, 2.5, 3.0)
    if parsed not in allowed:
        raise ValueError("Size Scale must be Default, 1.5x, 2x, 2.5x, or 3x")
    return parsed
