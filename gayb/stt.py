from __future__ import annotations

import re
import threading
import time
from typing import Callable


SAMPLE_RATE = 16000
BLOCK_SEC = 0.4
DEFAULT_ENERGY = 0.02
SILENCE_TIMEOUT = 1.3
MAX_UTTERANCE = 15.0
MIN_UTTERANCE = 0.4


def normalize_transcript(text: str) -> str:
    lowered = text.lower()
    lowered = re.sub(r"[^a-zàâçéèêëîïôûùüÿñæœ\s]", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


class STTEngine:
    def __init__(
        self,
        language: str = "fr",
        model_size: str = "small",
        enabled: bool = True,
        wake_phrase: str = "reveille toi gayb",
        wake_enabled: bool = False,
        on_command: Callable[[str], None] | None = None,
        on_wake: Callable[[], None] | None = None,
        on_partial: Callable[[str], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        model=None,
        stream_factory=None,
    ):
        self.language = language
        self.model_size = model_size
        self.enabled = bool(enabled)
        self.wake_phrase = normalize_transcript(wake_phrase)
        self.wake_enabled = bool(wake_enabled)
        self.on_command = on_command
        self.on_wake = on_wake
        self.on_partial = on_partial
        self.on_status = on_status or (lambda message: None)
        self._model = model
        self._stream_factory = stream_factory
        self._stop = threading.Event()
        self._interrupt = threading.Event()
        self._record_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._awake = False
        self._energy_threshold = DEFAULT_ENERGY

    @property
    def available(self) -> bool:
        if not self.enabled:
            return False
        if self._model is not None and self._stream_factory is not None:
            return True
        try:
            import faster_whisper  # noqa: F401
            import sounddevice  # noqa: F401
            import numpy  # noqa: F401
        except Exception:  # noqa: BLE001
            return False
        return True

    def start(self) -> None:
        if not self.enabled:
            self.on_status("STT désactivé dans la configuration.")
            return
        if not self.available:
            self.on_status("STT local indisponible : installe faster-whisper et sounddevice.")
            return
        if self._thread is not None and self._thread.is_alive():
            return
        if not self._ensure_model():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="GAYB-STT", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._interrupt.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        try:
            from faster_whisper import WhisperModel

            self.on_status(f"Chargement du modèle Whisper '{self.model_size}'...")
            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            return True
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Whisper indisponible : {exc}")
            return False

    def listen_once(self, timeout: float = 8.0) -> str | None:
        if not self.enabled:
            return None
        if not self._ensure_model():
            return None
        self._interrupt.set()
        if not self._record_lock.acquire(timeout=3.0):
            self._interrupt.clear()
            return None
        try:
            self._interrupt.clear()
            audio = self._record_utterance(timeout=timeout)
            if audio is None:
                return None
            return self._transcribe(audio)
        finally:
            self._record_lock.release()

    def _record_utterance(self, timeout: float):
        try:
            import numpy as np

            if self._stream_factory is not None:
                stream_context = self._stream_factory(
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                )
            else:
                import sounddevice as sd

                stream_context = sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                )
            buffer = []
            started = time.time()
            speech_started = False
            silence_since = None
            with stream_context as stream:
                while not self._stop.is_set() and time.time() - started < timeout:
                    if self._interrupt.is_set():
                        return None
                    block, _ = stream.read(int(SAMPLE_RATE * BLOCK_SEC))
                    block = block.flatten()
                    rms = float(np.sqrt(np.mean(block**2)))
                    if rms > self._energy_threshold:
                        speech_started = True
                        silence_since = None
                        buffer.append(block)
                        if sum(len(item) for item in buffer) / SAMPLE_RATE > MAX_UTTERANCE:
                            break
                    elif speech_started:
                        buffer.append(block)
                        if silence_since is None:
                            silence_since = time.time()
                        elif time.time() - silence_since > SILENCE_TIMEOUT:
                            break
            if not buffer:
                return None
            return np.concatenate(buffer)
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Erreur micro : {exc}")
            return None

    def _transcribe(self, audio) -> str | None:
        try:
            segments, _ = self._model.transcribe(
                audio,
                language=self.language,
                beam_size=5,
                vad_filter=True,
            )
            parts = []
            for segment in segments:
                if isinstance(segment, dict):
                    parts.append(str(segment.get("text", "")))
                else:
                    parts.append(str(getattr(segment, "text", "")))
            text = "".join(parts).strip()
            if text and self.on_partial is not None:
                self.on_partial(text)
            return text or None
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Erreur transcription : {exc}")
            return None

    def handle_transcript(self, text: str) -> str | None:
        normalized = normalize_transcript(text)
        if self.wake_enabled and not self._awake:
            if self.wake_phrase and self.wake_phrase in normalized:
                self._awake = True
                self.on_status("Mot de réveil détecté.")
                if self.on_wake is not None:
                    self.on_wake()
            return None
        self._awake = False
        if self.on_command is not None:
            self.on_command(text)
            return text
        return text

    def _run(self) -> None:
        while not self._stop.is_set():
            if not self._record_lock.acquire(blocking=False):
                time.sleep(0.15)
                continue
            try:
                self._interrupt.clear()
                audio = self._record_utterance(timeout=10.0)
                if audio is None:
                    continue
                text = self._transcribe(audio)
                if text:
                    self.handle_transcript(text)
            finally:
                self._record_lock.release()
                time.sleep(0.05)
