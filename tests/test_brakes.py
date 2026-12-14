"""Freios: conversão dos simuladores, faixas de temperatura, opções e o desempenho de cada freada."""
import types
import unittest

from kerbhud.core import brakes as B
from kerbhud.core.model import CarAids, CarState, Inputs, SessionState, Snapshot, BrakeState


def wheel(t, p):
    return types.SimpleNamespace(mBrakeTemp=t, mBrakePressure=p)


class TestConversions(unittest.TestCase):
    def test_lmu(self):
        st = B.lmu_brakes([wheel(520.0, 0.8), wheel(510.0, 0.79), wheel(300.0, 0.6), wheel(float("nan"), 0.5)])
        self.assertEqual(st.temps_c["fl"], 520.0)
        self.assertIsNone(st.temps_c["rr"])
        self.assertEqual(st.pressure["rl"], 0.6)
        self.assertIsNone(B.lmu_brakes([types.SimpleNamespace()] * 4))

    def test_iracing(self):
        st = B.iracing_brakes(42.0, 41.0, 30.0, None)
        self.assertEqual(st.pressure_bar["fl"], 42.0)
        self.assertIsNone(st.temps_c)
        self.assertIsNone(B.iracing_brakes(None, None, None, None))
        sc = B.PressureScale()
        self.assertEqual(sc.frac(40.0), 1.0)
        self.assertEqual(sc.frac(20.0), 0.5)


class TestTemps(unittest.TestCase):
    def test_material_and_levels(self):
        self.assertEqual(B.material_for("Hypercar", "auto"), "carbon")
        self.assertEqual(B.material_for("LMP2", "auto"), "carbon")
        self.assertEqual(B.material_for("GT3", "auto"), "steel")
        self.assertEqual(B.material_for("Hypercar", "steel"), "steel")
        self.assertEqual([B.temp_level(t, "steel") for t in (100, 300, 500, 700, 900, None)],
                         ["cold", "warm", "ok", "hot", "over", "none"])
        self.assertEqual(B.temp_level(800, "carbon"), "ok")


class TestOptions(unittest.TestCase):
    def test_items_and_size(self):
        full = B.brakes_design_size({})
        less = B.brakes_design_size({"b_history": False})
        self.assertEqual(full[1] - less[1], 22.0 + B.HIST_ROW * 4)
        self.assertEqual(B.get_brake_options({"history_n": 99}).history_n, 8)


def snap(t, speed_ms, brake, long_g=None, abs_on=False):
    me = CarState(idx=1, is_player=True, class_name="GT3")
    s = Snapshot(connected=True, cars=[me], player_idx=1, session=SessionState(active=True, session_type="Race"),
                 inputs=Inputs(brake=brake, speed_ms=speed_ms, long_g=long_g, abs_active=abs_on))
    s.timestamp = t
    return s


class TestTracker(unittest.TestCase):
    def run_zone(self, tr, t0, v0, v1, g=-1.5, n=20):
        t = t0
        for k in range(5):  # reta
            tr.update(snap(t, v0, 0.0, 0.5)); t += 0.05
        for k in range(n):  # freando
            v = v0 + (v1 - v0) * (k + 1) / n
            tr.update(snap(t, v, 0.9, g, abs_on=k < 4)); t += 0.05
        for k in range(10):  # soltou
            tr.update(snap(t, v1, 0.0, 0.3)); t += 0.05
        return t

    def test_one_braking_zone(self):
        tr = B.BrakeTracker()
        self.run_zone(tr, 0.0, 70.0, 30.0)
        b = tr.last
        self.assertIsNotNone(b)
        self.assertAlmostEqual(b.v_in_kmh, 252.0, delta=10)
        self.assertAlmostEqual(b.v_out_kmh, 108.0, delta=1)
        self.assertAlmostEqual(b.peak_g, 1.5, places=3)
        self.assertGreater(b.dist_m, 30)
        self.assertAlmostEqual(b.abs_s, 0.15, places=2)  # a 1ª leitura só abre a freada
        self.assertEqual(tr.best_g, 1.5)

    def test_small_corrections_do_not_count_and_history_is_kept(self):
        tr = B.BrakeTracker(keep=3)
        t = self.run_zone(tr, 0.0, 40.0, 38.0)  # tirou só ~7 km/h: correção, não freada
        self.assertIsNone(tr.last)
        for k in range(5):
            t = self.run_zone(tr, t, 70.0, 30.0, g=-1.0 - k * 0.1)
        self.assertEqual(len(tr.history), 3)
        self.assertAlmostEqual(tr.best_g, 1.4)

    def test_without_long_g_uses_speed_drop(self):
        tr = B.BrakeTracker()
        self.run_zone(tr, 0.0, 70.0, 30.0, g=None)
        self.assertAlmostEqual(tr.last.peak_g, (2.0 / 0.05) / B.G, places=1)

    def test_view(self):
        s = snap(0.0, 50.0, 0.4)
        s.brakes = BrakeState(temps_c={"fl": 500.0, "fr": 700.0, "rl": None, "rr": 200.0},
                              pressure={"fl": 0.4, "fr": 0.4, "rl": 0.3, "rr": 0.3})
        s.aids = CarAids(bias_front_pct=55.0)
        v = B.brake_view(s, B.get_brake_options({}))
        self.assertEqual([w.level for w in v.wheels], ["ok", "hot", "none", "cold"])
        self.assertEqual((v.bias, v.pedal, v.material), (55.0, 0.4, "steel"))


if __name__ == "__main__":
    unittest.main()
