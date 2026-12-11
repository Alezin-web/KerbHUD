import unittest

from kerbhud.core.spotter import PILL_OUT_BOTTOM, PILL_OUT_TOP, SpotterTracker, pill_entry, pill_exit, pill_goal


class PillMotionTest(unittest.TestCase):
    def test_goal_runs_from_beyond_the_bottom_to_beyond_the_top(self):
        self.assertGreater(pill_goal(-5.5), 1.0)  # carro chegando por trás: pílula entra por baixo
        self.assertAlmostEqual(pill_goal(0.0), 0.5)
        self.assertLess(pill_goal(5.5), 0.0)  # carro à frente: pílula sai por cima
        self.assertEqual(pill_goal(None), 0.5)

    def test_entry_and_exit_follow_the_cars_direction(self):
        self.assertEqual(pill_entry(4.0), PILL_OUT_TOP)  # vem de frente: entra por cima
        self.assertEqual(pill_entry(-4.0), PILL_OUT_BOTTOM)
        self.assertEqual(pill_entry(None), 0.5)
        self.assertEqual(pill_exit(-0.2), PILL_OUT_TOP)  # estava no alto: sai por cima
        self.assertEqual(pill_exit(1.3), PILL_OUT_BOTTOM)

    def test_tracker_live_goes_false_at_once_while_the_warning_is_held(self):
        from kerbhud.core.model import Snapshot, SessionState

        t = [0.0]
        tr = SpotterTracker(clock=lambda: t[0])
        both = Snapshot(connected=True, session=SessionState(), side_traffic=(1, 0))
        none = Snapshot(connected=True, session=SessionState(), side_traffic=(0, 0))
        tr.update(both)
        self.assertEqual(tr.live, (True, False))
        t[0] += 0.1
        out = tr.update(none)
        self.assertEqual(tr.live, (False, False))  # saiu da lateral: a pílula já pode sair
        self.assertEqual(out[0], 1)  # mas o aviso ainda é segurado por HOLD_S
