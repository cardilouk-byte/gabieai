from __future__ import annotations

import base64
from pathlib import Path

from .documents import DocumentManager
from .files import FileManager
from .model_router import ModelRouter


class VisionError(RuntimeError):
    pass


class VisionAnalyzer:
    def __init__(self, client, files: FileManager, router: ModelRouter | None = None, documents: DocumentManager | None = None):
        self.client = client
        self.files = files
        self.router = router or ModelRouter()
        self.documents = documents or DocumentManager(files.root, files=files)

    def _model(self, role: str) -> str:
        return self.router.select(role, self.client.list_models())

    def analyze_image(self, path: str | Path, question: str = "Décris cette image.") -> str:
        target = self.files._resolve(path)
        if target.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise VisionError("Formats d’image pris en charge : PNG, JPG, JPEG, WEBP.")
        if not target.is_file():
            raise VisionError("L’image est introuvable.")
        if target.stat().st_size > 10 * 1024 * 1024:
            raise VisionError("L’image dépasse 10 Mo.")
        if not question.strip():
            raise ValueError("La question est vide.")
        try:
            from PIL import Image

            with Image.open(target) as image:
                image.verify()
        except Exception as exc:  # noqa: BLE001
            raise VisionError(f"Image invalide : {exc}") from exc
        encoded = base64.b64encode(target.read_bytes()).decode("ascii")
        return self.client.chat(
            model=self._model("vision"),
            messages=[
                {"role": "system", "content": "Tu analyses des images pour GAYB AI."},
                {"role": "user", "content": question.strip()},
            ],
            images=[encoded],
        )

    def analyze_document(self, path: str | Path, question: str = "Résume ce document.") -> str:
        if not question.strip():
            raise ValueError("La question est vide.")
        text = self.documents.read(path)
        if len(text) > 12000:
            text = text[:12000] + "\n[texte tronqué]"
        return self.client.chat(
            model=self._model("conversation"),
            messages=[
                {"role": "system", "content": "Tu analyses des documents pour GAYB AI."},
                {"role": "user", "content": f"{question.strip()}\n\nDocument :\n{text}"},
            ],
        )
