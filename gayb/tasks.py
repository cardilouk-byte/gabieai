from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Callable


class TaskCancelled(RuntimeError):
    pass


@dataclass
class TaskControl:
    cancel_event: threading.Event = field(default_factory=threading.Event)
    pause_event: threading.Event = field(default_factory=threading.Event)

    def checkpoint(self) -> None:
        if self.cancel_event.is_set():
            raise TaskCancelled("La tâche a été annulée.")
        while self.pause_event.is_set() and not self.cancel_event.is_set():
            self.cancel_event.wait(0.1)
        if self.cancel_event.is_set():
            raise TaskCancelled("La tâche a été annulée.")


@dataclass
class TaskRecord:
    id: str
    name: str
    status: str
    control: TaskControl
    error: str = ""


class TaskManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._tasks: dict[str, TaskRecord] = {}
        self._threads: dict[str, threading.Thread] = {}

    def submit(self, name: str, callback: Callable[[TaskControl], object]) -> str:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Le nom de la tâche est vide.")
        if not callable(callback):
            raise ValueError("Le callback de la tâche doit être appelable.")
        task_id = uuid.uuid4().hex
        record = TaskRecord(task_id, name.strip(), "running", TaskControl())
        thread = threading.Thread(
            target=self._run,
            args=(record, callback),
            name=f"gayb-task-{task_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._tasks[task_id] = record
            self._threads[task_id] = thread
        thread.start()
        return task_id

    def _run(self, record: TaskRecord, callback: Callable[[TaskControl], object]) -> None:
        try:
            record.control.checkpoint()
            callback(record.control)
        except TaskCancelled:
            record.status = "stopped"
        except Exception as exc:  # noqa: BLE001
            record.status = "failed"
            record.error = str(exc)[:1000]
        else:
            record.status = "completed"

    def _record(self, task_id: str) -> TaskRecord:
        with self._lock:
            try:
                return self._tasks[task_id]
            except KeyError as exc:
                raise KeyError(f"Tâche inconnue : {task_id}") from exc

    def pause(self, task_id: str) -> None:
        record = self._record(task_id)
        if record.status != "running":
            raise RuntimeError("Seule une tâche en cours peut être mise en pause.")
        record.control.pause_event.set()
        record.status = "paused"

    def resume(self, task_id: str) -> None:
        record = self._record(task_id)
        if record.status != "paused":
            raise RuntimeError("Seule une tâche en pause peut être reprise.")
        record.control.pause_event.clear()
        record.status = "running"

    def stop(self, task_id: str) -> None:
        record = self._record(task_id)
        record.control.pause_event.clear()
        record.control.cancel_event.set()
        if record.status in {"paused", "running"}:
            record.status = "stopping"

    def get(self, task_id: str) -> dict[str, str]:
        record = self._record(task_id)
        return {
            "id": record.id,
            "name": record.name,
            "status": record.status,
            "error": record.error,
        }

    def list_tasks(self) -> list[dict[str, str]]:
        with self._lock:
            records = list(self._tasks.values())
        return [
            {"id": item.id, "name": item.name, "status": item.status, "error": item.error}
            for item in sorted(records, key=lambda item: item.name)
        ]

    def shutdown(self, timeout: float = 3.0) -> bool:
        with self._lock:
            records = list(self._tasks.values())
            threads = list(self._threads.values())
        for record in records:
            if record.status in {"running", "paused", "stopping"}:
                record.control.pause_event.clear()
                record.control.cancel_event.set()
        deadline = timeout
        for thread in threads:
            thread.join(max(0.0, deadline))
            deadline = 0.0
        return all(not thread.is_alive() for thread in threads)
