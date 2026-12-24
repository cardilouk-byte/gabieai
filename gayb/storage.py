from __future__ import annotations

import sqlite3
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "mot_de_passe",
    "token",
    "secret",
    "api_key",
    "apikey",
    "credential",
    "authorization",
)

SENSITIVE_VALUE_MARKERS = ("sk-", "bearer ", "x-api-key", "password=", "token=")


class GaybStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            expanded = Path(self.path).expanduser()
            expanded.parent.mkdir(parents=True, exist_ok=True)
            self.path = str(expanded)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    status TEXT NOT NULL,
                    model TEXT,
                    detail TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS gayb_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT NOT NULL UNIQUE,
                    value TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS gayb_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            self._connection.commit()
        self._closed = False

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _normalize_key(key: str) -> str:
        if not isinstance(key, str):
            raise ValueError("La clé de mémoire doit être une chaîne.")
        normalized = (
            unicodedata.normalize("NFKD", key.strip().lower())
            .encode("ascii", "ignore")
            .decode("ascii")
            .replace("-", "_")
            .replace(" ", "_")
        )
        if not normalized:
            raise ValueError("La clé de mémoire ne peut pas être vide.")
        if any(part in normalized for part in SENSITIVE_KEY_PARTS):
            raise ValueError("Les clés contenant des secrets ne peuvent pas être mémorisées.")
        return normalized

    @staticmethod
    def _validate_value(value: str) -> None:
        if not isinstance(value, str):
            raise ValueError("La valeur de mémoire doit être une chaîne.")
        lowered = value.lower()
        if any(marker in lowered for marker in SENSITIVE_VALUE_MARKERS):
            raise ValueError("Une valeur ressemblant à un secret ne peut pas être mémorisée.")

    def add_message(self, role: str, content: str) -> int:
        if role not in {"user", "assistant", "system"}:
            raise ValueError(f"Rôle de message invalide : {role}")
        if not isinstance(content, str):
            raise ValueError("Le contenu du message doit être une chaîne.")
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO conversations (role, content, created_at) VALUES (?, ?, ?)",
                (role, content, self._now()),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def history(self, limit: int = 20) -> list[dict[str, str]]:
        if limit < 1:
            raise ValueError("La limite doit être positive.")
        with self._lock:
            rows = self._connection.execute(
                "SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]

    def add_action(
        self,
        task: str,
        status: str,
        model: str | None = None,
        detail: str = "",
    ) -> int:
        if not isinstance(task, str) or not isinstance(status, str):
            raise ValueError("La tâche et le statut doivent être des chaînes.")
        with self._lock:
            cursor = self._connection.execute(
                "INSERT INTO actions (task, status, model, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                (task, status, model, str(detail)[:1000], self._now()),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def actions(self, limit: int = 50) -> list[dict[str, object]]:
        if limit < 1:
            raise ValueError("La limite doit être positive.")
        with self._lock:
            rows = self._connection.execute(
                "SELECT id, task, status, model, detail, created_at "
                "FROM actions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def set_memory(self, key: str, value: str) -> None:
        normalized = self._normalize_key(key)
        self._validate_value(value)
        now = self._now()
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO gayb_memory (key, value, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (normalized, value, now, now),
            )
            self._connection.commit()

    def get_memory(self, key: str) -> str | None:
        normalized = self._normalize_key(key)
        with self._lock:
            row = self._connection.execute(
                "SELECT value FROM gayb_memory WHERE key = ?", (normalized,)
            ).fetchone()
        return row["value"] if row else None

    def delete_memory(self, key: str) -> bool:
        normalized = self._normalize_key(key)
        with self._lock:
            cursor = self._connection.execute(
                "DELETE FROM gayb_memory WHERE key = ?", (normalized,)
            )
            self._connection.commit()
            return cursor.rowcount > 0

    def set_setting(self, key: str, value: str) -> None:
        normalized = self._normalize_key(key)
        self._validate_value(value)
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO gayb_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (normalized, value, self._now()),
            )
            self._connection.commit()

    def get_setting(self, key: str) -> str | None:
        normalized = self._normalize_key(key)
        with self._lock:
            row = self._connection.execute(
                "SELECT value FROM gayb_settings WHERE key = ?", (normalized,)
            ).fetchone()
        return row["value"] if row else None

    def settings(self) -> dict[str, str]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT key, value FROM gayb_settings ORDER BY key"
            ).fetchall()
        return {row["key"]: row["value"] for row in rows}

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True
