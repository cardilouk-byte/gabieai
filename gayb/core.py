from __future__ import annotations

from .model_router import ModelRouter
from .ollama import OllamaClient, OllamaError, TaskStoppedError
from .storage import GaybStore


DEFAULT_SYSTEM_PROMPT = """Tu es GAYB AI, un assistant personnel local.
Réponds en français, en créole haïtien ou en anglais selon la langue de l'utilisateur.
Ne prétends pas avoir exécuté une action que tu n'as pas réellement exécutée.
Si un modèle, un service ou une information est indisponible, dis-le clairement.
"""

VISION_WORDS = ("image", "photo", "écran", "ecran", "screen", "vision", "visuel")
REASONING_WORDS = (
    "analyse",
    "raisonne",
    "programmation",
    "programmer",
    "code",
    "debug",
    "calcul",
    "complexe",
)


def infer_task(message: str) -> str:
    lowered = message.lower()
    if any(word in lowered for word in VISION_WORDS):
        return "vision"
    if any(word in lowered for word in REASONING_WORDS):
        return "reasoning"
    return "conversation"


class GaybCore:
    def __init__(
        self,
        client: OllamaClient,
        store: GaybStore,
        router: ModelRouter | None = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        model_manager=None,
        events=None,
    ):
        self.client = client
        self.store = store
        self.router = router or ModelRouter()
        self.system_prompt = system_prompt
        self.model_manager = model_manager
        self.events = events

    def _select_model(self, task: str, available_models: list[str]) -> str:
        if self.model_manager is not None:
            preferences = self.model_manager.preferences()
            assigned = preferences["roles"].get(task, "")
            if assigned in available_models and self.router.supports_task(task, assigned):
                return assigned
            if task == "conversation":
                main_model = preferences["main_model"]
                if main_model in available_models and self.router.supports_task("conversation", main_model):
                    return main_model
        return self.router.select(task, available_models)

    def chat(self, message: str, task: str | None = None, cancel_event=None) -> dict[str, str]:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("Le message ne peut pas être vide.")
        if cancel_event is not None and cancel_event.is_set():
            raise TaskStoppedError("La tâche a été arrêtée avant le début.")
        selected_task = task or infer_task(message)
        self.store.add_message("user", message.strip())
        self.store.add_action("chat", "running", detail=f"task={selected_task}")
        if self.events is not None:
            self.events.emit("chat_started", task=selected_task)
        try:
            available_models = self.client.list_models()
            model = self._select_model(selected_task, available_models)
            if cancel_event is not None and cancel_event.is_set():
                raise TaskStoppedError("La tâche a été arrêtée avant l’appel au modèle.")
            messages = [
                {"role": "system", "content": self.system_prompt},
                *self.store.history(limit=20),
            ]
            reply = self.client.chat(
                model=model,
                messages=messages,
                cancel_event=cancel_event,
            )
            if cancel_event is not None and cancel_event.is_set():
                raise TaskStoppedError("La tâche a été arrêtée après la réponse.")
            if not isinstance(reply, str) or not reply.strip():
                raise OllamaError("Ollama a renvoyé une réponse vide ou invalide.")
            self.store.add_message("assistant", reply)
            self.store.add_action("chat", "completed", model=model)
            if self.events is not None:
                self.events.emit("chat_completed", model=model, task=selected_task)
            return {
                "reply": reply,
                "model": model,
                "task": selected_task,
                "status": "completed",
            }
        except TaskStoppedError:
            self.store.add_action("chat", "stopped", detail=f"task={selected_task}")
            if self.events is not None:
                self.events.emit("chat_stopped", task=selected_task)
            raise
        except Exception as exc:
            self.store.add_action("chat", "failed", detail=str(exc)[:500])
            if self.events is not None:
                self.events.emit("chat_failed", error=str(exc)[:500])
            raise

    def remember(self, key: str, value: str) -> None:
        self.store.set_memory(key, value)

    def recall(self, key: str) -> str | None:
        return self.store.get_memory(key)
