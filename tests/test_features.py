import base64
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gayb.automation import AutomationError, WindowsController
from gayb.browser import BrowserController
from gayb.creative import BlenderController, ImageGenerator


class BrowserTest(unittest.TestCase):
    def test_validates_urls(self):
        self.assertEqual(
            BrowserController.validate_url("https://example.com"),
            "https://example.com",
        )
        for invalid in ("", "file:///etc/passwd", "notaurl"):
            with self.assertRaises(ValueError):
                BrowserController.validate_url(invalid)

    def test_search_requires_a_query(self):
        with self.assertRaises(ValueError):
            BrowserController().search("  ")


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.posts = []

    def get(self, url, timeout):
        return FakeResponse()

    def post(self, url, json, timeout):
        self.posts.append((url, json))
        return FakeResponse(payload=self.payload)


class CreativeTest(unittest.TestCase):
    def test_blender_executes_without_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "blender"
            executable.write_text("", encoding="utf-8")
            calls = []

            def runner(command, **kwargs):
                calls.append((command, kwargs))
                return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

            controller = BlenderController(str(executable), runner=runner)
            ok, message = controller.run_script("print('cube')")
            self.assertTrue(ok)
            self.assertEqual(message, "ok")
            self.assertEqual(calls[0][1]["shell"] if "shell" in calls[0][1] else False, False)
            self.assertFalse(Path(calls[0][0][-1]).exists())

    def test_image_generator_saves_png(self):
        payload = {"images": [base64.b64encode(b"png-bytes").decode("ascii")]}
        session = FakeSession(payload)
        generator = ImageGenerator(session=session)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "image.png"
            ok, message = generator.generate("un chat", output)
            self.assertTrue(ok)
            self.assertEqual(output.read_bytes(), b"png-bytes")
            self.assertEqual(session.posts[0][1]["prompt"], "un chat")

    def test_image_generator_rejects_invalid_url(self):
        with self.assertRaises(ValueError):
            ImageGenerator("file:///tmp/api")


class AutomationTest(unittest.TestCase):
    def test_allowlisted_application_is_opened(self):
        calls = []
        controller = WindowsController(platform_name="win32", popen=lambda command, shell: calls.append((command, shell)))
        result = controller.open_application("calc")
        self.assertEqual(result["status"], "opened")
        self.assertEqual(calls, [(["calc.exe"], False)])

    def test_unknown_application_is_rejected(self):
        controller = WindowsController(platform_name="win32", popen=lambda *args, **kwargs: None)
        with self.assertRaises(AutomationError):
            controller.open_application("cmd")

    def test_non_windows_is_explicit(self):
        with self.assertRaises(AutomationError):
            WindowsController(platform_name="linux").open_application("calc")

    def test_open_url_validates_scheme(self):
        with patch("gayb.automation.webbrowser.open", return_value=True):
            self.assertEqual(
                WindowsController.open_url("https://example.com")["status"],
                "opened",
            )
        with self.assertRaises(ValueError):
            WindowsController.open_url("file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
