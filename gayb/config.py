from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .model_router import VALID_ROLES


FEATURE_KEYS = {
    "stt_enabled",
    "stt_language",
    "stt_model_size",
    "wake_word_enabled",
    "wake_phrase",
    "tts_enabled",
    "tts_voice",
    "avatar_enabled",
    "avatar_mode",
    "browser_headless",
    "blender_path",
    "image_gen_url",
    "device_server_enabled",
    "device_server_port",
    "confirm_dangerous_actions",
    "files_root",
    "floating_avatar",
    "auto_install_enabled",
    "auto_models",
}


@dataclass(frozen=True)
class DesktopConfig:
    ollama_url: str
    database: Path
    model_roles: dict[str, str]
    gguf_directories: tuple[Path, ...] = ()
    features: dict[str, object] = field(default_factory=dict)


def _validate_ollama_url(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("ollama_url doit être une URL non vide.")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("ollama_url doit être une URL HTTP ou HTTPS valide.")
    return value.rstrip("/")


def _expand_path(value: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(value))).expanduser()


def load_config(path: str | Path | None = None) -> DesktopConfig:
    configured_path = path or os.getenv("GAYB_CONFIG")
    data = {}
    if configured_path is None:
        default_path = Path.home() / ".gayb" / "config.json"
        if default_path.exists():
            configured_path = default_path
    if configured_path is not None:
        config_path = _expand_path(str(configured_path))
        with config_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Le fichier de configuration GAYB doit contenir un objet JSON.")
    unknown_keys = set(data) - {"ollama_url", "database", "model_roles", "gguf_directories", "features"}
    if unknown_keys:
        raise ValueError(f"Clés de configuration inconnues : {sorted(unknown_keys)}")
    ollama_url = _validate_ollama_url(
        data.get("ollama_url", os.getenv("GAYB_OLLAMA_URL", "http://127.0.0.1:11434"))
    )
    database = data.get(
        "database",
        os.getenv("GAYB_DB_PATH", str(Path.home() / ".gayb" / "gayb.sqlite3")),
    )
    model_roles = data.get("model_roles", {})
    gguf_directories = data.get(
        "gguf_directories", [str(Path.home() / "Downloads" / "model yo")]
    )
    if not isinstance(database, str) or not database.strip():
        raise ValueError("database doit être un chemin non vide.")
    if not isinstance(model_roles, dict):
        raise ValueError("model_roles doit être un objet JSON.")
    if not isinstance(gguf_directories, list) or not all(
        isinstance(item, str) and item.strip() for item in gguf_directories
    ):
        raise ValueError("gguf_directories doit être une liste de chemins non vides.")
    for name, role in model_roles.items():
        if not isinstance(name, str) or not isinstance(role, str) or role not in VALID_ROLES:
            raise ValueError(f"Rôle de modèle invalide pour '{name}'.")
    features = data.get("features", {})
    if not isinstance(features, dict):
        raise ValueError("features doit être un objet JSON.")
    unknown_features = set(features) - FEATURE_KEYS
    if unknown_features:
        raise ValueError(f"Clés de fonctionnalités inconnues : {sorted(unknown_features)}")
    if "auto_models" in features and (
        not isinstance(features["auto_models"], list)
        or not all(isinstance(item, str) and item.strip() for item in features["auto_models"])
    ):
        raise ValueError("auto_models doit être une liste de noms de modèles non vides.")
    if "auto_install_enabled" in features and not isinstance(features["auto_install_enabled"], bool):
        raise ValueError("auto_install_enabled doit être true ou false.")
    return DesktopConfig(
        ollama_url=ollama_url,
        database=_expand_path(database),
        model_roles=dict(model_roles),
        gguf_directories=tuple(_expand_path(item) for item in gguf_directories),
        features=dict(features),
    )
