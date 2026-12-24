from __future__ import annotations

import os
import re
import tempfile
import wave
from pathlib import Path
from typing import Callable
from urllib.request import urlopen


VOICE_NAME_PATTERN = re.compile(r"^[a-z]{2}_[A-Z]{2}-[a-z0-9-]+-(low|medium|high)$")


class TTSEngine:
    def __init__(
        self,
        voice_name: str = "fr_FR-siwis-medium",
        enabled: bool = True,
        voices_dir: str | Path | None = None,
        on_status: Callable[[str], None] | None = None,
        speaker: Callable[[str], object] | None = None,
    ):
        self.voice_name = voice_name
        self.enabled = bool(enabled)
        self.voices_dir = Path(voices_dir) if voices_dir is not None else Path.home() / ".gayb" / "piper_voices"
        self.on_status = on_status or (lambda message: None)
        self._speaker = speaker
        self._piper_voice = None
        self._qt_engine = None

    @staticmethod
    def voice_url(name: str, config: bool = False) -> str:
        if not VOICE_NAME_PATTERN.match(name):
            raise ValueError(f"Nom de voix Piper invalide : {name}")
        language_region, speaker, quality = name.split("-", 2)
        language = language_region.split("_")[0]
        suffix = ".onnx.json" if config else ".onnx"
        return (
            "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
            f"{language}/{language_region}/{speaker}/{quality}/{name}{suffix}"
        )

    def download_voice(self, name: str) -> tuple[bool, str]:
        try:
            self.voices_dir.mkdir(parents=True, exist_ok=True)
            for config in (False, True):
                url = self.voice_url(name, config=config)
                target = self.voices_dir / Path(url).name
                if not target.exists():
                    with urlopen(url, timeout=60) as response, target.open("wb") as handle:
                        while True:
                            chunk = response.read(1024 * 256)
                            if not chunk:
                                break
                            handle.write(chunk)
            return True, f"Voix '{name}' téléchargée dans {self.voices_dir}."
        except Exception as exc:  # noqa: BLE001
            return False, f"Téléchargement impossible : {exc}"

    def _load_piper(self):
        if self._piper_voice is not None:
            return self._piper_voice
        model_path = self.voices_dir / f"{self.voice_name}.onnx"
        if not model_path.exists():
            return None
        try:
            try:
                from piper_tts import PiperVoice
            except ImportError:
                from piper import PiperVoice

            self._piper_voice = PiperVoice.load(str(model_path))
            return self._piper_voice
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Piper indisponible : {exc}")
            return None

    def _speak_piper(self, text: str) -> bool:
        voice = self._load_piper()
        if voice is None or os.name != "nt":
            return False
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
                temporary_path = temporary.name
            with wave.open(temporary_path, "wb") as output:
                voice.synthesize_wav(text, output)
            import winsound

            winsound.PlaySound(temporary_path, winsound.SND_FILENAME)
            return True
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Piper échoue : {exc}")
            return False
        finally:
            if temporary_path is not None:
                try:
                    os.unlink(temporary_path)
                except OSError:
                    pass

    def _speak_qt(self, text: str) -> bool:
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech

            if self._qt_engine is None:
                self._qt_engine = QTextToSpeech()
            self._qt_engine.say(text)
            return True
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Synthèse vocale indisponible : {exc}")
            return False

    def speak(self, text: str) -> bool:
        if not self.enabled:
            return False
        if not isinstance(text, str) or not text.strip():
            return False
        text = text.strip()
        if self._speaker is not None:
            self._speaker(text)
            return True
        if self._speak_piper(text):
            return True
        return self._speak_qt(text)

    def stop(self) -> None:
        if self._qt_engine is not None:
            self._qt_engine.stop()
