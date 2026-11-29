import unittest

from kerbhud.core.model import CarState, CarStatus, SessionState, Snapshot
from kerbhud.core.rivals import RivalTracker, get_count, get_scope


def _c(idx, cpos, pos, gap, cls="GT3", status=CarStatus.RUNNING, me=False, pct=0.5, laps=3):
    return CarState(idx=idx, driver_name=f"P{idx}", class_name=cls, class_position=cpos, position=pos, gap_leader=gap,
                    status=status, is_player=me, lap_dist_pct=pct, laps_completed=laps, best_lap=100.0, laps_behind_leader=0)


def _snap(cars, me):
    return Snapshot(connected=True, session=SessionState(track_name="T", session_type="Race"), cars=cars, player_idx=me)


class RivalsTest(unittest.TestCase):
    def test_selection_gaps_and_roles(self):
        cars = [_c(i, i, i, float(i * 2)) for i in range(1, 8)]
        v = RivalTracker().update(_snap(cars, 4), ahead=2, behind=1)
        self.assertEqual([r.role for r in v.rows], ["ahead", "ahead", "me", "behind"])
        self.assertEqual([r.car.idx for r in v.rows], [2, 3, 4, 5])
        self.assertAlmostEqual(v.rows[0].gap_s, -4.0)
        self.assertAlmostEqual(v.rows[3].gap_s, 2.0)
        self.assertIsNone(v.rows[2].gap_s)

    def test_scope_class_vs_all_and_progress_gap(self):
        cars = [_c(1, 1, 1, 0.0, "HY", pct=0.60), _c(2, 1, 2, 5.0, "GT3", pct=0.55), _c(3, 2, 3, 9.0, "GT3", me=True, pct=0.50)]
        v = RivalTracker().update(_snap(cars, 3), ahead=3, behind=3, scope="class")
        self.assertEqual([r.car.idx for r in v.rows], [2, 3])
        v = RivalTracker().update(_snap(cars, 3), ahead=3, behind=3, scope="all")
        self.assertEqual([r.car.idx for r in v.rows], [1, 2, 3])
        self.assertAlmostEqual(v.rows[0].gap_s, -(0.60 - 0.50) * 100.0)  # classe diferente: pela posição na pista

    def test_pit_counting_once_per_stop(self):
        t = RivalTracker()
        mk = lambda st: _snap([_c(1, 1, 1, 0.0, status=st), _c(2, 2, 2, 3.0, me=True)], 2)
        t.update(mk(CarStatus.RUNNING))
        t.update(mk(CarStatus.PITS)); t.update(mk(CarStatus.PITS))
        v = t.update(mk(CarStatus.RUNNING))
        self.assertEqual(v.rows[0].pits, 1)
        t.update(mk(CarStatus.PITS))
        v = t.update(mk(CarStatus.PITS))
        self.assertEqual(v.rows[0].pits, 2)
        self.assertTrue(v.rows[0].in_pit)

    def test_starting_in_pits_not_counted_and_session_reset(self):
        t = RivalTracker()
        mk = lambda st: _snap([_c(1, 1, 1, 0.0, status=st), _c(2, 2, 2, 3.0, me=True)], 2)
        v = t.update(mk(CarStatus.PITS))
        self.assertEqual(v.rows[0].pits, 0)
        t.update(mk(CarStatus.RUNNING)); t.update(mk(CarStatus.PITS))
        s = mk(CarStatus.RUNNING); s.session.session_type = "Practice"
        self.assertEqual(t.update(s).rows[0].pits, 0)

    def test_no_player_and_options(self):
        v = RivalTracker().update(Snapshot(connected=True, cars=[], player_idx=None))
        self.assertTrue(v.message)
        self.assertEqual(get_count({"rows_ahead": 9}, "rows_ahead"), 3)
        self.assertEqual(get_count({"rows_ahead": "2"}, "rows_ahead"), 2)
        self.assertEqual(get_scope({"scope": "x"}), "class")


if __name__ == "__main__":
    unittest.main()
