from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
import logging
from typing import Any


class EventBus:
    """Small synchronous event bus used by the Tk main loop."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger
        self._handlers: dict[str, list[Callable[..., None]]] = defaultdict(list)

    def on(self, event_name: str, handler: Callable[..., None]) -> None:
        self._handlers[event_name].append(handler)

    def emit(self, event_name: str, *args: Any, **kwargs: Any) -> None:
        for handler in tuple(self._handlers.get(event_name, ())):
            try:
                handler(*args, **kwargs)
            except Exception:
                self._logger.exception("Event handler failed: %s", event_name)
