from __future__ import annotations

import json
import secrets
import socket
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


LOOPBACK_HOSTS = {"127.0.0.1", "::1"}


class DeviceError(RuntimeError):
    pass


class DeviceServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 8765, token: str | None = None, task_manager=None, permissions=None):
        if host not in LOOPBACK_HOSTS:
            raise DeviceError("Le serveur appareils est limité au loopback (127.0.0.1 ou ::1).")
        if not 0 <= int(port) <= 65535:
            raise DeviceError("Port invalide.")
        self.host = host
        self.port = int(port)
        self.token = token or secrets.token_urlsafe(24)
        self.task_manager = task_manager
        self.permissions = permissions
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> int:
        if self.running:
            return self.port
        server = self._make_server()
        self._server = server
        self.port = server.server_address[1]
        self._thread = threading.Thread(target=server.serve_forever, name="GAYB-Devices", daemon=True)
        self._thread.start()
        return self.port

    def _make_server(self) -> ThreadingHTTPServer:
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):  # noqa: A002
                return

            def _authorized(self, payload=None) -> bool:
                if payload is not None:
                    return secrets.compare_digest(str(payload.get("token", "")), owner.token)
                header = self.headers.get("X-GAYB-Token", "")
                return secrets.compare_digest(header, owner.token)

            def _send(self, status: int, payload: dict) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                if self.path != "/health" or not self._authorized():
                    self._send(403, {"error": "Token invalide ou endpoint inconnu."})
                    return
                tasks = owner.task_manager.list_tasks() if owner.task_manager is not None else []
                self._send(200, {"status": "ok", "tasks": tasks})

            def do_POST(self) -> None:  # noqa: N802
                if self.path != "/api/command":
                    self._send(404, {"error": "Endpoint inconnu."})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    payload = json.loads(self.rfile.read(length) or b"{}")
                except (ValueError, json.JSONDecodeError):
                    self._send(400, {"error": "JSON invalide."})
                    return
                if not isinstance(payload, dict) or not self._authorized(payload):
                    self._send(403, {"error": "Token invalide."})
                    return
                action = payload.get("action")
                task_id = str(payload.get("task_id", ""))
                if action == "status":
                    self._send(200, {"status": "ok"})
                    return
                if action == "list_tasks":
                    tasks = owner.task_manager.list_tasks() if owner.task_manager is not None else []
                    self._send(200, {"tasks": tasks})
                    return
                if action in {"get_task", "pause_task", "resume_task", "stop_task"}:
                    if owner.task_manager is None:
                        self._send(409, {"error": "Gestionnaire de tâches non configuré."})
                        return
                    if action != "get_task" and (
                        owner.permissions is None
                        or not owner.permissions.request(f"device.{action}", task_id, risk="dangerous")
                    ):
                        self._send(403, {"error": "Action distante refusée."})
                        return
                    try:
                        if action == "get_task":
                            result = owner.task_manager.get(task_id)
                        elif action == "pause_task":
                            owner.task_manager.pause(task_id)
                            result = {"status": "paused"}
                        elif action == "resume_task":
                            owner.task_manager.resume(task_id)
                            result = {"status": "running"}
                        else:
                            owner.task_manager.stop(task_id)
                            result = {"status": "stopping"}
                    except (KeyError, RuntimeError) as exc:
                        self._send(400, {"error": str(exc)})
                        return
                    self._send(200, result)
                    return
                self._send(400, {"error": "Action inconnue."})

        if self.host == "::1":
            class IPv6Server(ThreadingHTTPServer):
                address_family = socket.AF_INET6

            return IPv6Server((self.host, self.port), Handler)
        return ThreadingHTTPServer((self.host, self.port), Handler)

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None


class DeviceClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8765, token: str = ""):
        if host not in LOOPBACK_HOSTS:
            raise DeviceError("Le client appareils est limité au loopback.")
        url_host = f"[{host}]" if ":" in host else host
        self.base_url = f"http://{url_host}:{int(port)}"
        self.token = token

    def _post(self, payload: dict) -> dict:
        body = json.dumps({**payload, "token": self.token}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/command",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise DeviceError(f"HTTP {exc.code} : {detail}") from exc
        except (urllib.error.URLError, ValueError) as exc:
            raise DeviceError(f"Appareil injoignable : {exc}") from exc

    def status(self) -> dict:
        return self._post({"action": "status"})

    def list_tasks(self) -> list[dict]:
        return self._post({"action": "list_tasks"})["tasks"]

    def stop_task(self, task_id: str) -> dict:
        return self._post({"action": "stop_task", "task_id": task_id})
