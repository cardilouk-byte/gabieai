from __future__ import annotations

import threading
from collections import deque
from typing import Callable


class EventBus:
    def __init__(self, history_size: int = 500):
        if history_size < 1:
            raise ValueError("history_size doit être positif.")
        self._lock = threading.RLock()
        self._subscribers: dict[str, list[Callable[[dict], None]]] = {}
        self._history: deque[dict] = deque(maxlen=history_size)

    def subscribe(self, topic: str, callback: Callable[[dict], None]) -> None:
        if not topic or not callable(callback):
            raise ValueError("Un topic et un callback valides sont requis.")
        with self._lock:
            self._subscribers.setdefault(topic, []).append(callback)

    def emit(self, topic: str, **payload) -> dict:
        event = {"topic": topic, **payload}
        with self._lock:
            self._history.append(event)
            callbacks = list(self._subscribers.get(topic, []))
        for callback in callbacks:
            callback(event)
        return event

    def history(self, topic: str | None = None, limit: int = 100) -> list[dict]:
        if limit < 1:
            raise ValueError("limit doit être positif.")
        with self._lock:
            events = list(self._history)
        if topic is not None:
            events = [event for event in events if event["topic"] == topic]
        return events[-limit:]
