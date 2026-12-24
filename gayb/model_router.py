from __future__ import annotations

from typing import Mapping


VALID_ROLES = frozenset(
    {"conversation", "reasoning", "vision", "speech_to_text", "embeddings", "unknown"}
)

TASK_ROLES = {
    "conversation": ("conversation", "reasoning"),
    "reasoning": ("reasoning", "conversation"),
    "vision": ("vision",),
    "speech_to_text": ("speech_to_text",),
    "embeddings": ("embeddings",),
}

TASK_COMPATIBILITY = {
    "conversation": {"conversation", "reasoning", "vision"},
    "reasoning": {"reasoning", "conversation"},
    "vision": {"vision"},
    "speech_to_text": {"speech_to_text"},
    "embeddings": {"embeddings"},
}


class ModelUnavailableError(LookupError):
    pass


def _normalize(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def infer_role(name: str) -> str:
    normalized = _normalize(name)
    if "whisper" in normalized:
        return "speech_to_text"
    if "nomic" in normalized or "embed" in normalized:
        return "embeddings"
    if (
        "qwen3vl" in normalized
        or "qwen3-vl" in normalized
        or ("qwen" in normalized and "vl" in normalized)
    ):
        return "vision"
    if "gpt-oss" in normalized or "gptoss" in normalized:
        return "reasoning"
    if "deepseek" in normalized:
        return "reasoning"
    if any(marker in normalized for marker in ("qwen", "mistral", "llama")):
        return "conversation"
    return "unknown"


class ModelRouter:
    def __init__(self, model_roles: Mapping[str, str] | None = None):
        self._model_roles: dict[str, str] = {}
        for name, role in (model_roles or {}).items():
            if not isinstance(name, str) or not isinstance(role, str):
                raise ValueError("Les rôles de modèles doivent être des chaînes.")
            if role not in VALID_ROLES:
                raise ValueError(f"Rôle de modèle invalide : {role}")
            self._model_roles[_normalize(name)] = role

    def role_for(self, name: str) -> str:
        return self._model_roles.get(_normalize(name), infer_role(name))

    def supports_task(self, task: str, name: str) -> bool:
        return task in TASK_COMPATIBILITY and self.role_for(name) in TASK_COMPATIBILITY[task]

    def select(self, task: str, available_models) -> str:
        if task not in TASK_ROLES:
            raise ValueError(f"Tâche inconnue : {task}")
        priorities = TASK_ROLES[task]
        preferences = {
            "conversation": ("qwen", "mistral", "llama"),
            "reasoning": ("gpt-oss", "deepseek"),
            "vision": ("qwen3vl", "qwen3-vl"),
        }.get(task, ())
        candidates: list[tuple[int, int, str]] = []
        for name in available_models:
            if not isinstance(name, str) or not name.strip():
                continue
            role = self.role_for(name)
            if role in priorities:
                normalized = _normalize(name)
                model_priority = next(
                    (
                        index
                        for index, marker in enumerate(preferences)
                        if marker in normalized
                    ),
                    len(preferences),
                )
                candidates.append((priorities.index(role), model_priority, name))
        if not candidates:
            raise ModelUnavailableError(
                f"Aucun modèle disponible pour la tâche '{task}'. "
                "Vérifie 'ollama list' et les rôles configurés."
            )
        candidates.sort(key=lambda item: (item[0], item[1], item[2].lower()))
        return candidates[0][2]

    def describe(self, name: str) -> dict[str, object]:
        role = self.role_for(name)
        return {
            "name": name,
            "role": role,
            "supports_chat": role in {"conversation", "reasoning", "vision"},
        }
