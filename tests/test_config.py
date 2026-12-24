import json
import tempfile
import unittest
from pathlib import Path

from gayb.config import load_config


class DesktopConfigTest(unittest.TestCase):
    def test_loads_json_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(
                json.dumps(
                    {
                        "ollama_url": "http://127.0.0.1:11434/",
                        "database": str(Path(directory) / "gayb.db"),
                        "gguf_directories": [str(Path(directory) / "model yo")],
                        "model_roles": {"mon-modele": "conversation"},
                        "features": {"tts_enabled": False, "device_server_port": 9000},
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(path)
            self.assertEqual(config.ollama_url, "http://127.0.0.1:11434")
            self.assertEqual(config.model_roles["mon-modele"], "conversation")
            self.assertEqual(config.gguf_directories, (Path(directory) / "model yo",))
            self.assertEqual(config.features["tts_enabled"], False)
            self.assertEqual(config.features["device_server_port"], 9000)

    def test_rejects_unknown_role(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(
                json.dumps({"model_roles": {"modele": "inconnu"}}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_config(path)

    def test_rejects_unknown_feature(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"features": {"inconnu": True}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)

    def test_rejects_invalid_auto_models(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"features": {"auto_models": "qwen3.5:4b"}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)

    def test_rejects_invalid_ollama_url(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"ollama_url": "pas-une-url"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)


if __name__ == "__main__":
    unittest.main()
