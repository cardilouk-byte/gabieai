from __future__ import annotations

import shutil
import subprocess

import psutil


class ResourceMonitor:
    def __init__(self, max_models: int = 1, safety_factor: float = 0.8):
        if max_models < 1:
            raise ValueError("max_models doit être au moins 1.")
        if not 0 < safety_factor <= 1:
            raise ValueError("safety_factor doit être dans l’intervalle (0, 1].")
        self.max_models = max_models
        self.safety_factor = safety_factor

    def snapshot(self) -> dict[str, object]:
        memory = psutil.virtual_memory()
        return {
            "ram_total": memory.total,
            "ram_available": memory.available,
            "ram_percent": memory.percent,
            "gpu": self._gpu_devices(),
        }

    def check_capacity(self, size_bytes: int, running_count: int) -> tuple[bool, str]:
        if running_count >= self.max_models:
            return False, "Un modèle est déjà chargé ; arrêtez-le avant d’en charger un autre."
        if size_bytes <= 0:
            return False, "La taille du modèle est inconnue ; chargement refusé par prudence."
        available = psutil.virtual_memory().available
        required = size_bytes / self.safety_factor
        if required > available:
            return False, (
                f"Ressources insuffisantes : {required / 1024**3:.1f} Gio requis, "
                f"{available / 1024**3:.1f} Gio disponibles."
            )
        return True, "Capacité suffisante."

    @staticmethod
    def _gpu_devices() -> list[dict[str, object]]:
        if not shutil.which("nvidia-smi"):
            return []
        try:
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return []
        devices = []
        for line in result.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 3:
                continue
            try:
                devices.append(
                    {
                        "name": parts[0],
                        "used_mb": int(parts[1]),
                        "total_mb": int(parts[2]),
                    }
                )
            except ValueError:
                continue
        return devices
