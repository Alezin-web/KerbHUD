"""Int/Gap ao vivo, LED do iRacing e picos de redução."""
import unittest

from kerbhud.core.history import TelemetryHistory
from kerbhud.core.livegap import live_gaps
from kerbhud.core.model import CarState, Inputs, Sim, Snapshot
from kerbhud.core.viewmodel import shift_lights


def car(idx, pos, laps, pct, cls="A", lap=100.0):
    return CarState(idx=idx, position=pos, class_name=cls, laps_completed=laps, lap_dist_pct=pct, est_lap_time=lap)


class LiveGapTest(unittest.TestCase):
    def test_gap_follows_track_position_each_read(self):
        est = {1: 50.0, 2: 45.0}
        a = [car(1, 1, 3, 0.50), car(2, 2, 3, 0.45)]
        g = live_gaps(a, est.get)
        self.assertAlmostEqual(g[2][1], 5.0)
        est = {1: 50.0, 2: 40.0}  # um instante depois o de trás ficou mais longe: o gap muda sem cruzar a linha
        a = [car(1, 1, 3, 0.50), car(2, 2, 3, 0.40)]
        self.assertAlmostEqual(live_gaps(a, est.get)[2][1], 10.0)

    def test_leader_zero_and_cumulative_and_class_relative(self):
        est = {1: 50.0, 2: 45.0, 3: 30.0, 9: 10.0}
        cars = [car(1, 1, 3, 0.5), car(2, 2, 3, 0.45), car(3, 3, 3, 0.3), car(9, 4, 3, 0.1, cls="B")]
        g = live_gaps(cars, est.get)
        self.assertEqual(g[1], (0.0, None))
        self.assertAlmostEqual(g[3][0], 20.0)
        self.assertEqual(g[9], (0.0, None))  # líder da outra classe

    def test_lapped_car_and_line_crossing(self):
        est = {1: 2.0, 2: 98.0}  # o líder acabou de cruzar a linha; o outro está para cruzar (uma volta atrás em contagem)
        g = live_gaps([car(1, 1, 4, 0.02), car(2, 2, 3, 0.98)], est.get)
        self.assertAlmostEqual(g[2][1], 4.0)

    def test_without_est_time_uses_lap_fraction_and_without_lap_time_nothing(self):
        g = live_gaps([car(1, 1, 3, 0.5), car(2, 2, 3, 0.4)], lambda i: None)
        self.assertAlmostEqual(g[2][1], 10.0)
        self.assertEqual(live_gaps([car(1, 1, 3, 0.5, lap=None), car(2, 2, 3, 0.4, lap=None)], lambda i: None), {})


class ShiftBlinkTest(unittest.TestCase):
    def test_game_blink_overrides_threshold(self):
        self.assertEqual(shift_lights(0.5, "sim", 12, blink=True), (6, True))
        self.assertEqual(shift_lights(1.0, "sim", 12, blink=False), (12, False))
        self.assertTrue(shift_lights(1.0, "sim", 12)[1])


if __name__ == "__main__":
    unittest.main()


class ShiftLearnTest(unittest.TestCase):
    def test_learns_from_full_throttle_upshifts(self):
        from kerbhud.core.shiftlearn import ShiftLearner
        s = ShiftLearner()
        self.assertEqual(s.reference(8000.0), 8000.0)  # ainda não aprendeu: RPM máximo
        t = 0.0
        for g in (2, 3, 4):  # sobe até 7200 com acelerador a fundo e troca
            for r in (6800, 7000, 7200):
                t += 0.1
                s.observe(g, r, 1.0, 8000.0, t)
            t += 0.1
            s.observe(g + 1, 5600, 1.0, 8000.0, t)
        self.assertEqual(s.reference(8000.0), 7200)
        s.observe(5, 8100, 1.0, 8000.0, t + 0.1)
        self.assertLessEqual(s.reference(8000.0), 8000.0)

    def test_ignores_early_or_part_throttle_shifts_and_resets_on_new_car(self):
        from kerbhud.core.shiftlearn import ShiftLearner
        s = ShiftLearner()
        s.observe(2, 5000, 1.0, 8000.0, 0.0); s.observe(3, 3500, 1.0, 8000.0, 0.1)  # troca precoce
        s.observe(3, 7500, 0.4, 8000.0, 1.0); s.observe(4, 6000, 0.4, 8000.0, 1.1)  # acelerador parcial
        self.assertEqual(s.reference(8000.0), 8000.0)
        for k, g in enumerate((2, 3, 4)):
            s.observe(g, 7000, 1.0, 8000.0, 2.0 + k); s.observe(g + 1, 5000, 1.0, 8000.0, 2.05 + k)
        self.assertEqual(s.reference(8000.0), 7000)
        s.observe(2, 9000, 1.0, 10000.0, 9.0)  # outro carro (RPM máximo muda)
        self.assertEqual(s.reference(10000.0), 10000.0)


