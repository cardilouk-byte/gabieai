import threading
import unittest

import requests

from gayb.ollama import OllamaClient, OllamaError, OllamaUnavailableError, TaskStoppedError


class FakeResponse:
    def __init__(self, status_code=200, payload=None, lines=None, text=""):
        self.status_code = status_code
        self.payload = payload
        self.lines = lines or []
        self.text = text
        self.closed = False

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def iter_lines(self):
        return iter(self.lines)

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, get_response=None, post_response=None):
        self.get_response = get_response
        self.post_response = post_response
        self.post_calls = []

    def get(self, url, timeout):
        self.get_url = url
        self.get_timeout = timeout
        return self.get_response

    def post(self, url, json, stream, timeout):
        self.post_calls.append(
            {"url": url, "json": json, "stream": stream, "timeout": timeout}
        )
        return self.post_response


class OllamaClientTest(unittest.TestCase):
    def test_list_models(self):
        response = FakeResponse(payload={"models": [{"name": "qwen3.5:4b"}]})
        session = FakeSession(get_response=response)
        client = OllamaClient(session=session)
        self.assertEqual(client.list_models(), ["qwen3.5:4b"])
        self.assertTrue(response.closed)
        self.assertEqual(session.get_url, "http://127.0.0.1:11434/api/tags")

    def test_chat_concatenates_streamed_chunks(self):
        response = FakeResponse(
            lines=[
                b'{"message":{"content":"Bonjour"},"done":false}',
                b'{"message":{"content":" !"},"done":true}',
            ]
        )
        session = FakeSession(post_response=response)
        client = OllamaClient(session=session)
        result = client.chat("qwen3.5:4b", [{"role": "user", "content": "Salut"}])
        self.assertEqual(result, "Bonjour !")
        self.assertTrue(response.closed)
        self.assertTrue(session.post_calls[0]["stream"])
        self.assertEqual(session.post_calls[0]["json"]["model"], "qwen3.5:4b")

    def test_stop_before_request(self):
        event = threading.Event()
        event.set()
        session = FakeSession()
        client = OllamaClient(session=session)
        with self.assertRaises(TaskStoppedError):
            client.chat("qwen3.5:4b", [], cancel_event=event)
        self.assertEqual(session.post_calls, [])

    def test_http_error_is_explicit(self):
        response = FakeResponse(status_code=503, text="indisponible")
        session = FakeSession(post_response=response)
        client = OllamaClient(session=session)
        with self.assertRaises(OllamaError):
            client.chat("qwen3.5:4b", [])
        self.assertTrue(response.closed)

    def test_connection_error_is_explicit(self):
        class BrokenSession:
            def get(self, url, timeout):
                raise requests.ConnectionError("hors ligne")

        client = OllamaClient(session=BrokenSession())
        with self.assertRaises(OllamaUnavailableError):
            client.list_models()


if __name__ == "__main__":
    unittest.main()
