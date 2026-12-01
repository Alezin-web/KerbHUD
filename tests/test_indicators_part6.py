import unittest

from kerbhud.core.indicators import (IndicatorTracker, enabled_keys, get_mode, indicators_design_size, max_rows,
                                     traffic_detail, visible_rows, yellow_detail)
from kerbhud.core.model import (CarDamage, CarState, CarStatus, Inputs, PlayerPose, SessionState, Snapshot)


def car(i, pct, **k):
    return CarState(idx=i, lap_dist_pct=pct, est_lap_time=100.0, **k)


def snap(cars, me=0, **k):
    s = Snapshot(connected=True, cars=cars, player_idx=me, session=k.pop("session", SessionState(track_length_m=5000.0)), **k)
    return s


def lit(inds):
    return {i.key: i for i in inds if i.lit}


class Lit(unittest.TestCase):
    def test_nothing_lit_without_data(self):
        t = IndicatorTracker()
        self.assertEqual(lit(t.update(None, 0.0)), {})
        self.assertEqual(lit(t.update(snap([car(0, 0.5, is_player=True)]), 1.0)), {})

    def test_flags_and_pit(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True, status=CarStatus.PITS)],
                 session=SessionState(track_length_m=5000.0, flags=["blue", "checkered", "yellow"], pit_limit_kph=60.0),
                 inputs=Inputs(speed_ms=25.0), pit_request=True, damage=CarDamage(repair_required_s=75.0))
        got = lit(t.update(s, 1.0))
        for k in ("blue", "finish", "yellow", "pit", "pit_req", "speeding", "repairs"):
            self.assertIn(k, got)
        self.assertEqual(got["repairs"].detail, "1:15")
        self.assertTrue(got["speeding"].detail.startswith("+30 km/h"))  # 90 km/h num limite de 60

    def test_not_speeding_without_known_limit_or_under_it(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True, status=CarStatus.PITS)], inputs=Inputs(speed_ms=25.0))
        self.assertNotIn("speeding", lit(t.update(s, 1.0)))  # limite desconhecido: não acusa
        s.session.pit_limit_kph = 60.0
        s.inputs = Inputs(speed_ms=10.0)
        self.assertNotIn("speeding", lit(t.update(s, 2.0)))

    def test_start_lights_phases_and_go(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True)], session=SessionState(start_phase="lights", start_lights=(2, 5)))
        self.assertEqual(lit(t.update(s, 0.0))["start"].detail, "●●○○○")
        s = snap([car(0, 0.5, is_player=True)], session=SessionState(start_phase="set"))
        self.assertEqual(lit(t.update(s, 1.0))["start"].detail, "SET")
        s = snap([car(0, 0.5, is_player=True)], session=SessionState(flags=["green"]))
        self.assertEqual(lit(t.update(s, 2.0))["start"].detail, "GO")  # logo depois da largada
        self.assertNotIn("start", lit(t.update(s, 2.0 + 10.0)))


class Distances(unittest.TestCase):
    def test_yellow_distance_and_side(self):
        me = car(0, 0.10, is_player=True, world_x=0.0, world_z=0.0)
        other = car(1, 0.15, world_x=40.0, world_z=0.0, under_yellow=True)  # 250 m à frente
        s = snap([me, other], pose=PlayerPose(forward=(0.0, 1.0), left=(1.0, 0.0)))
        self.assertEqual(yellow_detail(s, me), "<250m")  # à esquerda
        other.world_x = -40.0
        self.assertEqual(yellow_detail(s, me), "250m>")  # à direita
        other.world_x = 0.5
        self.assertEqual(yellow_detail(s, me), "250m")  # lateral pequena: sem lado
        s.pose = None
        self.assertEqual(yellow_detail(s, me), "250m")
        other.under_yellow = None  # o simulador não diz: nada é inventado
        self.assertEqual(yellow_detail(s, me), "")

    def test_traffic_counts_within_5_and_10_seconds(self):
        me = car(0, 0.50, is_player=True)  # volta de 100 s: 1 s = 0,01 da volta
        cars = [me, car(1, 0.53), car(2, 0.45), car(3, 0.58), car(4, 0.80)]
        d = traffic_detail(snap(cars), me)
        self.assertTrue(d.startswith("150m"))  # 0,03 da volta de 5000 m
        self.assertIn("≤5s:2", d)  # +3 s e -5 s
        self.assertIn("≤10s:3", d)  # +8 s também
        self.assertIsNone(traffic_detail(snap([me, car(1, 0.9)]), me))


class Rows(unittest.TestCase):
    def test_modes_sizes_and_selection(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True)], session=SessionState(track_length_m=5000.0, flags=["blue"]))
        inds = t.update(s, 0.0)
        self.assertEqual([i.key for i in visible_rows(inds, {})], ["blue"])
        self.assertEqual(len(visible_rows(inds, {"mode": "all"})), 12)
        self.assertEqual(len(visible_rows(inds, {"mode": "all", "ind_blue": False, "ind_pit": False})), 10)
        self.assertEqual(get_mode({"mode": "x"}), "lit")
        self.assertEqual(max_rows({"max_rows": 99}), 12)
        self.assertLess(indicators_design_size({})[1], indicators_design_size({"mode": "all"})[1])
        self.assertEqual(len(enabled_keys({"ind_fuel": False})), 11)


