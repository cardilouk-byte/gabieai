import threading
import unittest

from gayb.core import GaybCore, infer_task
from gayb.model_router import ModelUnavailableError
from gayb.ollama import OllamaError, TaskStoppedError
from gayb.storage import GaybStore


class FakeClient:
    def __init__(self, reply="Bonjour", models=None, error=None):
        self.reply = reply
        self.models = models or ["qwen3.5:4b"]
        self.models_error = None
        self.error = error
        self.calls = []

    def list_models(self):
        if self.models_error:
            raise self.models_error
        return self.models

    def chat(self, model, messages, cancel_event=None):
        self.calls.append({"model": model, "messages": messages})
        if cancel_event is not None and cancel_event.is_set():
            raise TaskStoppedError("arrêté")
        if self.error:
            raise self.error
        return self.reply


class FakePreferences:
    def preferences(self):
        return {
            "main_model": "qwen3.5:4b",
            "roles": {"reasoning": "deepseek-r1:1.5b"},
        }


class GaybCoreTest(unittest.TestCase):
    def setUp(self):
        self.store = GaybStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_chat_saves_conversation_and_action(self):
        client = FakeClient(reply="Salut !")
        core = GaybCore(client, self.store)
        result = core.chat("Bonjour")
        self.assertEqual(result["reply"], "Salut !")
        self.assertEqual(result["model"], "qwen3.5:4b")
        self.assertEqual(
            [message["role"] for message in self.store.history()],
            ["user", "assistant"],
        )
        self.assertEqual(
            [action["status"] for action in self.store.actions()],
            ["running", "completed"],
        )

    def test_reasoning_task_uses_reasoning_model(self):
        client = FakeClient(models=["qwen3.5:4b", "gpt-oss:20b"])
        core = GaybCore(client, self.store)
        result = core.chat("Analyse ce code")
        self.assertEqual(result["task"], "reasoning")
        self.assertEqual(result["model"], "gpt-oss:20b")

    def test_graphical_preferences_override_router(self):
        client = FakeClient(models=["qwen3.5:4b", "deepseek-r1:1.5b"])
        core = GaybCore(client, self.store, model_manager=FakePreferences())
        self.assertEqual(core.chat("Bonjour")["model"], "qwen3.5:4b")
        self.assertEqual(core.chat("Analyse ce code")["model"], "deepseek-r1:1.5b")

    def test_incompatible_preference_is_ignored(self):
        class InvalidPreferences:
            def preferences(self):
                return {"main_model": "whisper-small", "roles": {}}

        client = FakeClient(models=["whisper-small", "qwen3.5:4b"])
        core = GaybCore(client, self.store, model_manager=InvalidPreferences())
        self.assertEqual(core.chat("Bonjour")["model"], "qwen3.5:4b")

    def test_unavailable_model_is_logged_as_failure(self):
        client = FakeClient(models=["whisper-small"])
        core = GaybCore(client, self.store)
        with self.assertRaises(ModelUnavailableError):
            core.chat("Bonjour")
        self.assertEqual(self.store.actions()[-1]["status"], "failed")

    def test_stop_is_logged(self):
        event = threading.Event()
        event.set()
        core = GaybCore(FakeClient(), self.store)
        with self.assertRaises(TaskStoppedError):
            core.chat("Bonjour", cancel_event=event)
        self.assertEqual(self.store.history(), [])
        self.assertEqual(self.store.actions(), [])

    def test_empty_reply_is_a_failure(self):
        core = GaybCore(FakeClient(reply=""), self.store)
        with self.assertRaises(OllamaError):
            core.chat("Bonjour")
        self.assertEqual(self.store.actions()[-1]["status"], "failed")

    def test_infer_task(self):
        self.assertEqual(infer_task("Montre cette image"), "vision")
        self.assertEqual(infer_task("Analyse ce code"), "reasoning")
        self.assertEqual(infer_task("Bonjour"), "conversation")


if __name__ == "__main__":
    unittest.main()
