from __future__ import annotations

import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


ROOT = Path(__file__).resolve().parent


class InstallerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("GAYB AI — Installation Windows")
        self.root.geometry("720x480")
        self.status = tk.Text(root, wrap="word")
        self.status.pack(fill="both", expand=True, padx=12, pady=12)
        buttons = ttk.Frame(root)
        buttons.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(buttons, text="Installer / configurer", command=self.start_install).pack(side="left")
        ttk.Button(buttons, text="Désinstaller", command=self.uninstall).pack(side="left", padx=8)
        self.log("Choisissez « Installer / configurer » pour préparer GAYB AI.\n")

    def log(self, message: str) -> None:
        self.root.after(0, self._append_log, message)

    def _append_log(self, message: str) -> None:
        self.status.insert("end", message.rstrip() + "\n")
        self.status.see("end")

    def run(self, callback) -> None:
        threading.Thread(target=self._worker, args=(callback,), daemon=True).start()

    def _worker(self, callback) -> None:
        try:
            callback()
        except Exception as exc:  # noqa: BLE001
            self.root.after(0, lambda: self.log(f"ERREUR : {exc}"))
            self.root.after(0, lambda: messagebox.showerror("GAYB AI", str(exc)))
        else:
            self.root.after(0, lambda: self.log("Terminé."))
            self.root.after(0, lambda: messagebox.showinfo("GAYB AI", "Opération terminée."))

    def start_install(self) -> None:
        self.run(self.install)

    def install(self) -> None:
        if os.name != "nt":
            raise RuntimeError("L’installateur graphique est destiné à Windows.")
        self.log("Création de l’environnement virtuel...")
        venv_python = ROOT / ".venv-desktop" / "Scripts" / "python.exe"
        if not venv_python.exists():
            subprocess.run(["py", "-m", "venv", str(ROOT / ".venv-desktop")], check=True)
        self.log("Installation des dépendances...")
        subprocess.run([str(venv_python), "-m", "pip", "install", "-r", str(ROOT / "requirements-desktop.txt")], check=True)
        self.log("Installation de Chromium...")
        subprocess.run([str(venv_python), "-m", "playwright", "install", "chromium"], check=True)
        config = ROOT / "config" / "gayb_desktop.json"
        if not config.exists():
            config.write_text((ROOT / "config" / "gayb_desktop.example.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.log("Création du raccourci bureau...")
        shortcut = Path(os.environ["USERPROFILE"]) / "Desktop" / "GAYB AI.lnk"
        command = (
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('" + str(shortcut) + "');"
            f"$s.TargetPath='{ROOT / 'lancer-gayb.bat'}';"
            f"$s.WorkingDirectory='{ROOT}';$s.Save()"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True)
        self.log("Autostart Windows : non configuré. Activez-le dans GAYB > Paramètres.")
        self.log(f"Raccourci : {shortcut}\nConfiguration : {config}")

    def uninstall(self) -> None:
        if os.name != "nt":
            raise RuntimeError("Le désinstallateur est destiné à Windows.")
        if not messagebox.askyesno("GAYB AI", "Supprimer le raccourci et l’autostart GAYB AI ?"):
            return
        self.run(self.remove_shortcut_and_autostart)

    def remove_shortcut_and_autostart(self) -> None:
        shortcut = Path(os.environ["USERPROFILE"]) / "Desktop" / "GAYB AI.lnk"
        if shortcut.exists():
            shortcut.unlink()
        command = "Remove-ItemProperty -Path 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' -Name 'GAYB AI' -ErrorAction SilentlyContinue"
        subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True)
        self.log("Raccourci et autostart supprimés. Les fichiers du projet sont conservés.")


def main() -> int:
    root = tk.Tk()
    InstallerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
