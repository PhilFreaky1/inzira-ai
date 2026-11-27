import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ai"))

import core  # noqa: E402


class CoreTests(unittest.TestCase):
    def test_pcu_weights_rwanda_mix(self):
        detections = [
            {"cls": 3, "conf": 0.9},  # moto
            {"cls": 3, "conf": 0.9},  # moto
            {"cls": 2, "conf": 0.9},  # imodoka
            {"cls": 5, "conf": 0.9},  # bisi
            {"cls": 7, "conf": 0.9},  # ikamyo
            {"cls": 0, "conf": 0.9},  # umuntu -> ntibibarwa
        ]
        self.assertEqual(core.pcu_score(detections), 7.3)

    def test_green_time_capped_between_15_and_90(self):
        self.assertEqual(core.green_time(0), 15)
        self.assertEqual(core.green_time(10), 29)
        self.assertEqual(core.green_time(10.5), 30)
        self.assertEqual(core.green_time(1000), 90)

    def test_emergency_overrides_timer(self):
        self.assertEqual(core.green_time(3, emergency_detected=True), 999)

    def test_distance_is_short_near_kigali(self):
        # ~120 m apart around Kigali CBD
        d = core.distance_m(-1.9441, 30.0619, -1.9451, 30.0619)
        self.assertGreater(d, 100)
        self.assertLess(d, 130)

    def test_corridor_accepts_approaching_unit(self):
        ok, dist = core.approaching_junction(
            -1.9451, 30.0619, heading_deg=0,  # moving North towards junction
            junction_lat=-1.9441, junction_lon=30.0619,
        )
        self.assertTrue(ok)
        self.assertLess(dist, 400)

    def test_corridor_rejects_unit_moving_away(self):
        ok, _ = core.approaching_junction(
            -1.9451, 30.0619, heading_deg=180,  # moving South, away
            junction_lat=-1.9441, junction_lon=30.0619,
        )
        self.assertFalse(ok)

    def test_corridor_rejects_far_unit(self):
        ok, dist = core.approaching_junction(
            -1.9000, 30.0619, heading_deg=180,
            junction_lat=-1.9441, junction_lon=30.0619,
        )
        self.assertFalse(ok)
        self.assertGreater(dist, 4000)

    def test_decision_priority(self):
        wave = core.decide_signal(4, True, True)
        self.assertEqual(wave.command, "GREEN_WAVE")
        hold = core.decide_signal(4, True, False)
        self.assertEqual(hold.command, "HOLD")
        extended = core.decide_signal(6, False, False, phase_remaining_s=2)
        self.assertEqual(extended.command, "EXTEND")


if __name__ == "__main__":
    unittest.main()
