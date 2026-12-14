"""Clima e Vento: vento em relação ao carro, opções, tamanho do desenho e regra de garagem/replay."""
import math
import unittest

from kerbhud.core import windmon as W
from kerbhud.core.layout import NEW_HIDDEN, design_size, refit_size
from kerbhud.core.model import CarState, PlayerPose, SessionState, Snapshot, WeatherState


class TestWind(unittest.TestCase):
    def test_iracing_relative_angle(self):
        ms, rel, heading = W.iracing_wind(5.0, math.radians(90), math.radians(0))  # carro para o norte, vento do leste
        self.assertEqual((ms, round(rel), round(heading)), (5.0, 90, 0))
        self.assertEqual(W.wind_kind(rel), "da direita")
        _ms, rel, _h = W.iracing_wind(5.0, math.radians(180), math.radians(180))  # vento de frente
        self.assertEqual(W.wind_kind(rel), "de frente")
        self.assertEqual(W.iracing_wind(None, 1, 1), (None, None, None))
        self.assertEqual(W.iracing_wind(3.0, 1.0, None)[1:], (None, None))  # sem rumo: sem ângulo

    def test_lmu_relative_angle(self):
        pose = PlayerPose(forward=(0.0, 1.0), left=(-1.0, 0.0))
        _ms, rel = W.lmu_wind((0.0, -4.0), pose)  # ar indo para trás do carro = vento de frente
        self.assertEqual(round(rel), 0)
        _ms, rel = W.lmu_wind((0.0, 4.0), pose)  # ar indo para a frente = vento de trás
        self.assertEqual(W.wind_kind(rel), "de trás")
        _ms, rel = W.lmu_wind((1.0, 0.0), pose)  # ar indo para a direita = vem da esquerda
        self.assertEqual(W.wind_kind(rel), "da esquerda")
        self.assertEqual(W.lmu_wind((3.0, 4.0), None), (5.0, None))
        self.assertEqual(W.lmu_wind(None, pose), (None, None))

    def test_eight_directions_and_wet_text(self):
        self.assertEqual(W.wind_kind(40), "da frente à direita")
        self.assertEqual(W.wind_kind(200), "de trás")
        self.assertEqual(W.wind_kind(280), "da esquerda")
        self.assertEqual(W.wind_kind(330), "da frente à esquerda")
        self.assertEqual([W.wet_text(v) for v in (0, 10, 20, 50, 70, 100)],
                         ["Seca", "Quase seca", "Pouco molhada", "Molhada", "Muito molhada", "Encharcada"])
        self.assertEqual(W.temp_parts(18.54, "c"), ("18.5", "°C"))
        self.assertEqual(W.wind_parts(4.2, "kmh"), ("15", "km/h"))

    def test_units(self):
        self.assertEqual(W.format_wind(5.0, "kmh"), "18 km/h")
        self.assertEqual(W.format_wind(5.0, "ms"), "5.0 m/s")
        self.assertEqual(W.format_wind(5.0, "mph"), "11 mph")
        self.assertEqual(W.format_wind(None, "kmh"), "-")


class TestOptions(unittest.TestCase):
    def test_defaults_and_limits(self):
        o = W.get_wind_options({})
        self.assertEqual((o.design, o.compass, o.size_pct, o.bg_pct, o.data_pct), ("classic", "cardinal", 100, 82, 100))
        o = W.get_wind_options({"size_pct": 999, "bg_pct": -5, "data_pct": 0, "design": "x", "w_rain": False})
        self.assertEqual((o.size_pct, o.bg_pct, o.data_pct, o.design), (200, 0, 10, "classic"))
        self.assertNotIn("rain", o.items)

    def test_design_size_follows_items_and_design(self):
        full = W.windmon_design_size({})
        less = W.windmon_design_size({"w_air": False, "w_wet": False})
        self.assertEqual(full[1] - less[1], W.ROW_H + W.WET_H)
        bar = W.windmon_design_size({"design": "bar"})
        self.assertGreater(bar[0], bar[1])
        self.assertEqual(design_size("wind", {}), full)
        self.assertIn("wind", NEW_HIDDEN)

    def test_size_percent_resizes_the_window(self):
        w, h = W.windmon_design_size({})
        new = refit_size("wind", {}, {"size_pct": 150}, w, h)
        self.assertAlmostEqual(new[0], w * 1.5)
        new = refit_size("wind", {"size_pct": 150}, {"size_pct": 150, "design": "bar"}, w * 1.5, h * 1.5)
        bw, bh = W.windmon_design_size({"design": "bar"})
        self.assertAlmostEqual(new[1], bh * 1.5, places=3)  # trocou o visual: mesma escala


def snap(**kw):
    s = Snapshot(connected=True, cars=[CarState(idx=1, is_player=True)], player_idx=1, session=SessionState(active=True),
                 weather=WeatherState(air_c=20.0, track_c=28.0, rain_pct=0.0, wetness_pct=0.0, sky="clear"))
    for k, v in kw.items():
        setattr(s, k, v)
    return s


class TestVisibility(unittest.TestCase):
    def test_garage_and_replay(self):
        o = W.get_wind_options({"show_garage": False, "show_replay": False})
        self.assertTrue(W.hidden_now(snap(in_garage=True), o))
        self.assertTrue(W.hidden_now(snap(driving=False), o))
        self.assertFalse(W.hidden_now(snap(driving=True), o))
        self.assertFalse(W.hidden_now(snap(in_garage=True, is_demo=True), o))  # DEMO mostra tudo
        self.assertFalse(W.hidden_now(snap(in_garage=True), W.get_wind_options({})))

    def test_rows_only_with_data(self):
        rows = {r.key for r in W.item_rows(snap(), W.get_wind_options({"w_sky": True}))}
        self.assertEqual(rows, {"air", "track", "rain", "wet", "sky"})  # sem umidade e sem grip informados
        sec = W.sections(snap(), W.get_wind_options({}))
        self.assertEqual((sec.track, sec.rain, sec.rows, sec.wet, sec.wind), (True, True, ("air",), True, False))
        self.assertEqual(W.item_rows(snap(weather=None), W.get_wind_options({})), [])


if __name__ == "__main__":
    unittest.main()
