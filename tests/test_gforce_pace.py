import math
import unittest

from kerbhud.core.gforce import GForceTrail, get_range, get_trail
from kerbhud.core.model import CarState, SessionState, Snapshot
from kerbhud.core.pace import PaceTracker, get_avg_laps


class GForceTest(unittest.TestCase):
    def test_options_fall_back(self):
        self.assertEqual(get_range({"g_range": 99}), 3.0)
        self.assertEqual(get_range({"g_range": "2"}), 2.0)
        self.assertEqual(get_trail({"trail_s": "x"}), 2.0)
        self.assertEqual(get_trail({"trail_s": 0}), 0.0)

    def test_trail_prunes_and_peak_holds(self):
        g = GForceTrail()
        g.update(0.5, 0.0, 0.0)
        g.update(1.5, 0.5, 1.0)
        g.update(0.2, 0.0, 2.0)
        self.assertEqual(len(g.trail(2.0, 1.5)), 2)
        pk = g.peak(2.0)
        self.assertAlmostEqual(pk[2], math.hypot(1.5, 0.5))
        self.assertIsNone(g.peak(2.0 + 7.0))  # o pico some depois de um tempo
        g.update(0.1, 0.1, 10.0)
        self.assertEqual(len(g.trail(10.0, 4.0)), 1)  # os antigos saíram

    def test_no_data_clears(self):
        g = GForceTrail()
        g.update(1.0, 1.0, 0.0)
        g.update(None, None, 0.1)
        self.assertEqual(g.trail(0.1, 4.0), [])
        self.assertIsNone(g.peak(0.1))
        g.update(float("nan"), 0.0, 0.2)
        self.assertEqual(g.trail(0.2, 4.0), [])


def _car(idx, cpos, laps, last, best, name="", me=False, cls="GT3"):
    return CarState(idx=idx, driver_name=name or f"P{idx}", class_name=cls, class_position=cpos, position=cpos,
                    laps_completed=laps, last_lap=last, best_lap=best, is_player=me, gap_ahead=1.5)


def _snap(cars, me=1):
    return Snapshot(connected=True, session=SessionState(), cars=cars, player_idx=me)


class PaceTest(unittest.TestCase):
    def test_average_and_closing(self):
        t = PaceTracker()
        v = None
        for n, (mine, ahead, behind) in enumerate([(100.0, 99.0, 101.0), (100.0, 99.0, 101.0), (100.0, 99.0, 101.0)], start=1):
            v = t.update(_snap([_car(0, 1, n, ahead, 98.5), _car(1, 2, n, mine, 99.5, me=True), _car(2, 3, n, behind, 100.5)]))
        self.assertAlmostEqual(v.me.avg, 100.0)
        self.assertAlmostEqual(v.ahead.diff_avg, -1.0)  # o da frente é 1 s/volta mais rápido
        self.assertAlmostEqual(v.ahead.closing, -1.0)  # distância aumenta
        self.assertAlmostEqual(v.behind.diff_avg, 1.0)
        self.assertAlmostEqual(v.behind.closing, -1.0)  # o de trás é mais lento: distância aumenta

    def test_slow_laps_leave_the_average(self):
        t = PaceTracker()
        for n, last in enumerate([100.0, 100.0, 140.0, 100.0], start=1):  # a volta 3 foi de box
            v = t.update(_snap([_car(1, 1, n, last, 99.0, me=True)]))
        self.assertAlmostEqual(v.me.avg, 100.0)
        self.assertAlmostEqual(get_avg_laps({"avg_laps": 5}), 5)

    def test_only_same_class_and_missing_neighbors(self):
        t = PaceTracker()
        v = t.update(_snap([_car(1, 1, 3, 100.0, 99.0, me=True), _car(2, 2, 3, 90.0, 89.0, cls="LMP2")]))
        self.assertIsNone(v.ahead)
        self.assertIsNone(v.behind)
        self.assertIsNone(v.me.avg)  # ainda sem volta registrada

    def test_lap_counter_going_back_restarts(self):
        t = PaceTracker()
        for n in (1, 2, 3):
            t.update(_snap([_car(1, 1, n, 100.0, 99.0, me=True)]))
        v = t.update(_snap([_car(1, 1, 0, None, None, me=True)]))
        self.assertIsNone(v.me.avg)

    def test_waiting_without_player(self):
        v = PaceTracker().update(Snapshot(connected=True, cars=[], player_idx=None))
        self.assertTrue(v.message)


if __name__ == "__main__":
    unittest.main()