class LmuFlagsTest(unittest.TestCase):
    def test_adapts_when_rest_value_changes_and_ignores_all_sectors_changing(self):
        from kerbhud.core.sectorflags import SectorFlagWatch
        t = [0.0]
        w = SectorFlagWatch(clock=lambda: t[0])
        for _ in range(100):
            t[0] += 0.1
            w.update([0, 0, 0])
        for _ in range(20):  # o jogo passa a usar outro valor em TODOS os setores (ex.: entrou na pista): não é amarela
            t[0] += 0.1
            self.assertFalse(w.update([1, 1, 1]))
        for _ in range(1500):  # e depois de um tempo esse vira o normal
            t[0] += 0.1
            w.update([1, 1, 1])
        self.assertEqual(w.baseline(0), 1)
        t[0] += 0.1
        w.update([1, 5, 1])
        t[0] += 0.6
        self.assertTrue(w.update([1, 5, 1]))  # amarela de verdade num setor

    def test_checkered_when_player_finishes_and_expires(self):
        from types import SimpleNamespace as NS
        from kerbhud.core.sectorflags import FinishWatch
        from kerbhud.providers.lmu import lmu_flags
        t = [0.0]
        f = FinishWatch(clock=lambda: t[0])
        f.update(False)
        self.assertFalse(f.visible)
        f.update(True)
        me = NS(mFlag=0, mUnderYellow=False)
        self.assertEqual(lmu_flags(5, me, False, f.visible), ["checkered", "green"])
        t[0] += 30.0
        f.update(True)
        self.assertFalse(f.visible)


class RadarPart1Test(unittest.TestCase):
    def _cars(self):
        from types import SimpleNamespace as NS
        from kerbhud.core.model import CarStatus, PlayerPose, SessionState
        from kerbhud.core.radar import RadarCar
        me = CarState(idx=0, is_player=True, position=5, laps_completed=3, lap_dist_pct=0.50)
        snap = Snapshot(sim=Sim.LMU, connected=True, cars=[me], player_idx=0, session=SessionState(track_length_m=5000.0),
                        pose=PlayerPose(forward=(0.0, 1.0), left=(-1.0, 0.0)))
        return snap, me, CarStatus, RadarCar

    def test_edge_alpha(self):
        from kerbhud.core.radar import edge_alpha
        self.assertEqual(edge_alpha(10, 30), 1.0)
        self.assertAlmostEqual(edge_alpha(27, 30), 0.5)
        self.assertEqual(edge_alpha(31, 30), 0.0)

    def test_lap_kind_uses_track_position_not_just_lap_counter(self):
        from kerbhud.core.radar import lap_kind
        snap, me, CS, RC = self._cars()
        same_line = CarState(idx=1, position=6, laps_completed=3, lap_dist_pct=0.505)
        ahead = CarState(idx=2, position=2, laps_completed=4, lap_dist_pct=0.505)
        behind = CarState(idx=3, position=8, laps_completed=2, lap_dist_pct=0.505)
        leader = CarState(idx=4, position=1, laps_completed=3, lap_dist_pct=0.51)
        pit = CarState(idx=5, position=7, laps_completed=3, lap_dist_pct=0.51, status=CS.PITS)
        y = 0.005 * 5000.0
        self.assertEqual(lap_kind(RC(same_line, 0, y), snap), "same")
        self.assertEqual(lap_kind(RC(ahead, 0, y), snap), "ahead")
        self.assertEqual(lap_kind(RC(behind, 0, y), snap), "behind")
        self.assertEqual(lap_kind(RC(leader, 0, y), snap), "leader")
        self.assertEqual(lap_kind(RC(pit, 0, y), snap), "pit")
        # cruzando a linha: ele já passou (volta 4, pct 0.001) e eu ainda não (volta 3, pct 0.999): MESMA volta
        me.laps_completed, me.lap_dist_pct = 3, 0.999
        near_line = CarState(idx=6, position=6, laps_completed=4, lap_dist_pct=0.001)
        self.assertEqual(lap_kind(RC(near_line, 0, 0.002 * 5000.0), snap), "same")

    def test_car_angle(self):
        from kerbhud.core.radar import car_angle_deg
        snap, me, CS, RC = self._cars()  # minha frente = (0, 1), esquerda = (-1, 0)
        straight = CarState(idx=1, fwd_x=0.0, fwd_z=1.0)
        self.assertAlmostEqual(car_angle_deg(snap, straight), 0.0)
        right = CarState(idx=2, fwd_x=1.0, fwd_z=0.0)  # aponta para a minha DIREITA: gira 90° no sentido horário
        self.assertAlmostEqual(car_angle_deg(snap, right), 90.0)
        left = CarState(idx=3, fwd_x=-1.0, fwd_z=0.0)
        self.assertAlmostEqual(car_angle_deg(snap, left), -90.0)
        self.assertIsNone(car_angle_deg(snap, CarState(idx=4)))

    def test_option_getters_fall_back(self):
        from kerbhud.core.radar import get_car_colors, get_rings
        self.assertEqual(get_car_colors({"car_colors": "xx"}), "class")
        self.assertEqual(get_rings({"rings": "3"}), "3")
        self.assertEqual(get_rings({"rings": 9}), "1")
