"""Motor + Híbrido: conversão dos simuladores, cores, avisos, histórico da bateria e tamanho do desenho."""
import unittest

from kerbhud.core import powertrain as P
from kerbhud.core.model import HybridState, SessionState, Snapshot


class TestConversions(unittest.TestCase):
    def test_iracing_engine_and_warnings(self):
        e = P.iracing_engine(92.0, 110.0, 4.5, 3.0, 13.8, 1.2, 0x01 | 0x04)
        self.assertEqual((e.water_c, e.oil_c, e.oil_press_bar, e.voltage, e.boost_bar), (92.0, 110.0, 4.5, 13.8, 1.2))
        self.assertEqual(e.warnings, ("water", "oil_press"))
        self.assertIsNone(P.iracing_engine(None, None, None, None, None, None, None))

    def test_iracing_hybrid(self):
        h = P.iracing_hybrid(0.62, -85000.0, 40.0, 2, 5)
        self.assertEqual((round(h.soc_pct), h.power_kw, h.state, h.lap_deploy_left_pct), (62, -85.0, "regen", 40.0))
        self.assertEqual(P.iracing_hybrid(73.0, 120000.0, None, None, None).state, "deploy")
        self.assertIsNone(P.iracing_hybrid(None, None, None, None, None))  # carro sem híbrido

    def test_lmu(self):
        e = P.lmu_engine(88.0, 105.0, 1.4, True, 2, 5)
        self.assertEqual((e.boost_bar, e.map, e.map_max, e.warnings), (1.4, 2, 5, ("overheat",)))
        h = P.lmu_hybrid(0.5, 0.55, 300.0, 6000.0, 2, 70.0, 50.0, 4.0)
        self.assertEqual((round(h.soc_pct), h.state), (55, "deploy"))
        self.assertAlmostEqual(h.power_kw, 300 * 6000 * 2 * 3.14159265 / 60 / 1000, places=2)
        self.assertLess(P.lmu_hybrid(0.5, None, 200.0, 5000.0, 3, None, None, None).power_kw, 0)  # regen
        self.assertIsNone(P.lmu_hybrid(0.5, 0.5, 0, 0, 0, None, None, None))  # estado 0 = sem motor elétrico

    def test_levels(self):
        self.assertEqual([P.temp_level("water", t) for t in (50, 90, 110, 120, None)],
                         ["cold", "ok", "hot", "over", "none"])
        self.assertEqual(P.fmt_temp(100.0, "f"), "212°F")


class TestHistoryAndSize(unittest.TestCase):
    def test_soc_history_window(self):
        hist = P.SocHistory(seconds=10)
        for k in range(30):
            s = Snapshot(connected=True, session=SessionState(active=True), hybrid=HybridState(soc_pct=50.0 + k))
            s.timestamp = 100.0 + k
            hist.update(s)
        self.assertEqual(len(hist.points), 11)
        self.assertEqual(hist.points[-1][1], 79.0)

    def test_sections_and_size(self):
        full = P.powertrain_design_size({})
        no_hyb = P.powertrain_design_size({"p_hybrid": False})
        self.assertEqual(full[1] - no_hyb[1], P.HYB_H + P.GRAPH_H)
        s = Snapshot(connected=True, session=SessionState(active=True))
        self.assertTrue(P.sections(s, P.get_power_options({})).empty)
        s.hybrid = HybridState(soc_pct=40.0)
        sec = P.sections(s, P.get_power_options({}))
        self.assertEqual((sec.engine, sec.hybrid, sec.graph), (False, True, True))


if __name__ == "__main__":
    unittest.main()
