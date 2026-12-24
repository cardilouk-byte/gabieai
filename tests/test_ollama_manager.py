import unittest

from gayb.ollama import OllamaClient


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload or {}
        self.status_code = status_code
        self.text = ""
        self.closed = False

    def json(self):
        return self.payload

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self):
        self.post_calls = []

    def get(self, url, timeout):
        if url.endswith("/api/tags"):
            return FakeResponse(
                {
                    "models": [
                        {"name": "qwen3.5:4b", "size": 1024, "modified_at": "today"}
                    ]
                }
            )
        if url.endswith("/api/ps"):
            return FakeResponse({"models": [{"name": "qwen3.5:4b", "size_vram": 1024}]})
        return FakeResponse(status_code=404)

    def post(self, url, json, stream, timeout):
        self.post_calls.append({"url": url, "json": json, "stream": stream})
        return FakeResponse({"done": True})


class OllamaManagerApiTest(unittest.TestCase):
    def test_details_running_load_and_unload(self):
        session = FakeSession()
        client = OllamaClient(session=session)
        self.assertEqual(client.list_model_details()[0]["size"], 1024)
        self.assertEqual(client.running_models()[0]["name"], "qwen3.5:4b")
        client.load_model("qwen3.5:4b")
        client.unload_model("qwen3.5:4b")
        self.assertEqual(session.post_calls[0]["json"]["keep_alive"], "5m")
        self.assertEqual(session.post_calls[1]["json"]["keep_alive"], 0)
        self.assertTrue(all(call["url"].endswith("/api/generate") for call in session.post_calls))
        self.assertFalse(any("pull" in call["url"] or "delete" in call["url"] for call in session.post_calls))


if __name__ == "__main__":
    unittest.main()
