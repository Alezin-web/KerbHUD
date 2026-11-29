import unittest

from kerbhud.core.model import CarState, CarStatus, SessionState, Snapshot
from kerbhud.core.spotter import ALONGSIDE_WINDOW_M, side_offsets

TRACK = 4000.0


def _snap(side, others):
    me = CarState(idx=0, is_player=True, lap_dist_pct=0.5, status=CarStatus.RUNNING)
    cars = [me] + [CarState(idx=i + 1, lap_dist_pct=0.5 + d / TRACK, status=CarStatus.RUNNING) for i, d in enumerate(others)]
    return Snapshot(connected=True, session=SessionState(track_length_m=TRACK), cars=cars, player_idx=0, side_traffic=side)


class IracingOffsetsTest(unittest.TestCase):
    def test_nearest_car_on_the_occupied_side(self):
        l, r = side_offsets(_snap((1, 0), [3.0, -20.0]))
        self.assertAlmostEqual(l, 3.0, places=4)
        self.assertIsNone(r)
        l, r = side_offsets(_snap((0, 1), [-4.0, 40.0]))
        self.assertIsNone(l)
        self.assertAlmostEqual(r, -4.0, places=4)

    def test_wraps_around_start_finish(self):
        me = CarState(idx=0, is_player=True, lap_dist_pct=0.999, status=CarStatus.RUNNING)
        other = CarState(idx=1, lap_dist_pct=0.001, status=CarStatus.RUNNING)  # 8 m à frente, do outro lado da linha
        s = Snapshot(connected=True, session=SessionState(track_length_m=TRACK), cars=[me, other], player_idx=0, side_traffic=(1, 0))
        self.assertAlmostEqual(side_offsets(s)[0], 0.002 * TRACK, places=3)

    def test_both_sides_none_or_far_cars_ignored(self):
        self.assertEqual(side_offsets(_snap((1, 1), [2.0, -2.0])), (None, None))
        self.assertEqual(side_offsets(_snap((0, 0), [2.0])), (None, None))
        self.assertEqual(side_offsets(_snap((1, 0), [ALONGSIDE_WINDOW_M + 5])), (None, None))

    def test_no_track_length(self):
        s = _snap((1, 0), [2.0])
        s.session.track_length_m = None
        self.assertEqual(side_offsets(s), (None, None))


if __name__ == "__main__":
    unittest.main()
