"""Limitador de pit: estado da velocidade contra o limite, aviso sem limitador, relógio do pit lane e quando esconder."""
import unittest

from kerbhud.core import pitlimiter as PL
from kerbhud.core.model import CarState, CarStatus, Inputs, SessionState, Snapshot


def snap(speed_kmh, status=CarStatus.PITS, limiter=True, limit=60.0, t=0.0):
    me = CarState(idx=1, is_player=True, status=status)
    s = Snapshot(connected=True, cars=[me], player_idx=1, session=SessionState(active=True, pit_limit_kph=limit),
                 inputs=Inputs(speed_ms=speed_kmh / 3.6, pit_limiter=limiter))
    s.timestamp = t
    return s


class TestPitLimiter(unittest.TestCase):
    def test_states(self):
        o = PL.get_limiter_options({})
        self.assertEqual(PL.limiter_view(snap(59.5), o).state, "ok")
        self.assertEqual(PL.limiter_view(snap(62.0), o).state, "over")
        self.assertEqual(PL.limiter_view(snap(40.0), o).state, "slow")
        self.assertEqual(PL.limiter_view(snap(40.0, limit=None), o).state, "none")  # LMU sem limite e sem opção
        self.assertEqual(PL.limiter_view(snap(78.0, limit=None), PL.get_limiter_options({"limit_kph": 80})).state, "ok")

    def test_warning_without_limiter(self):
        o = PL.get_limiter_options({})
        self.assertTrue(PL.limiter_view(snap(50.0, limiter=False), o).warn_off)
        self.assertFalse(PL.limiter_view(snap(5.0, limiter=False), o).warn_off)  # parado no box
        self.assertFalse(PL.limiter_view(snap(50.0, limiter=None), o).warn_off)  # o jogo não informa

    def test_clock_and_hide(self):
        c = PL.PitClock()
        self.assertIsNone(c.update(snap(100, status=CarStatus.RUNNING, t=1.0)))
        c.update(snap(60, t=10.0))
        self.assertAlmostEqual(c.update(snap(60, t=14.5)), 4.5)
        self.assertIsNone(c.update(snap(100, status=CarStatus.RUNNING, t=20.0)))
        o = PL.get_limiter_options({})
        self.assertTrue(PL.should_hide(snap(200, status=CarStatus.RUNNING, limiter=False), o))
        self.assertFalse(PL.should_hide(snap(60), o))
        self.assertFalse(PL.should_hide(snap(200, status=CarStatus.RUNNING, limiter=False),
                                        PL.get_limiter_options({"only_in_pits": False})))


if __name__ == "__main__":
    unittest.main()
