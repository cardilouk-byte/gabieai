from __future__ import annotations

from pathlib import Path

from .gguf import scan_gguf
from .model_router import ModelRouter
from .resources import ResourceMonitor


MODEL_ROLES = ("conversation", "reasoning", "vision", "speech_to_text", "embeddings")
CHAT_ROLES = {"conversation", "reasoning", "vision"}


class ModelManagerError(RuntimeError):
    pass


class ModelLoadRefused(ModelManagerError):
    pass


class EngineUnavailableError(ModelManagerError):
    pass


class ModelManager:
    def __init__(
        self,
        client,
        store,
        gguf_directories=(),
        resources: ResourceMonitor | None = None,
        router: ModelRouter | None = None,
    ):
        self.client = client
        self.store = store
        self.gguf_directories = tuple(gguf_directories)
        self.resources = resources or ResourceMonitor()
        self.router = router or ModelRouter()

    @staticmethod
    def format_size(size_bytes: int | None) -> str:
        if not isinstance(size_bytes, (int, float)) or size_bytes <= 0:
            return "inconnue"
        value = float(size_bytes)
        for unit in ("o", "Ko", "Mo", "Go", "To"):
            if value < 1024 or unit == "To":
                return f"{value:.1f} {unit}"
            value /= 1024
        return "inconnue"

    def preferences(self) -> dict[str, object]:
        settings = self.store.settings()
        return {
            "main_model": settings.get("main_model", ""),
            "roles": {role: settings.get(f"role_{role}", "") for role in MODEL_ROLES},
        }

    def refresh(self) -> dict[str, object]:
        errors: list[str] = []
        try:
            ollama_models = self.client.list_model_details()
        except Exception as exc:
            ollama_models = []
            errors.append(f"Ollama : {exc}")
        try:
            running_models = self.client.running_models()
        except Exception as exc:
            running_models = []
            errors.append(f"Modèles actifs : {exc}")
        gguf = scan_gguf(self.gguf_directories)
        errors.extend(gguf["errors"])
        names = {model["name"] for model in ollama_models}
        for file in gguf["files"]:
            file["ollama_match"] = (
                file["name"] in names or Path(str(file["name"])).stem in names
            )
        return {
            "ollama_models": ollama_models,
            "running_models": running_models,
            "gguf_files": gguf["files"],
            "resources": self.resources.snapshot(),
            "preferences": self.preferences(),
            "errors": errors,
        }

    def _require_ollama_model(self, name: str) -> dict:
        for model in self.client.list_model_details():
            if model.get("name") == name:
                return model
        raise ModelManagerError(
            f"Le modèle '{name}' n’est pas enregistré dans Ollama. "
            "Un GGUF seul nécessite un moteur llama.cpp compatible."
        )

    def set_main_model(self, name: str) -> dict[str, str]:
        self._require_ollama_model(name)
        if not self.router.supports_task("conversation", name):
            raise EngineUnavailableError(
                f"Le modèle '{name}' ne peut pas être le modèle principal de conversation."
            )
        self.store.set_setting("main_model", name)
        return {"status": "saved", "main_model": name}

    def set_role(self, role: str, name: str) -> dict[str, str]:
        if role not in MODEL_ROLES:
            raise ValueError(f"Spécialité inconnue : {role}")
        self._require_ollama_model(name)
        if not self.router.supports_task(role, name):
            raise EngineUnavailableError(
                f"Le modèle '{name}' ne peut pas être affecté à la spécialité '{role}'."
            )
        self.store.set_setting(f"role_{role}", name)
        return {"status": "saved", "role": role, "model": name}

    def install_model(self, name: str, cancel_event=None, progress_callback=None) -> dict[str, str]:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Le nom du modèle est vide.")
        name = name.strip()
        if name in self.client.list_models():
            return {"status": "already_installed", "model": name}
        self.client.pull_model(name, cancel_event=cancel_event, progress_callback=progress_callback)
        if name not in self.client.list_models():
            raise ModelManagerError(f"Le modèle '{name}' est absent après le téléchargement.")
        return {"status": "installed", "model": name}

    def auto_install(self, names, confirm_callback=None, cancel_event=None, progress_callback=None) -> list[dict[str, str]]:
        if not isinstance(names, (list, tuple)):
            raise ValueError("auto_models doit être une liste de noms de modèles.")
        results = []
        for name in names:
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Chaque modèle automatique doit avoir un nom valide.")
            name = name.strip()
            if name in self.client.list_models():
                results.append({"status": "already_installed", "model": name})
                continue
            if confirm_callback is not None and not confirm_callback(name):
                results.append({"status": "refused", "model": name})
                continue
            results.append(self.install_model(name, cancel_event=cancel_event, progress_callback=progress_callback))
        return results

    def load_model(self, name: str) -> dict[str, str]:
        detail = self._require_ollama_model(name)
        running = self.client.running_models()
        names = {model.get("name") for model in running}
        if len(names) > 1:
            raise ModelLoadRefused("Plus d’un modèle est actif ; arrêtez-les avant de continuer.")
        if name in names:
            return {"status": "already_running", "model": name}
        if names:
            raise ModelLoadRefused(
                f"Le modèle '{next(iter(names))}' est déjà chargé ; arrêtez-le avant d’en charger un autre."
            )
        size = detail.get("size", detail.get("size_bytes", 0))
        allowed, reason = self.resources.check_capacity(int(size or 0), len(names))
        if not allowed:
            raise ModelLoadRefused(reason)
        self.client.load_model(name)
        return {"status": "loading", "model": name}

    def unload_model(self, name: str) -> dict[str, str]:
        self._require_ollama_model(name)
        self.client.unload_model(name)
        return {"status": "stopped", "model": name}

    def test_model(self, name: str, message: str) -> dict[str, str]:
        if self.router.role_for(name) not in CHAT_ROLES:
            raise EngineUnavailableError(
                "Ce modèle n’est pas un modèle de conversation ; utilisez son moteur spécialisé."
            )
        if not isinstance(message, str) or not message.strip():
            raise ValueError("Le message de test ne peut pas être vide.")
        self.load_model(name)
        reply = self.client.chat(name, [{"role": "user", "content": message.strip()}])
        return {"model": name, "reply": reply}
