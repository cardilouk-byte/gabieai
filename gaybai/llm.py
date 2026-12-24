"""Koneksyon ak modèl IA local ak founisè cloud opsyonèl."""

import requests
from django.conf import settings


def _mistral(messages):
    resp = requests.post(
        "https://api.mistral.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.MISTRAL_API_KEY}"},
        json={"model": settings.MISTRAL_MODEL, "messages": messages, "temperature": 0.3},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _ollama(messages):
    resp = requests.post(
        f"{settings.OLLAMA_URL}/api/chat",
        json={"model": settings.OLLAMA_MODEL, "messages": messages, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def _provider_chain():
    functions = {"mistral": _mistral, "ollama": _ollama}
    primary = settings.AI_PROVIDER if settings.AI_PROVIDER in functions else "ollama"
    if primary == "mistral" and not settings.MISTRAL_API_KEY:
        primary = "ollama"
    chain = [primary]
    if settings.MISTRAL_API_KEY:
        for name in ("mistral", "ollama"):
            if name not in chain:
                chain.append(name)
    return [(name, functions[name]) for name in chain]


def chat(messages):
    """Voye konvèsasyon an bay founisè IA a. Retounen tèks repons lan."""
    last_error = None
    for name, fn in _provider_chain():
        try:
            return fn(messages)
        except Exception as exc:
            last_error = f"{name}: {exc}"
    raise ConnectionError(
        f"Pa gen founisè IA disponib ({last_error}). "
        "Fonksyon lokal yo kontinye mache. Verifye Ollama oswa kle Mistral opsyonèl la."
    )


def is_online():
    if not settings.MISTRAL_API_KEY:
        return False
    try:
        requests.get("https://api.mistral.ai", timeout=3)
        return True
    except Exception:
        return False
