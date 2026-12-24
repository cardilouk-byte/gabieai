import tempfile
import unittest
from pathlib import Path

from gayb.model_manager import EngineUnavailableError, ModelLoadRefused, ModelManager, ModelManagerError
from gayb.storage import GaybStore


class FakeResources:
    def __init__(self, allowed=True):
        self.allowed = allowed

    def snapshot(self):
        return {
            "ram_total": 8 * 1024**3,
            "ram_available": 4 * 1024**3,
            "ram_percent": 50.0,
            "gpu": [],
        }

    def check_capacity(self, size_bytes, running_count):
        if running_count:
            return False, "modèle actif"
        if size_bytes <= 0:
            return False, "taille inconnue"
        return self.allowed, "capacité" if self.allowed else "RAM insuffisante"


class FakeClient:
    def __init__(self):
        self.details = [
            {"name": "qwen3.5:4b", "size": 1024},
            {"name": "whisper-small", "size": 2048},
        ]
        self.running = []
        self.load_calls = []
        self.unload_calls = []
        self.chat_calls = []

    def list_model_details(self):
        return self.details

    def running_models(self):
        return self.running

    def load_model(self, name):
        self.load_calls.append(name)
        self.running = [{"name": name}]
        return {"done": True}

    def unload_model(self, name):
        self.unload_calls.append(name)
        self.running = []
        return {"done": True}

    def chat(self, name, messages):
        self.chat_calls.append((name, messages))
        return "réponse de test"


class ModelManagerTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.store = GaybStore(":memory:")
        self.client = FakeClient()
        self.resources = FakeResources()
        self.manager = ModelManager(
            self.client,
            self.store,
            gguf_directories=[Path(self.tempdir.name) / "model yo"],
            resources=self.resources,
        )

    def tearDown(self):
        self.store.close()
        self.tempdir.cleanup()
    def test_gguf_scan_is_read_only(self):
        folder = Path(self.tempdir.name) / "model yo"
        folder.mkdir()
        path = folder / "ggml-model-q5_k.gguf"
        path.write_bytes(b"gguf-test")
        result = self.manager.refresh()
        self.assertEqual(result["gguf_files"][0]["size_bytes"], 9)
        self.assertEqual(path.read_bytes(), b"gguf-test")
        self.assertFalse(result["gguf_files"][0]["ollama_match"])

    def test_preferences_are_persisted(self):
        self.manager.set_main_model("qwen3.5:4b")
        self.manager.set_role("reasoning", "qwen3.5:4b")
        preferences = self.manager.preferences()
        self.assertEqual(preferences["main_model"], "qwen3.5:4b")
        self.assertEqual(preferences["roles"]["reasoning"], "qwen3.5:4b")

    def test_specialized_model_cannot_be_assigned_to_conversation(self):
        with self.assertRaises(EngineUnavailableError):
            self.manager.set_role("conversation", "whisper-small")
        with self.assertRaises(EngineUnavailableError):
            self.manager.set_main_model("whisper-small")
        self.assertIsNone(self.store.get_setting("role_conversation"))
        self.assertIsNone(self.store.get_setting("main_model"))

    def test_load_is_refused_when_another_model_is_running(self):
        self.client.running = [{"name": "another-model"}]
        with self.assertRaises(ModelLoadRefused):
            self.manager.load_model("qwen3.5:4b")
        self.assertEqual(self.client.load_calls, [])

    def test_load_is_refused_when_size_is_unknown(self):
        self.client.details[0]["size"] = 0
        with self.assertRaises(ModelLoadRefused):
            self.manager.load_model("qwen3.5:4b")
        self.assertEqual(self.client.load_calls, [])

    def test_load_and_unload_use_ollama_only(self):
        result = self.manager.load_model("qwen3.5:4b")
        self.assertEqual(result["status"], "loading")
        self.assertEqual(self.client.load_calls, ["qwen3.5:4b"])
        result = self.manager.unload_model("qwen3.5:4b")
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(self.client.unload_calls, ["qwen3.5:4b"])

    def test_gguf_cannot_be_loaded_as_ollama(self):
        with self.assertRaises(ModelManagerError):
            self.manager.load_model("ggml-model-q5_k.gguf")
        self.assertEqual(self.client.load_calls, [])

    def test_test_model_and_specialized_model_guard(self):
        result = self.manager.test_model("qwen3.5:4b", "Bonjour")
        self.assertEqual(result["reply"], "réponse de test")
        self.assertEqual(len(self.client.chat_calls), 1)
        with self.assertRaises(EngineUnavailableError):
            self.manager.test_model("whisper-small", "Bonjour")


if __name__ == "__main__":
    unittest.main()
