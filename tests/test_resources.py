import unittest
from unittest import mock

from gayb.resources import ResourceMonitor


class ResourceMonitorTest(unittest.TestCase):
    @mock.patch("gayb.resources.psutil.virtual_memory")
    def test_capacity_checks_running_models_and_ram(self, virtual_memory):
        virtual_memory.return_value = mock.Mock(
            total=8 * 1024**3,
            available=1024**3,
            percent=87.5,
        )
        monitor = ResourceMonitor(max_models=1, safety_factor=0.8)
        allowed, _ = monitor.check_capacity(512 * 1024**2, 0)
        self.assertTrue(allowed)
        allowed, _ = monitor.check_capacity(512 * 1024**2, 1)
        self.assertFalse(allowed)
        allowed, _ = monitor.check_capacity(2 * 1024**3, 0)
        self.assertFalse(allowed)
        allowed, _ = monitor.check_capacity(0, 0)
        self.assertFalse(allowed)

    @mock.patch("gayb.resources.psutil.virtual_memory")
    def test_snapshot_reports_memory(self, virtual_memory):
        virtual_memory.return_value = mock.Mock(
            total=8 * 1024**3,
            available=4 * 1024**3,
            percent=50.0,
        )
        monitor = ResourceMonitor()
        with mock.patch.object(ResourceMonitor, "_gpu_devices", return_value=[]):
            snapshot = monitor.snapshot()
        self.assertEqual(snapshot["ram_available"], 4 * 1024**3)
        self.assertEqual(snapshot["gpu"], [])


if __name__ == "__main__":
    unittest.main()
