import unittest
from types import SimpleNamespace

from gayb.stt import STTEngine, normalize_transcript
from gayb.tts import TTSEngine


class STTTest(unittest.TestCase):
    def test_normalizes_transcript(self):
        self.assertEqual(normalize_transcript("  Réveil-TOI,   GAYB! "), "réveil toi gayb")

    def test_wake_word_gates_commands(self):
        commands = []
        wakes = []
        engine = STTEngine(
            wake_enabled=True,
            wake_phrase="reveille toi gayb",
            on_command=commands.append,
            on_wake=lambda: wakes.append(True),
        )
        self.assertIsNone(engine.handle_transcript("bonjour"))
        self.assertIsNone(engine.handle_transcript("reveille toi gayb"))
        self.assertEqual(len(wakes), 1)
        self.assertEqual(engine.handle_transcript("quel temps fait-il ?"), "quel temps fait-il ?")
        self.assertEqual(commands, ["quel temps fait-il ?"])

    def test_disabled_engine_is_unavailable(self):
        engine = STTEngine(enabled=False)
        self.assertFalse(engine.available)
        self.assertIsNone(engine.listen_once())

    def test_listen_once_with_fake_audio_and_model(self):
        import numpy as np

        class FakeStream:
            def __init__(self):
                self.calls = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, size):
                self.calls += 1
                value = 0.2 if self.calls == 1 else 0.0
                return np.full((size, 1), value, dtype="float32"), None

        class FakeModel:
            def transcribe(self, audio, **kwargs):
                return [SimpleNamespace(text="Bonjour")], None

        engine = STTEngine(
            model=FakeModel(),
            stream_factory=lambda **kwargs: FakeStream(),
        )
        self.assertTrue(engine.available)
        self.assertEqual(engine.listen_once(timeout=3), "Bonjour")


class TTSEngineTest(unittest.TestCase):
    def test_voice_url_is_valid_and_safe(self):
        self.assertEqual(
            TTSEngine.voice_url("fr_FR-siwis-medium"),
            "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx",
        )
        with self.assertRaises(ValueError):
            TTSEngine.voice_url("../secret")

    def test_custom_speaker_receives_text(self):
        spoken = []
        engine = TTSEngine(speaker=spoken.append)
        self.assertTrue(engine.speak(" Bonjour "))
        self.assertEqual(spoken, ["Bonjour"])
        self.assertFalse(engine.speak(""))


if __name__ == "__main__":
    unittest.main()
