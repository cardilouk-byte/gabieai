from __future__ import annotations

import json
from typing import Iterable

import requests


class OllamaError(RuntimeError):
    pass


class OllamaUnavailableError(OllamaError):
    pass


class TaskStoppedError(OllamaError):
    pass


class OllamaClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 120,
        session: requests.Session | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()

    def _get_json(self, path: str) -> dict:
        try:
            response = self.session.get(f"{self.base_url}{path}", timeout=10)
        except requests.RequestException as exc:
            raise OllamaUnavailableError(
                f"Ollama est injoignable sur {self.base_url}. Démarre Ollama puis réessaie."
            ) from exc
        try:
            if response.status_code != 200:
                raise OllamaError(f"Ollama {path} a renvoyé HTTP {response.status_code}.")
            try:
                payload = response.json()
            except ValueError as exc:
                raise OllamaError(f"Ollama {path} a renvoyé du JSON invalide.") from exc
            if not isinstance(payload, dict):
                raise OllamaError(f"Ollama {path} a renvoyé une réponse invalide.")
            return payload
        finally:
            close = getattr(response, "close", None)
            if close:
                close()

    def list_model_details(self) -> list[dict]:
        payload = self._get_json("/api/tags")
        models = payload.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama /api/tags a renvoyé une liste de modèles invalide.")
        return [
            dict(model)
            for model in models
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        ]

    def list_models(self) -> list[str]:
        return [model["name"] for model in self.list_model_details()]

    def running_models(self) -> list[dict]:
        payload = self._get_json("/api/ps")
        models = payload.get("models", [])
        if not isinstance(models, list):
            raise OllamaError("Ollama /api/ps a renvoyé une liste invalide.")
        return [dict(model) for model in models if isinstance(model, dict)]

    def _post_json(self, path: str, payload: dict) -> dict:
        try:
            response = self.session.post(
                f"{self.base_url}{path}",
                json=payload,
                stream=False,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise OllamaUnavailableError(
                f"Impossible de contacter Ollama sur {self.base_url}."
            ) from exc
        try:
            if response.status_code != 200:
                detail = getattr(response, "text", "")[:300]
                suffix = f" : {detail}" if detail else ""
                raise OllamaError(
                    f"Ollama {path} a renvoyé HTTP {response.status_code}{suffix}."
                )
            try:
                result = response.json()
            except ValueError as exc:
                raise OllamaError(f"Ollama {path} a renvoyé du JSON invalide.") from exc
            if not isinstance(result, dict):
                raise OllamaError(f"Ollama {path} a renvoyé une réponse invalide.")
            if result.get("error"):
                raise OllamaError(f"Ollama : {result['error']}")
            return result
        finally:
            close = getattr(response, "close", None)
            if close:
                close()

    def load_model(self, model: str, keep_alive: str = "5m") -> dict:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Le nom du modèle est vide.")
        return self._post_json(
            "/api/generate",
            {"model": model, "prompt": "GAYB", "keep_alive": keep_alive, "stream": False},
        )

    def unload_model(self, model: str) -> dict:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Le nom du modèle est vide.")
        return self._post_json(
            "/api/generate",
            {"model": model, "prompt": "", "keep_alive": 0, "stream": False},
        )

    def chat(
        self,
        model: str,
        messages: Iterable[dict[str, str]],
        cancel_event=None,
    ) -> str:
        if cancel_event is not None and cancel_event.is_set():
            raise TaskStoppedError("La tâche a été arrêtée avant l’appel à Ollama.")
        payload = {
            "model": model,
            "messages": list(messages),
            "stream": True,
        }
        try:
            response = self.session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                stream=True,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise OllamaUnavailableError(
                f"Impossible de contacter Ollama sur {self.base_url}."
            ) from exc
        try:
            if response.status_code != 200:
                detail = getattr(response, "text", "")[:300]
                suffix = f" : {detail}" if detail else ""
                raise OllamaError(
                    f"Ollama /api/chat a renvoyé HTTP {response.status_code}{suffix}."
                )
            parts: list[str] = []
            for raw_line in response.iter_lines():
                if cancel_event is not None and cancel_event.is_set():
                    raise TaskStoppedError("La tâche a été arrêtée pendant la réponse.")
                if not raw_line:
                    continue
                if isinstance(raw_line, bytes):
                    raw_line = raw_line.decode("utf-8")
                try:
                    chunk = json.loads(raw_line)
                except (TypeError, ValueError) as exc:
                    raise OllamaError("Ollama a renvoyé un fragment JSON invalide.") from exc
                if not isinstance(chunk, dict):
                    raise OllamaError("Ollama a renvoyé un fragment JSON invalide.")
                if chunk.get("error"):
                    raise OllamaError(f"Ollama : {chunk['error']}")
                message = chunk.get("message") or {}
                content = message.get("content", "") if isinstance(message, dict) else ""
                if content:
                    parts.append(str(content))
                if chunk.get("done"):
                    break
            if not parts:
                raise OllamaError("Ollama a renvoyé une réponse vide.")
            return "".join(parts)
        finally:
            close = getattr(response, "close", None)
            if close:
                close()
