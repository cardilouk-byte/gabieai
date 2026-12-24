from __future__ import annotations

import subprocess
import sys
import webbrowser
from urllib.parse import urlparse


class AutomationError(RuntimeError):
    pass


class WindowsController:
    APPLICATIONS = {
        "notepad": "notepad.exe",
        "calc": "calc.exe",
        "explorer": "explorer.exe",
        "chrome": "chrome.exe",
        "edge": "msedge.exe",
    }

    def __init__(self, platform_name: str | None = None, popen=None):
        self.platform_name = platform_name or sys.platform
        self._popen = popen or subprocess.Popen

    def open_application(self, name: str) -> dict[str, str]:
        if not self.platform_name.startswith("win"):
            raise AutomationError("Le contrôle des applications est disponible uniquement sous Windows.")
        key = name.strip().lower()
        if key not in self.APPLICATIONS:
            raise AutomationError(
                f"Application non autorisée. Choix : {', '.join(sorted(self.APPLICATIONS))}."
            )
        executable = self.APPLICATIONS[key]
        try:
            self._popen([executable], shell=False)
        except OSError as exc:
            raise AutomationError(f"Impossible d’ouvrir '{key}' : {exc}") from exc
        return {"status": "opened", "application": key}

    @staticmethod
    def open_url(url: str) -> dict[str, str]:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("L’URL est vide.")
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Seules les URL HTTP et HTTPS sont autorisées.")
        opened = webbrowser.open(url.strip())
        if not opened:
            raise AutomationError("Le navigateur système n’a pas pu être ouvert.")
        return {"status": "opened", "url": url.strip()}
