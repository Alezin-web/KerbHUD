import unittest

from kerbhud.core.fuel import Meter
from kerbhud.core.fuelsaver import build_saver
from kerbhud.core.model import CarState, CarStatus, SessionState, Snapshot
from kerbhud.core.pitstop import PitTracker, get_manual_loss


def _me(status=CarStatus.RUNNING, pct=0.5, gap=10.0, cpos=3):
    return CarState(idx=1, class_name="GT3", class_position=cpos, position=cpos, status=status, lap_dist_pct=pct,
                    best_lap=100.0, last_lap=101.0, gap_leader=gap, is_player=True)


def _snap(me, others=()):
    return Snapshot(connected=True, session=SessionState(track_name="T", session_type="Race"),
                    cars=[me, *others], player_idx=1)


def _other(idx, cpos, gap):
    return CarState(idx=idx, class_name="GT3", class_position=cpos, position=cpos, gap_leader=gap, laps_behind_leader=0,
                    car_number=str(idx))


class PitTrackerTest(unittest.TestCase):
    def test_measures_stop_and_loss(self):
        t = PitTracker()
        t.update(_snap(_me(pct=0.90)), 0.0)
        v = t.update(_snap(_me(CarStatus.PITS, pct=0.95)), 1.0)
        self.assertIsNone(v.in_box_s)
        v = t.update(_snap(_me(CarStatus.PITS, pct=0.99)), 15.0)
        self.assertAlmostEqual(v.in_pit_for_s, 14.0)
        v = t.update(_snap(_me(CarStatus.RUNNING, pct=0.05)), 31.0)
        self.assertAlmostEqual(v.in_box_s, 30.0)
        self.assertEqual(v.loss_source, "medida")
        self.assertAlmostEqual(v.loss_s, 30.0 - 100.0 * 0.10, places=6)  # 0.95 -> 0.05 = 10% da volta

    def test_garage_or_short_stop_is_not_a_stop(self):
        t = PitTracker()
        t.update(_snap(_me()), 0.0)
        t.update(_snap(_me(CarStatus.PITS)), 1.0)
        v = t.update(_snap(_me(CarStatus.GARAGE)), 40.0)
        self.assertEqual(v.stops, [])
        t.update(_snap(_me()), 41.0)
        t.update(_snap(_me(CarStatus.PITS)), 42.0)
        v = t.update(_snap(_me()), 44.0)  # 2 s: ruído
        self.assertEqual(v.stops, [])

    def test_starting_in_pits_does_not_count(self):
        t = PitTracker()
        t.update(_snap(_me(CarStatus.PITS)), 0.0)
        v = t.update(_snap(_me()), 30.0)
        self.assertEqual(v.stops, [])

    def test_manual_loss_and_exit_position(self):
        t = PitTracker()
        others = [_other(2, 4, 14.0), _other(3, 5, 25.0), _other(4, 6, 60.0), _other(5, 2, 5.0)]
        v = t.update(_snap(_me(gap=10.0, cpos=3), others), 0.0, manual_loss=20)
        self.assertEqual(v.loss_source, "manual")
        self.assertEqual(v.exit.cars_passed, 2)  # 14 e 25 estão a menos de 20 s atrás de mim
        self.assertEqual(v.exit.position, 5)
        self.assertEqual(v.exit.behind_of.idx, 3)
        v = t.update(_snap(_me(gap=10.0, cpos=3), others), 1.0, manual_loss=0)
        self.assertIsNone(v.exit)

    def test_new_session_resets(self):
        t = PitTracker()
        t.update(_snap(_me()), 0.0)
        t.update(_snap(_me(CarStatus.PITS)), 1.0)
        t.update(_snap(_me()), 31.0)
        s = _snap(_me())
        s.session.session_type = "Practice"
        self.assertEqual(t.update(s, 40.0).stops, [])

    def test_manual_option_bounds(self):
        self.assertEqual(get_manual_loss({"manual_loss_s": 25}), 25)
        self.assertEqual(get_manual_loss({"manual_loss_s": 999}), 0)
        self.assertEqual(get_manual_loss({"manual_loss_s": "x"}), 0)


class SaverTest(unittest.TestCase):
    def test_target_and_saving(self):
        m = Meter(unit="L", level=30.0, per_lap=3.0, laps_to_go=10.0, reserve=0.5, lap_used=1.0)
        v = build_saver(m, 0.5)
        self.assertAlmostEqual(v.target, 30.0 / 10.5)
        self.assertAlmostEqual(v.save_pct, (1 - (30.0 / 10.5) / 3.0) * 100)
        self.assertEqual(v.state, "warn")
        self.assertAlmostEqual(v.lap_expected, v.target * 0.5)
        self.assertAlmostEqual(v.lap_margin, v.target * 0.5 - 1.0)

    def test_ok_when_pace_is_enough_and_danger_when_far(self):
        self.assertEqual(build_saver(Meter(unit="L", level=40.0, per_lap=3.0, laps_to_go=10.0, reserve=0.5), 0.2).state, "ok")
        self.assertEqual(build_saver(Meter(unit="L", level=20.0, per_lap=3.0, laps_to_go=10.0, reserve=0.5), 0.2).state, "danger")

    def test_no_end_no_target(self):
        v = build_saver(Meter(unit="L", level=20.0, per_lap=3.0), 0.5)
        self.assertIsNone(v.target)
        self.assertIsNone(build_saver(None, 0.5).target)

    def test_no_lap_bar_after_refuel_or_at_start(self):
        m = Meter(unit="L", level=30.0, per_lap=3.0, laps_to_go=10.0, reserve=0.5, lap_used=None)
        self.assertIsNone(build_saver(m, 0.5).lap_margin)
        m.lap_used = 0.1
        self.assertIsNone(build_saver(m, 0.01).lap_margin)


if __name__ == "__main__":
    unittest.main()
