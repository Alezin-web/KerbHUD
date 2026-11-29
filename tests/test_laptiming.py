import unittest

from kerbhud.core.laptiming import LapRaw, LapTimer, format_delta, format_lap, sector_state


def drive(timer, lap_no, lap_time, last, best, key="t", pit=False, start_pct=0.0, game_delta=None, step=0.25, markers=(0.33, 0.66)):
    """Anda uma volta inteira em `step` s; devolve o último LapTiming."""
    out = None
    t = start_pct * lap_time
    while t < lap_time - 1e-9:
        pct = t / lap_time
        marker = sum(1 for m in markers if pct >= m)
        out = timer.update(LapRaw(lap=lap_no, pct=pct, current_s=t, last_s=last, best_s=best, sector_marker=marker,
                                  in_pit=pit, game_delta_s=game_delta, key=key))
        t += step
    return out


class LapTimerTest(unittest.TestCase):
    def test_no_reference_no_delta_until_a_clean_lap_is_done(self):
        t = LapTimer()
        out = drive(t, 0, 90.0, None, None)
        self.assertIsNone(out.delta_s)
        self.assertFalse(out.has_reference)

    def test_delta_against_best_registered_lap_and_sectors(self):
        t = LapTimer()
        drive(t, 0, 90.0, None, None)                     # volta 1: 90,0 s (vira referência quando a volta 2 começa)
        out = t.update(LapRaw(lap=1, pct=0.0, current_s=0.0, last_s=90.0, best_s=90.0, sector_marker=0, key="t"))
        self.assertTrue(out.has_reference)
        self.assertAlmostEqual(sum(out.last_sectors), 90.0, places=1)
        self.assertEqual(len(out.last_sectors), 3)
        # volta 2 mais lenta: 0,5 s atrás no meio da volta
        mid = None
        tt = 0.0
        while tt < 45.0:
            mid = t.update(LapRaw(lap=1, pct=tt / 90.0, current_s=tt * 1.011, last_s=90.0, best_s=90.0,
                                  sector_marker=int(tt / 90.0 >= 0.33), key="t"))
            tt += 0.25
        self.assertEqual(mid.delta_source, "calculado")
        self.assertAlmostEqual(mid.delta_s, 45.0 * 0.011, delta=0.05)

    def test_best_sectors_theoretical_and_state(self):
        t = LapTimer()
        drive(t, 0, 90.0, None, None)
        drive(t, 1, 88.0, 90.0, 90.0)
        out = t.update(LapRaw(lap=2, pct=0.0, current_s=0.0, last_s=88.0, best_s=88.0, sector_marker=0, key="t"))
        self.assertEqual(len(out.best_sectors), 3)
        self.assertAlmostEqual(out.theoretical_s, 88.0, places=1)  # o melhor de cada setor é da volta 2
        self.assertEqual(sector_state(0, out.last_sectors[0], out.best_sectors), "best")
        self.assertEqual(sector_state(0, out.last_sectors[0] + 1.0, out.best_sectors), "slower")
        self.assertEqual(sector_state(5, 1.0, out.best_sectors), "none")

    def test_pit_lap_and_mid_lap_start_never_become_reference(self):
        t = LapTimer()
        drive(t, 0, 90.0, None, None, pit=True)
        out = t.update(LapRaw(lap=1, pct=0.0, current_s=0.0, last_s=90.0, best_s=90.0, sector_marker=0, key="t"))
        self.assertFalse(out.has_reference)
        t2 = LapTimer()
        drive(t2, 0, 90.0, None, None, start_pct=0.4)     # começou no meio da volta
        out = t2.update(LapRaw(lap=1, pct=0.0, current_s=0.0, last_s=90.0, best_s=90.0, sector_marker=0, key="t"))
        self.assertFalse(out.has_reference)
        self.assertEqual(out.best_sectors, [])

    def test_game_delta_is_used_when_available_and_key_change_resets(self):
        t = LapTimer()
        out = drive(t, 0, 90.0, None, None, game_delta=-0.321)
        self.assertEqual((out.delta_s, out.delta_source), (-0.321, "jogo"))
        drive(t, 0, 90.0, None, None)
        t.update(LapRaw(lap=1, pct=0.0, current_s=0.0, last_s=90.0, key="t"))
        out = t.update(LapRaw(lap=0, pct=0.1, current_s=9.0, key="outra-pista"))
        self.assertFalse(out.has_reference)

    def test_average_of_last_laps_needs_two_clean_laps(self):
        t = LapTimer()
        out = drive(t, 0, 90.0, None, None)
        self.assertIsNone(out.avg_s)
        drive(t, 1, 92.0, 90.0, 90.0)
        out = drive(t, 2, 91.0, 92.0, 90.0)
        self.assertEqual(out.avg_n, 2)
        self.assertAlmostEqual(out.avg_s, 91.0, places=3)

    def test_missing_data_gives_empty_fields(self):
        t = LapTimer()
        out = t.update(LapRaw(lap=0, pct=None, current_s=None, key="t"))
        self.assertIsNone(out.delta_s)
        self.assertIsNone(out.sector)

    def test_formatting(self):
        self.assertEqual(format_lap(83.4567), "1:23.457")
        self.assertEqual(format_lap(9.5), "9.500")
        self.assertEqual(format_lap(None), "-")
        self.assertEqual(format_delta(0.1234), "+0.123")
        self.assertEqual(format_delta(-1.5, 2), "-1.50")


if __name__ == "__main__":
    unittest.main()
