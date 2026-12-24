from __future__ import annotations

import sys


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "GAYB AI"


class AutostartError(RuntimeError):
    pass


class WindowsAutostart:
    def __init__(self, registry=None, platform_name: str | None = None):
        self.platform_name = platform_name or sys.platform
        self._registry = registry

    def _winreg(self):
        if self._registry is not None:
            return self._registry
        if not self.platform_name.startswith("win"):
            raise AutostartError("L’autostart est disponible uniquement sous Windows.")
        import winreg

        return winreg

    def is_enabled(self) -> bool:
        winreg = self._winreg()
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, VALUE_NAME)
                return True
        except FileNotFoundError:
            return False

    def set_enabled(self, enabled: bool, command: str = "") -> None:
        winreg = self._winreg()
        if enabled and (not isinstance(command, str) or not command.strip()):
            raise ValueError("Une commande de lancement est requise pour l’autostart.")
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                RUN_KEY,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                if enabled:
                    winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command.strip())
                else:
                    try:
                        winreg.DeleteValue(key, VALUE_NAME)
                    except FileNotFoundError:
                        pass
        except FileNotFoundError as exc:
            raise AutostartError("La clé Run de Windows est introuvable.") from exc
        except OSError as exc:
            raise AutostartError(f"Impossible de modifier l’autostart : {exc}") from exc
