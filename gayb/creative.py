from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import requests


class CreativeError(RuntimeError):
    pass


class BlenderController:
    def __init__(self, blender_path: str = "", runner=None):
        self.blender_path = blender_path or shutil.which("blender") or ""
        self._runner = runner or subprocess.run

    def is_available(self) -> bool:
        if not self.blender_path:
            return False
        return Path(self.blender_path).exists() or shutil.which(self.blender_path) is not None

    def run_script(self, script: str, timeout: float = 120) -> tuple[bool, str]:
        if not script or not script.strip():
            raise ValueError("Le script Blender est vide.")
        if not self.is_available():
            return False, "Blender est introuvable. Configure blender_path ou installe Blender."
        executable = self.blender_path if Path(self.blender_path).exists() else shutil.which(self.blender_path)
        if not executable:
            return False, "Blender est introuvable."
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", encoding="utf-8", delete=False
            ) as temporary:
                temporary.write(script)
                temporary_path = temporary.name
            completed = self._runner(
                [executable, "--background", "--python", temporary_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            output = (completed.stdout or "") + (completed.stderr or "")
            if completed.returncode != 0:
                return False, output[-4000:] or f"Blender a quitté avec {completed.returncode}."
            return True, output[-4000:] or "Script Blender exécuté."
        except subprocess.TimeoutExpired:
            return False, f"Blender a dépassé le délai de {timeout} secondes."
        except Exception as exc:  # noqa: BLE001
            return False, f"Exécution Blender impossible : {exc}"
        finally:
            if temporary_path is not None:
                try:
                    Path(temporary_path).unlink()
                except OSError:
                    pass


class ImageGenerator:
    def __init__(self, api_url: str = "http://127.0.0.1:7860", session=None, timeout: float = 120):
        parsed = urlparse(api_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("image_gen_url doit être une URL HTTP ou HTTPS valide.")
        self.api_url = api_url.rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout

    def is_available(self) -> bool:
        try:
            response = self.session.get(f"{self.api_url}/sdapi/v1/progress", timeout=5)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def generate(
        self,
        prompt: str,
        output: str | Path,
        negative_prompt: str = "",
        steps: int = 20,
    ) -> tuple[bool, str]:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Le prompt est vide.")
        if not 1 <= int(steps) <= 150:
            raise ValueError("steps doit être entre 1 et 150.")
        destination = Path(output).expanduser()
        if destination.suffix.lower() != ".png":
            raise ValueError("L’image générée doit être un fichier .png.")
        payload = {
            "prompt": prompt.strip(),
            "negative_prompt": negative_prompt,
            "steps": int(steps),
        }
        try:
            response = self.session.post(
                f"{self.api_url}/sdapi/v1/txt2img",
                json=payload,
                timeout=self.timeout,
            )
            if response.status_code != 200:
                return False, f"A1111 a renvoyé HTTP {response.status_code}."
            images = response.json().get("images", [])
            if not images:
                return False, "A1111 n’a renvoyé aucune image."
            image_bytes = base64.b64decode(images[0])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(image_bytes)
            return True, str(destination)
        except (requests.RequestException, ValueError, KeyError, TypeError, OSError) as exc:
            return False, f"Génération impossible : {exc}"
