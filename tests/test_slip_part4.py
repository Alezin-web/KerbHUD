import math
import unittest

from kerbhud.core.history import TelemetryHistory
from kerbhud.core.slip import MIN_SPEED_MS, RANGE_DEG, body_slip_deg, format_slip, slip_unit
from kerbhud.core.viewmodel import enabled_lanes, get_channels
from test_demo_coverage import at


class BodySlip(unittest.TestCase):
    def test_straight_and_sides(self):
        self.assertAlmostEqual(body_slip_deg(30.0, 0.0), 0.0)
        self.assertAlmostEqual(body_slip_deg(30.0, 30.0), 45.0)
        self.assertAlmostEqual(body_slip_deg(30.0, -30.0), -45.0)
        self.assertAlmostEqual(body_slip_deg(20.0, 20.0 * math.tan(math.radians(7))), 7.0)

    def test_no_value_when_slow_reverse_or_missing(self):
        self.assertIsNone(body_slip_deg(MIN_SPEED_MS - 0.1, 1.0))
        self.assertIsNone(body_slip_deg(-10.0, 2.0))
        self.assertIsNone(body_slip_deg(None, 1.0))
        self.assertIsNone(body_slip_deg(float("nan"), 1.0))

    def test_unit_and_text(self):
        self.assertEqual(slip_unit(None), 0.5)
        self.assertEqual(slip_unit(0.0), 0.5)
        self.assertEqual(slip_unit(RANGE_DEG), 1.0)
        self.assertEqual(slip_unit(-99.0), 0.0)
        self.assertEqual(format_slip(None), "-")
        self.assertEqual(format_slip(3.14), "+3.1°")
        self.assertEqual(format_slip(-0.04), "-0.0°")


class Channel(unittest.TestCase):
    def test_slip_lane_off_by_default_and_old_options_keep_working(self):
        self.assertFalse(get_channels({})["slip"])
        self.assertNotIn("slip", [l[0] for l in enabled_lanes(get_channels({}))])
        old = {"channels": {"throttle": True, "brake": False}}  # layout antigo sem o canal novo
        self.assertFalse(get_channels(old)["slip"])
        self.assertTrue(get_channels(old)["steering"])
        self.assertIn("slip", [l[0] for l in enabled_lanes(get_channels({"channels": {"slip": True}}))])

    def test_history_carries_slip(self):
        h = TelemetryHistory()
        s = at("corrida", 20)
        s.inputs.slip_deg = 4.5
        h.on_snapshot(s, now=1.0)
        self.assertEqual(h.window(10.0)[-1].slip_deg, 4.5)


if __name__ == "__main__":
    unittest.main()
