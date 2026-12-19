import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import metrics
import texts
from alerts import ALERT, RECOVERED, REPEAT, AlertManager


class AlertTests(unittest.TestCase):
    def test_alert_once_then_cooldown(self):
        m = AlertManager(cooldown=100)
        self.assertEqual(m.evaluate("ram", 90, 85, 0), ALERT)
        self.assertIsNone(m.evaluate("ram", 91, 85, 50))
        self.assertEqual(m.evaluate("ram", 92, 85, 100), REPEAT)

    def test_recovery_needs_margin(self):
        m = AlertManager(cooldown=100)
        m.evaluate("disk:/", 85, 80, 0)
        self.assertIsNone(m.evaluate("disk:/", 77, 80, 10))
        self.assertEqual(m.evaluate("disk:/", 70, 80, 20), RECOVERED)

    def test_cpu_needs_consecutive_hits(self):
        m = AlertManager(cooldown=100, required_hits={"cpu": 3})
        self.assertIsNone(m.evaluate("cpu", 99, 85, 0))
        self.assertIsNone(m.evaluate("cpu", 99, 85, 1))
        self.assertEqual(m.evaluate("cpu", 99, 85, 2), ALERT)

    def test_spike_resets(self):
        m = AlertManager(cooldown=100, required_hits={"cpu": 2})
        m.evaluate("cpu", 99, 85, 0)
        m.evaluate("cpu", 10, 85, 1)
        self.assertIsNone(m.evaluate("cpu", 99, 85, 2))

    def test_mute(self):
        m = AlertManager(cooldown=100)
        m.mute(1, 0)
        self.assertTrue(m.is_muted(30))
        self.assertFalse(m.is_muted(61))


class MetricTests(unittest.TestCase):
    def test_snapshot(self):
        s = metrics.snapshot(["/", "/yoxdur"], "")
        self.assertTrue(0 <= s["cpu"] <= 100)
        self.assertEqual(len(s["disks"]), 1)

    def test_host_path(self):
        self.assertEqual(metrics.host_path("/boot", "/hostfs"), "/hostfs/boot")
        self.assertEqual(metrics.host_path("/", ""), "/")

    def test_texts(self):
        self.assertEqual(texts.size(1536), "1.5 KB")
        self.assertEqual(texts.bar(50), "▓▓▓▓▓░░░░░")
        self.assertEqual(texts.duration(90061), "1 gün 1 saat 1 dəq")
        self.assertIn("Disk /", texts.alert("alert", "disk:/", 91, 80, "vm"))


if __name__ == "__main__":
    unittest.main()