if __name__ == "__main__":
    unittest.main()


class FromTinyPedalIdeas(unittest.TestCase):
    """Ideias de funcionamento (não de código): excesso máximo e tempo acima do limite, relógio de box que fica em
    destaque ao sair, limitador, amarela à frente e atrás, azul com duração, tráfego ao sair dos boxes."""

    def test_speeding_keeps_max_and_time_then_fades(self):
        t = IndicatorTracker()
        me = car(0, 0.5, is_player=True, status=CarStatus.PITS)
        base = dict(session=SessionState(track_length_m=5000.0, pit_limit_kph=60.0))
        for k, kph in enumerate((50, 80, 90, 55)):
            s = snap([me], inputs=Inputs(speed_ms=kph / 3.6), **base)
            got = lit(t.update(s, float(k)))
        self.assertTrue(got["speeding"].detail.startswith("+30 km/h"))  # o maior excesso
        self.assertEqual(got["pit"].detail, "0:03")  # relógio de box
        me.status = CarStatus.RUNNING
        got = lit(t.update(snap([me], inputs=Inputs(speed_ms=20.0), **base), 4.0))
        self.assertIn("speeding", got)  # fica em destaque um tempo depois de sair
        self.assertIn("pit", got)
        self.assertNotIn("speeding", lit(t.update(snap([me], inputs=Inputs(speed_ms=20.0), **base), 20.0)))

    def test_manual_pit_limit_when_game_does_not_report(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True, status=CarStatus.PITS)], inputs=Inputs(speed_ms=25.0))
        self.assertNotIn("speeding", lit(t.update(s, 0.0, {})))
        self.assertIn("speeding", lit(t.update(s, 1.0, {"pit_limit_kph": 60})))

    def test_limiter_and_dsq(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True, status=CarStatus.DISQUALIFIED)], inputs=Inputs(speed_ms=10.0, pit_limiter=True))
        got = lit(t.update(s, 0.0))
        self.assertIn("limiter", got)
        self.assertIn("dsq", got)
        s.inputs = Inputs(speed_ms=10.0)  # o jogo não informa: não acende
        self.assertNotIn("limiter", lit(t.update(s, 1.0)))

    def test_yellow_behind_negative_and_ranges(self):
        me = car(0, 0.10, is_player=True)
        behind = car(1, 0.095, under_yellow=True)  # 25 m atrás
        s = snap([me, behind])
        self.assertEqual(yellow_detail(s, me), "-25m")
        self.assertEqual(yellow_detail(s, me, {"yellow_behind_m": 0}), "")  # atrás desligado
        ahead = car(2, 0.15, under_yellow=True)  # 250 m à frente: tem prioridade
        s.cars.append(ahead)
        self.assertEqual(yellow_detail(s, me), "250m")
        self.assertEqual(yellow_detail(s, me, {"yellow_ahead_m": 100}), "-25m")

    def test_blue_duration_and_rejoin_traffic(self):
        t = IndicatorTracker()
        me = car(0, 0.50, is_player=True)
        other = car(1, 0.49, class_name="HYPERCAR")  # 50 m atrás
        s = snap([me, other], session=SessionState(track_length_m=5000.0, flags=["blue"]))
        t.update(s, 0.0)
        self.assertEqual(lit(t.update(s, 7.0))["blue"].detail, "HYPE 7s")
        # saindo dos boxes: tempo até o carro que vem de trás
        t2 = IndicatorTracker()
        me.status = CarStatus.PITS
        t2.update(snap([me, other]), 0.0)
        me.status = CarStatus.RUNNING
        got = lit(t2.update(snap([me, other]), 1.0))
        self.assertEqual(got["traffic"].detail, "▲ 1.0s")


class YellowTimeAndFade(unittest.TestCase):
    def test_yellow_shows_elapsed_time(self):
        t = IndicatorTracker()
        s = snap([car(0, 0.5, is_player=True)], session=SessionState(track_length_m=5000.0, flags=["yellow"]))
        self.assertEqual(lit(t.update(s, 10.0))["yellow"].detail, "0s")
        self.assertEqual(lit(t.update(s, 22.0))["yellow"].detail, "12s")
        t.update(snap([car(0, 0.5, is_player=True)]), 23.0)  # bandeira saiu: o contador zera
        self.assertEqual(lit(t.update(s, 30.0))["yellow"].detail, "0s")

    def test_design_size_hugs_rows(self):
        w, h = indicators_design_size({"mode": "lit", "max_rows": 3})
        self.assertEqual(h, 3 * 24.0 + 2 * 2.0)


class Hug(unittest.TestCase):
    def test_wide_saved_window_snaps_to_design_aspect(self):
        from kerbhud.core.layout import design_size, hug_size
        dw, dh = design_size("status", {})
        nw, nh = hug_size("status", {}, 544, 102)
        self.assertAlmostEqual(nw / nh, dw / dh, places=2)
        self.assertLessEqual(nw, 544.5)
        self.assertLessEqual(nh, 102.5)
        self.assertIsNone(hug_size("status", {}, nw, nh))
        self.assertIsNone(hug_size("standings", {}, 544, 102))
