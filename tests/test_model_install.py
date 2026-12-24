import unittest

from gayb.model_manager import ModelManager
from gayb.ollama import OllamaClient
from gayb.storage import GaybStore


class PullResponse:
    status_code = 200
    text = ""

    def iter_lines(self):
        yield b'{"status":"pulling manifest"}'
        yield b'{"status":"success"}'

    def close(self):
        pass


class PullSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json, stream, timeout):
        self.calls.append({"url": url, "json": json, "stream": stream})
        return PullResponse()


class FakeClient:
    def __init__(self, models=None):
        self.models = list(models or [])
        self.pulls = []

    def list_models(self):
        return list(self.models)

    def pull_model(self, name, cancel_event=None, progress_callback=None):
        self.pulls.append(name)
        if progress_callback is not None:
            progress_callback({"status": "success"})
        self.models.append(name)
        return {"status": "success"}


class OllamaPullTest(unittest.TestCase):
    def test_pull_uses_api_and_reports_progress(self):
        session = PullSession()
        client = OllamaClient(session=session)
        progress = []
        result = client.pull_model("qwen3.5:4b", progress_callback=progress.append)
        self.assertEqual(result["status"], "success")
        self.assertEqual(session.calls[0]["url"].endswith("/api/pull"), True)
        self.assertEqual(session.calls[0]["json"]["model"], "qwen3.5:4b")
        self.assertEqual(len(progress), 2)


class ModelInstallTest(unittest.TestCase):
    def setUp(self):
        self.store = GaybStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_install_downloads_and_verifies_model(self):
        client = FakeClient()
        manager = ModelManager(client, self.store)
        result = manager.install_model("qwen3.5:4b")
        self.assertEqual(result["status"], "installed")
        self.assertEqual(client.pulls, ["qwen3.5:4b"])

    def test_auto_install_skips_existing_and_refused(self):
        client = FakeClient(models=["already:1b"])
        manager = ModelManager(client, self.store)
        results = manager.auto_install(["already:1b", "new:1b"], confirm_callback=lambda name: False)
        self.assertEqual(results[0]["status"], "already_installed")
        self.assertEqual(results[1]["status"], "refused")
        self.assertEqual(client.pulls, [])


if __name__ == "__main__":
    unittest.main()
