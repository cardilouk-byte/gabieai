import unittest

from gayb.devices import DeviceClient, DeviceError, DeviceServer
from gayb.security import PermissionManager
from gayb.tasks import TaskManager


class DeviceLoopbackTest(unittest.TestCase):
    def setUp(self):
        self.tasks = TaskManager()
        self.permissions = PermissionManager()
        self.server = DeviceServer(
            port=0,
            token="test-token",
            task_manager=self.tasks,
            permissions=self.permissions,
        )
        self.server.start()
        self.client = DeviceClient("127.0.0.1", self.server.port, "test-token")

    def tearDown(self):
        self.server.stop()
        self.tasks.shutdown()

    def test_status_and_task_list_over_loopback(self):
        self.assertEqual(self.client.status(), {"status": "ok"})
        self.assertEqual(self.client.list_tasks(), [])

    def test_invalid_token_is_refused(self):
        client = DeviceClient("127.0.0.1", self.server.port, "wrong")
        with self.assertRaises(DeviceError):
            client.status()

    def test_remote_task_stop_requires_confirmation(self):
        with self.assertRaises(DeviceError):
            self.client.stop_task("absent")

    def test_non_loopback_bind_is_rejected(self):
        with self.assertRaises(DeviceError):
            DeviceServer(host="0.0.0.0")


if __name__ == "__main__":
    unittest.main()
