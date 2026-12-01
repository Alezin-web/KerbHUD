import unittest

from kerbhud.core.model import (CarState, CarStatus, FuelState, SessionState, Snapshot, TireSet, TireWheel)
from kerbhud.core.stint import StintTracker, get_last_laps


def snap(laps, last=None, status=CarStatus.RUNNING, fuel=50.0, wear=100.0):
    tires = TireSet(wheels={k: TireWheel(wear_pct=wear) for k in ("fl", "fr", "rl", "rr")})
    return Snapshot(connected=True, cars=[CarState(idx=0, is_player=True, laps_completed=laps, last_lap=last, status=status)],
                    player_idx=0, session=SessionState(), fuel=FuelState(level_l=fuel), tires=tires)


class Stint(unittest.TestCase):
    def test_counts_laps_time_fuel_wear_and_rows(self):
        t = StintTracker()
        t.update(snap(3, 90.0), 0.0)
        t.update(snap(4, 91.0, fuel=47.5, wear=98.0), 91.0)
        t.update(snap(5, 90.0, fuel=45.0, wear=96.0), 181.0)
        v = t.update(snap(6, 95.0, fuel=42.5, wear=94.0), 276.0)
        self.assertEqual(v.laps, 3)
        self.assertAlmostEqual(v.time_s, 276.0)
        self.assertAlmostEqual(v.fuel_used_l, 7.5)
        self.assertAlmostEqual(v.wear_used_pct, 6.0)
        self.assertEqual(v.best_s, 90.0)
        self.assertAlmostEqual(v.avg_s, (91 + 90 + 95) / 3)
        self.assertEqual([r.number for r in v.rows], [6, 5, 4])  # mais recente primeiro
        self.assertTrue(v.rows[1].best)
        self.assertAlmostEqual(v.rows[0].delta_s, 5.0)

    def test_pit_lap_is_not_valid_and_new_stint_resets(self):
        t = StintTracker()
        t.update(snap(0), 0.0)
        t.update(snap(1, 90.0), 90.0)
        t.update(snap(1, 90.0, CarStatus.PITS), 100.0)
        v = t.update(snap(2, 120.0, CarStatus.PITS), 130.0)  # volta de entrada (concluída nos boxes)
        self.assertEqual(v.best_s, 90.0)
        v = t.update(snap(2, 120.0, fuel=60.0), 140.0)  # saiu: stint novo
        self.assertEqual((v.stint_no, v.laps, v.rows), (2, 0, []))
        self.assertIsNone(v.avg_s)

    def test_slow_lap_stays_out_of_average_and_refuel_hides_fuel(self):
        t = StintTracker()
        t.update(snap(0), 0.0)
        t.update(snap(1, 90.0), 90.0)
        v = t.update(snap(2, 130.0, fuel=70.0), 220.0)  # amarela: volta lenta; e o nível subiu (abasteceu)
        self.assertEqual(v.avg_s, 90.0)
        self.assertIsNone(v.fuel_used_l)

    def test_no_data_and_options(self):
        self.assertFalse(StintTracker().update(None, 0.0).active)
        self.assertEqual(get_last_laps({"last_laps": 8}), 8)
        self.assertEqual(get_last_laps({"last_laps": 0}), 0)
        self.assertEqual(get_last_laps({"last_laps": 4}), 5)


class PerLap(unittest.TestCase):
    def test_per_lap_fuel_wear_and_consistency(self):
        t = StintTracker()
        t.update(snap(0, fuel=50.0, wear=100.0), 0.0)
        t.update(snap(1, 90.0, fuel=48.0, wear=99.0), 90.0)
        t.update(snap(2, 92.0, fuel=46.0, wear=97.5), 182.0)
        v = t.update(snap(3, 91.0, fuel=44.0, wear=96.0), 273.0)
        self.assertAlmostEqual(v.rows[0].fuel_l, 2.0)
        self.assertAlmostEqual(v.rows[1].wear_pct, 1.5)
        self.assertGreater(v.consistency_s, 0.5)
        self.assertLess(v.consistency_s, 1.5)
