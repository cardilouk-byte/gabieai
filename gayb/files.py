from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path


class FileManagerError(RuntimeError):
    pass


class FileManager:
    def __init__(self, root: str | Path):
        self.root = Path(os.path.expandvars(os.path.expanduser(str(root)))).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, path: str | Path) -> Path:
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = self.root / candidate
        resolved = candidate.resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise FileManagerError("Le chemin sort de la racine autorisée.")
        return resolved

    def list_files(self, path: str | Path = ".") -> list[dict[str, object]]:
        directory = self._resolve(path)
        if not directory.is_dir():
            raise FileManagerError("Le chemin n’est pas un dossier.")
        entries = []
        for item in sorted(directory.iterdir(), key=lambda entry: entry.name.lower()):
            stat = item.stat()
            entries.append(
                {
                    "name": item.name,
                    "path": str(item.relative_to(self.root)),
                    "is_dir": item.is_dir(),
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                }
            )
        return entries

    def read_text(self, path: str | Path, max_bytes: int = 1024 * 1024) -> str:
        target = self._resolve(path)
        if not target.is_file():
            raise FileManagerError("Le fichier est introuvable.")
        if target.stat().st_size > max_bytes:
            raise FileManagerError("Le fichier est trop volumineux pour une lecture texte.")
        return target.read_text(encoding="utf-8")

    def write_text(self, path: str | Path, content: str, overwrite: bool = False) -> str:
        if not isinstance(content, str):
            raise ValueError("Le contenu doit être une chaîne.")
        target = self._resolve(path)
        if target.exists() and not overwrite:
            raise FileManagerError("Le fichier existe déjà.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return str(target.relative_to(self.root))

    def create_directory(self, path: str | Path) -> str:
        target = self._resolve(path)
        target.mkdir(parents=True, exist_ok=True)
        return str(target.relative_to(self.root))

    def delete(self, path: str | Path) -> None:
        target = self._resolve(path)
        if target == self.root:
            raise FileManagerError("La racine ne peut pas être supprimée.")
        if target.is_dir():
            target.rmdir()
        elif target.is_file():
            target.unlink()
        else:
            raise FileManagerError("Le fichier est introuvable.")
