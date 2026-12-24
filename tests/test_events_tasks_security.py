import threading
import time
import unittest

from gayb.events import EventBus
from gayb.security import PermissionManager
from gayb.tasks import TaskManager


class EventBusTest(unittest.TestCase):
    def test_publish_subscribe_and_history(self):
        bus = EventBus()
        received = []
        bus.subscribe("chat", received.append)
        event = bus.emit("chat", message="bonjour")
        self.assertEqual(received, [event])
        self.assertEqual(bus.history("chat")[-1]["message"], "bonjour")

    def test_rejects_invalid_subscription(self):
        with self.assertRaises(ValueError):
            EventBus().subscribe("", lambda event: None)


class TaskManagerTest(unittest.TestCase):
    def test_pause_resume_and_stop_are_cooperative(self):
        manager = TaskManager()
        started = threading.Event()
        release = threading.Event()

        def callback(control):
            started.set()
            control.checkpoint()
            release.wait(2)
            control.checkpoint()

        task_id = manager.submit("longue tâche", callback)
        self.assertTrue(started.wait(1))
        manager.pause(task_id)
        self.assertEqual(manager.get(task_id)["status"], "paused")
        manager.resume(task_id)
        manager.stop(task_id)
        release.set()
        self.assertTrue(manager.shutdown())
        self.assertEqual(manager.get(task_id)["status"], "stopped")

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(KeyError):
            TaskManager().get("absent")


class PermissionManagerTest(unittest.TestCase):
    def test_safe_actions_are_allowed_and_dangerous_fail_closed(self):
        permissions = PermissionManager()
        self.assertTrue(permissions.request("chat", risk="safe"))
        self.assertFalse(permissions.request("open_app", "calc", risk="dangerous"))

    def test_confirmation_and_explicit_decisions(self):
        permissions = PermissionManager(confirm_callback=lambda action, target: True)
        self.assertTrue(permissions.request("open_app", "calc", risk="dangerous"))
        permissions.deny("open_app", "calc")
        self.assertFalse(permissions.request("open_app", "calc", risk="dangerous"))
        permissions.allow("open_app", "calc")
        self.assertTrue(permissions.request("open_app", "calc", risk="dangerous"))

    def test_confirmation_can_be_disabled_explicitly(self):
        permissions = PermissionManager()
        permissions.set_confirmation_required(False)
        self.assertTrue(permissions.request("open_app", "calc", risk="dangerous"))

    def test_unknown_risk_is_rejected_even_without_confirmation(self):
        permissions = PermissionManager()
        permissions.set_confirmation_required(False)
        with self.assertRaises(ValueError):
            permissions.request("open_app", risk="inconnu")


if __name__ == "__main__":
    unittest.main()
