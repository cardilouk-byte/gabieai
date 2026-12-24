import tempfile
import unittest
from pathlib import Path

from gayb.autostart import AutostartError, WindowsAutostart
from gayb.documents import DocumentManager
from gayb.files import FileManager, FileManagerError
from gayb.search import WebSearch
from gayb.vision import VisionAnalyzer


class FileManagerTest(unittest.TestCase):
    def test_read_write_list_delete_inside_root(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = FileManager(directory)
            manager.write_text("notes/test.txt", "bonjour")
            self.assertEqual(manager.read_text("notes/test.txt"), "bonjour")
            self.assertEqual(manager.list_files("notes")[0]["name"], "test.txt")
            manager.delete("notes/test.txt")
            with self.assertRaises(FileManagerError):
                manager.read_text("notes/test.txt")

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = FileManager(directory)
            with self.assertRaises(FileManagerError):
                manager.read_text("../secret.txt")


class DocumentManagerTest(unittest.TestCase):
    def test_text_docx_xlsx_and_pdf_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = DocumentManager(directory)
            for suffix in (".txt", ".docx", ".xlsx", ".pdf"):
                path = f"document{suffix}"
                manager.create(path, "Nom;Valeur\nAlice;10" if suffix == ".xlsx" else "Bonjour GAYB")
                self.assertTrue(manager.read(path).strip())


class FakeResponse:
    status_code = 200
    text = """
    <a class='result__a' href='https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com'>Example</a>
    <a class='result__snippet' href='#'>A snippet</a>
    """


class FakeSession:
    def get(self, url, timeout):
        return FakeResponse()


class SearchTest(unittest.TestCase):
    def test_parses_results(self):
        results = WebSearch(session=FakeSession()).search("example")
        self.assertEqual(results[0]["title"], "Example")
        self.assertEqual(results[0]["url"], "https://example.com")
        self.assertEqual(results[0]["snippet"], "A snippet")


class FakeVisionClient:
    def __init__(self):
        self.calls = []

    def list_models(self):
        return ["qwen3vl:2b", "qwen3.5:4b"]

    def chat(self, model, messages, images=None):
        self.calls.append({"model": model, "messages": messages, "images": images})
        return "analyse"


class VisionTest(unittest.TestCase):
    def test_image_and_document_analysis(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new("RGB", (4, 4), "red").save(root / "image.png")
            (root / "doc.txt").write_text("Document GAYB", encoding="utf-8")
            files = FileManager(root)
            client = FakeVisionClient()
            analyzer = VisionAnalyzer(client, files)
            self.assertEqual(analyzer.analyze_image("image.png"), "analyse")
            self.assertEqual(len(client.calls[0]["images"]), 1)
            self.assertEqual(analyzer.analyze_document("doc.txt"), "analyse")
            self.assertIn("Document GAYB", client.calls[1]["messages"][-1]["content"])


class FakeRegistryKey:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeWinreg:
    HKEY_CURRENT_USER = object()
    KEY_SET_VALUE = 1
    REG_SZ = 1

    def __init__(self):
        self.values = {}
        self.key = FakeRegistryKey(self.values)

    def OpenKey(self, *args):
        return self.key

    def QueryValueEx(self, key, name):
        if name not in key.values:
            raise FileNotFoundError(name)
        return key.values[name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        key.values[name] = value

    def DeleteValue(self, key, name):
        if name not in key.values:
            raise FileNotFoundError(name)
        del key.values[name]


class AutostartTest(unittest.TestCase):
    def test_registry_toggle(self):
        registry = FakeWinreg()
        autostart = WindowsAutostart(registry=registry, platform_name="win32")
        autostart.set_enabled(True, '"python.exe" "main.py"')
        self.assertTrue(autostart.is_enabled())
        autostart.set_enabled(False)
        self.assertFalse(autostart.is_enabled())

    def test_non_windows_is_explicit(self):
        with self.assertRaises(AutostartError):
            WindowsAutostart(platform_name="linux").is_enabled()


if __name__ == "__main__":
    unittest.main()
