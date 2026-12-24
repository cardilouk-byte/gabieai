from __future__ import annotations

import threading
from typing import Callable


ConfirmationCallback = Callable[[str, str], bool]


class PermissionManager:
    def __init__(self, confirm_callback: ConfirmationCallback | None = None):
        self._lock = threading.RLock()
        self._confirm_callback = confirm_callback or (lambda action, target: False)
        self.confirmation_required = True
        self._allowed: set[str] = set()
        self._denied: set[str] = set()

    @staticmethod
    def _key(action: str, target: str) -> str:
        if not isinstance(action, str) or not action.strip():
            raise ValueError("L’action est vide.")
        if not isinstance(target, str):
            raise ValueError("La cible doit être une chaîne.")
        return f"{action.strip()}::{target.strip()}"

    def set_confirm_callback(self, callback: ConfirmationCallback | None) -> None:
        self._confirm_callback = callback or (lambda action, target: False)

    def set_confirmation_required(self, required: bool) -> None:
        self.confirmation_required = bool(required)

    def allow(self, action: str, target: str = "*") -> None:
        with self._lock:
            self._allowed.add(self._key(action, target))
            self._denied.discard(self._key(action, target))

    def deny(self, action: str, target: str = "*") -> None:
        with self._lock:
            self._denied.add(self._key(action, target))
            self._allowed.discard(self._key(action, target))

    def is_explicitly_allowed(self, action: str, target: str = "*") -> bool:
        with self._lock:
            return self._key(action, target) in self._allowed

    def is_explicitly_denied(self, action: str, target: str = "*") -> bool:
        with self._lock:
            return self._key(action, target) in self._denied

    def request(self, action: str, target: str = "", risk: str = "safe") -> bool:
        if risk not in {"safe", "sensitive", "dangerous"}:
            raise ValueError(f"Niveau de risque inconnu : {risk}")
        key = self._key(action, target)
        with self._lock:
            if key in self._denied:
                return False
            if key in self._allowed or risk == "safe" or not self.confirmation_required:
                return True
            callback = self._confirm_callback
        return bool(callback(action, target))

    def decisions(self) -> dict[str, list[str]]:
        with self._lock:
            return {
                "allowed": sorted(self._allowed),
                "denied": sorted(self._denied),
            }

    def reset(self) -> None:
        with self._lock:
            self._allowed.clear()
            self._denied.clear()
