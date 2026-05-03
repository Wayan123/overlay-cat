from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any


@dataclass(frozen=True)
class Monitor:
    x: int
    y: int
    width: int
    height: int
    name: str = "primary"


def get_monitors(root: Any, logger: logging.Logger) -> list[Monitor]:
    try:
        from screeninfo import get_monitors as load_monitors

        monitors = [
            Monitor(
                x=int(item.x),
                y=int(item.y),
                width=int(item.width),
                height=int(item.height),
                name=str(getattr(item, "name", "") or f"monitor-{idx}"),
            )
            for idx, item in enumerate(load_monitors())
            if int(item.width) > 0 and int(item.height) > 0
        ]
        if monitors:
            return monitors
    except Exception:
        logger.debug("screeninfo monitor detection unavailable", exc_info=True)

    root.update_idletasks()
    return [
        Monitor(
            x=0,
            y=0,
            width=int(root.winfo_screenwidth()),
            height=int(root.winfo_screenheight()),
            name="primary",
        )
    ]
