import tempfile
import unittest
from pathlib import Path

from gayb.storage import GaybStore


class GaybStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = GaybStore(":memory:")

    def test_history_preserves_order_and_limit(self):
        self.store.add_message("user", "Bonjour")
        self.store.add_message("assistant", "Salut")
        self.store.add_message("user", "Comment vas-tu ?")
        history = self.store.history(limit=2)
        self.assertEqual([message["role"] for message in history], ["assistant", "user"])
        self.assertEqual(history[-1]["content"], "Comment vas-tu ?")

    def test_actions_are_persisted(self):
        self.store.add_action("chat", "running")
        self.store.add_action("chat", "completed", model="qwen3.5:4b")
        actions = self.store.actions()
        self.assertEqual([action["status"] for action in actions], ["running", "completed"])
        self.assertEqual(actions[-1]["model"], "qwen3.5:4b")

    def test_memory_round_trip(self):
        self.store.set_memory("Langue Préférée", "fr")
        self.assertEqual(self.store.get_memory("langue_preferee"), "fr")
        self.assertTrue(self.store.delete_memory("LANGUE-PREFEREE"))
        self.assertIsNone(self.store.get_memory("langue_preferee"))

    def test_secrets_are_not_stored(self):
        with self.assertRaises(ValueError):
            self.store.set_memory("api_key", "secret")
        with self.assertRaises(ValueError):
            self.store.set_memory("preference", "sk-test-secret")

    def test_database_survives_reopening(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gayb.sqlite3"
            store = GaybStore(path)
            store.add_message("user", "persistant")
            store.close()
            reopened = GaybStore(path)
            try:
                self.assertEqual(reopened.history()[0]["content"], "persistant")
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
