import unittest

from kerbhud.core.sectorflags import SectorFlagWatch
from kerbhud.core.sectormap import SectorLearner, yellow_spans
from kerbhud.core.slipwheels import PEAK_HOLD_S, SlipPeaks, slip_wheels, wheel_slip_deg
from kerbhud.core.model import CarState, SessionState, Snapshot, TireSet, TireWheel


class Wheels(unittest.TestCase):
    def test_slip_from_velocities(self):
        self.assertAlmostEqual(wheel_slip_deg(2.0, 20.0), 5.71, places=1)
        self.assertAlmostEqual(wheel_slip_deg(-2.0, -20.0), -5.71, places=1)  # sinal = lado do deslize
        self.assertIsNone(wheel_slip_deg(1.0, 1.0))  # devagar: sem valor
        self.assertIsNone(wheel_slip_deg(float("nan"), 20.0))

    def test_slip_wheels_none_without_data(self):
        s = Snapshot(connected=True, tires=TireSet(wheels={"fl": TireWheel()}))
        self.assertIsNone(slip_wheels(s))
        s = Snapshot(connected=True, tires=TireSet(wheels={"fl": TireWheel(slip_deg=3.0)}))
        self.assertEqual(slip_wheels(s)["fl"], 3.0)
        self.assertIsNone(slip_wheels(s)["rr"])

    def test_peak_holds_then_decays(self):
        pk = SlipPeaks()
        pk.update({"fl": 2.0}, 0.0)
        self.assertEqual(pk.update({"fl": 8.0}, 1.0)["fl"], 8.0)
        self.assertEqual(pk.update({"fl": 3.0}, 1.0 + PEAK_HOLD_S - 0.1)["fl"], 8.0)  # ainda segurando
        later = pk.update({"fl": 3.0}, 1.0 + PEAK_HOLD_S + 1.5)["fl"]
        self.assertLess(later, 8.0)
        self.assertGreaterEqual(later, 3.0)
        self.assertEqual(pk.update({"fl": -9.0}, 20.0)["fl"], 9.0)  # usa o valor absoluto


class Sectors(unittest.TestCase):
    def test_yellow_spans(self):
        self.assertEqual(yellow_spans([0.0, 0.3, 0.7], [False, True, True]), [(0.3, 0.7), (0.7, 1.0)])
        self.assertEqual(yellow_spans(None, [True]), [])
        self.assertEqual(yellow_spans([0.0, 0.5], [False, False]), [])

    def test_watch_reports_which_sector(self):
        t = [0.0]
        w = SectorFlagWatch(clock=lambda: t[0])
        for _ in range(80):
            t[0] += 0.1
            w.update([0, 0, 0])
        for _ in range(8):
            t[0] += 0.1
            w.update([0, 5, 0])
        self.assertEqual(w.active, [False, True, False])

    def test_learner_uses_iracing_starts_or_learns_from_sector_changes(self):
        s = Snapshot(connected=True, session=SessionState(sector_starts=[0.0, 0.33, 0.66]))
        self.assertEqual(SectorLearner().update(s), [0.0, 0.33, 0.66])
        L = SectorLearner()
        class T:  # noqa
            def __init__(self, sec): self.sector = sec
        def snap(pct, sec):
            return Snapshot(connected=True, cars=[CarState(idx=0, is_player=True, lap_dist_pct=pct)], player_idx=0,
                            session=SessionState(sector_yellow=[False, False, False]), timing=T(sec))
        got = None
        for pct, sec in ((0.1, 0), (0.32, 0), (0.34, 1), (0.5, 1), (0.65, 1), (0.67, 2), (0.9, 2), (0.01, 0)):
            got = L.update(snap(pct, sec))
        self.assertEqual(got, [0.0, 0.34, 0.67])
