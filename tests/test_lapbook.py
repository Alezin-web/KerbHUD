"""Histórico de voltas: registro de cada volta (setores, combustível, velocidade máxima, box) e destaques."""
import unittest

from kerbhud.core import lapbook as LB
from kerbhud.core.laptiming import LapTiming
from kerbhud.core.model import CarState, CarStatus, FuelState, Inputs, SessionState, Snapshot


class Sim:
    def __init__(self):
        self.done, self.fuel, self.last = 0, 50.0, None
        self.other_best = 100.0

    def snap(self, speed=60.0, sectors=(), status=CarStatus.RUNNING):
        me = CarState(idx=1, is_player=True, class_name="GT3", laps_completed=self.done, last_lap=self.last,
                      status=status, lap_dist_pct=0.0)
        rival = CarState(idx=2, class_name="GT3", best_lap=self.other_best)
        s = Snapshot(connected=True, cars=[me, rival], player_idx=1,
                     session=SessionState(active=True, track_name="Spa", session_type="Race"),
                     fuel=FuelState(level_l=self.fuel), inputs=Inputs(speed_ms=speed))
        s.timing = LapTiming(sectors=list(sectors))
        return s

    def lap(self, book, t, s1, s2, fuel=2.5, vmax=80.0, pit=False):
        book.update(self.snap(vmax, (s1,)))
        book.update(self.snap(vmax / 2, (s1, s2), CarStatus.PITS if pit else CarStatus.RUNNING))
        self.done += 1
        self.fuel -= fuel
        self.last = t
        book.update(self.snap(50.0))


class TestLapBook(unittest.TestCase):
    def test_records_laps_with_sectors_fuel_speed_and_pit(self):
        b, s = LB.LapBook(), Sim()
        b.update(s.snap())
        s.lap(b, 101.0, 30.0, 40.0)
        s.lap(b, 100.5, 29.8, 39.9, fuel=2.4, vmax=82.0)
        s.lap(b, 115.0, 31.0, 45.0, pit=True)
        self.assertEqual([r.number for r in b.laps], [1, 2, 3])
        r = b.laps[0]
        self.assertEqual(r.sectors, (30.0, 40.0, 31.0))
        self.assertAlmostEqual(r.fuel_l, 2.5)
        self.assertAlmostEqual(r.vmax_kmh, 80.0 * 3.6)
        self.assertTrue(b.laps[2].pit)
        v = LB.build_view(b, s.snap(), 8)
        self.assertEqual([x.rec.number for x in v.rows], [3, 2, 1])  # a mais nova em cima
        self.assertEqual(v.best_s, 100.5)
        self.assertEqual(v.rows[1].kind, "my_best")  # o rival tem 100.0 na classe: a minha não é a da classe
        self.assertAlmostEqual(v.rows[2].delta_s, 0.5)
        self.assertIsNone(v.rows[0].delta_s)  # volta de box: sem diferença e fora da média
        self.assertAlmostEqual(v.avg_s, 100.75)
        self.assertAlmostEqual(v.theoretical_s, 29.8 + 39.9 + 30.8)

    def test_class_best_and_reset_on_new_session(self):
        b, s = LB.LapBook(), Sim()
        s.other_best = 200.0
        b.update(s.snap())
        s.lap(b, 99.0, 30.0, 40.0)
        self.assertEqual(LB.build_view(b, s.snap(), 8).rows[0].kind, "class_best")
        other = s.snap()
        other.session.session_type = "Qualify"
        b.update(other)
        self.assertEqual(b.laps, [])

    def test_first_lap_seen_mid_way_keeps_only_its_time(self):
        b, s = LB.LapBook(), Sim()
        first = s.snap()
        first.player().lap_dist_pct = 0.5  # abrimos o programa no meio da volta
        b.update(first)
        s.lap(b, 101.0, 30.0, 40.0)
        s.lap(b, 100.0, 30.0, 40.0)
        self.assertEqual((b.laps[0].sectors, b.laps[0].fuel_l, b.laps[0].vmax_kmh), ((), None, None))
        self.assertEqual(len(b.laps[1].sectors), 3)

    def test_options_and_size(self):
        o = LB.get_book_options({"rows": 99, "c_sectors": False})
        self.assertEqual((o.rows, "sectors" in o.columns), (8, False))
        full, less = LB.lapbook_design_size({}), LB.lapbook_design_size({"c_sectors": False})
        self.assertEqual(full[0] - less[0], LB.COL_W["sectors"])


if __name__ == "__main__":
    unittest.main()
