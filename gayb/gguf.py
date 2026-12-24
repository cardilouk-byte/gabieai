from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path


def scan_gguf(directories) -> dict[str, object]:
    files: list[dict[str, object]] = []
    errors: list[str] = []
    for directory in directories:
        root = Path(directory).expanduser()
        if not root.exists():
            errors.append(f"Dossier introuvable : {root}")
            continue
        if not root.is_dir():
            errors.append(f"Chemin qui n’est pas un dossier : {root}")
            continue
        try:
            candidates = sorted(root.rglob("*.gguf"), key=lambda path: str(path).lower())
        except OSError as exc:
            errors.append(f"Lecture impossible de {root} : {exc}")
            continue
        for path in candidates:
            try:
                if not path.is_file():
                    continue
                stat = path.stat()
            except OSError as exc:
                errors.append(f"Fichier illisible : {path} : {exc}")
                continue
            files.append(
                {
                    "name": path.name,
                    "path": str(path),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                    "status": "Fichier local détecté — moteur à confirmer",
                }
            )
    return {"files": files, "errors": errors}
