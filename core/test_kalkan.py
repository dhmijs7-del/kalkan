"""Unit tests for the KALKAN synthetic simulator and logic."""
import csv
import os
import tempfile
import unittest

from core.data import Database, RadarSimulator
from core.logic import Kalkan, classify, classify_priority


class KalkanTests(unittest.TestCase):
    def setUp(self):
        self.radar = RadarSimulator(seed=1)
        self.db = Database(":memory:")
        self.guard = Kalkan(self.radar, self.db)

    def run_scans(self, count):
        return [c for _ in range(count) for c in self.guard.tick()[1]]

    def test_drone_vs_bird(self):
        for kind in ("drone", "bird") * 50:
            self.assertEqual(classify(self.radar.spawn(kind)), kind)

    def test_one_alert_per_drone(self):
        self.radar.spawn("drone")
        self.assertEqual(len(self.run_scans(100)), 1)

    def test_simulated_response_only_inside_zone(self):
        contact = self.radar.spawn("drone")
        self.assertFalse(self.guard.jam(contact.id))
        contact.x, contact.y = 200, 0
        self.assertTrue(self.guard.jam(contact.id))

    def test_auto_response_lands_virtual_drone(self):
        self.guard.auto_jam = True
        self.radar.spawn("drone")
        self.run_scans(150)
        self.assertEqual(self.radar.contacts, [])

    def test_login(self):
        self.assertEqual(self.db.login("guard", "guard123"), "guard")
        self.assertIsNone(self.db.login("guard", "wrong"))

    def test_reporting_and_csv(self):
        drone = self.radar.spawn("drone")
        self.radar.spawn("bird")
        drone.x, drone.y = 300, 0
        self.guard.tick()
        self.guard.jam(drone.id)
        stats = self.db.stats()
        self.assertEqual((stats["Drones detected"], stats["Birds detected"]), (1, 1))
        self.assertEqual((stats["Safe-zone alerts"], stats["Jams (simulated)"]), (1, 1))
        self.assertEqual(stats["Jam rate"], "100%")
        path = os.path.join(tempfile.mkdtemp(), "alerts.csv")
        self.assertEqual(self.db.export_csv(path, "alerts"), 2)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(len(list(csv.reader(f))), 3)

    def test_synthetic_spectrum_and_pause(self):
        dataset = self.radar.generate_dataset(5)
        self.assertEqual(len(dataset), 5)
        self.assertTrue(dataset[0].event_id.startswith("EVT-"))
        self.assertEqual(len(dataset[0].spectrum), 48)
        self.radar.stop()
        before = [(c.x, c.y) for c in self.radar.contacts]
        self.radar.step(1.0)
        after = [(c.x, c.y) for c in self.radar.contacts]
        self.assertEqual(before, after)
        self.radar.start()
        self.assertTrue(self.radar.running)

    def test_notification_priority(self):
        self.assertEqual(classify_priority("drone", 300, 500), "HIGH")
        self.assertEqual(classify_priority("drone", 600, 500), "MEDIUM")
        self.assertEqual(classify_priority("bird", 100, 500), "LOW")
        contact = self.radar.spawn("drone")
        contact.x, contact.y = 300, 0
        self.guard.tick()
        notifications = self.db.get_notifications(priority="HIGH", unread_only=True)
        self.assertGreaterEqual(len(notifications), 1)
        self.db.mark_notification_read(notifications[0][0])
        self.assertEqual(len(self.db.get_notifications(unread_only=True)), 0)


if __name__ == "__main__":
    unittest.main()
