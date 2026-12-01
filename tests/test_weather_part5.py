import unittest
from kerbhud.core.layout import MODULES, Layout, NEW_HIDDEN, design_size, preset_corrida
from kerbhud.core.model import Snapshot, WeatherSlot, WeatherState
from kerbhud.core.weather import (FORECAST_DESIGN, WEATHER_DESIGN, format_pct, format_temp, get_temp_unit, iracing_weather,
                                  lmu_weather, weather_view)


class Convert(unittest.TestCase):
    def test_iracing(self):
        w = iracing_weather(22.0, 31.0, 0.4, 5, 2)
        self.assertEqual((w.air_c, w.track_c), (22.0, 31.0))
        self.assertAlmostEqual(w.rain_pct, 40.0)
        self.assertAlmostEqual(w.wetness_pct, 4 / 6 * 100)
        self.assertEqual(w.sky, "rain")
        self.assertEqual(iracing_weather(22.0, 31.0, 0.0, 1, 0).sky, "clear")
        self.assertEqual(iracing_weather(22.0, 31.0, 0.0, 1, 3).sky, "overcast")
        self.assertIsNone(iracing_weather(22.0, 31.0, 0.0, 0, 1).wetness_pct)  # 0 = desconhecido
        self.assertIsNone(iracing_weather(None, None, None, None, None))  # nada informado
        self.assertIsNone(iracing_weather(999.0, None, None, None, None))  # leitura inválida

    def test_lmu(self):
        w = lmu_weather(25.0, 40.0, 0.0, 0.1, 0.2)
        self.assertEqual((w.air_c, w.track_c, w.rain_pct), (25.0, 40.0, 0.0))
        self.assertAlmostEqual(w.wetness_pct, 10.0)
        self.assertEqual(w.sky, "partly")
        self.assertEqual(lmu_weather(25.0, 40.0, 0.5, 0.6, 0.9).sky, "rain")

    def test_format_and_units(self):
        self.assertEqual(format_temp(25.0, "c"), "25°C")
        self.assertEqual(format_temp(25.0, "f"), "77°F")
        self.assertEqual(format_temp(None, "c"), "-")
        self.assertEqual(format_pct(None), "-")
        self.assertEqual(get_temp_unit({"temp_unit": "x"}), "c")


class View(unittest.TestCase):
    def test_no_data_and_no_forecast(self):
        self.assertFalse(weather_view(None).has_data)
        self.assertFalse(weather_view(Snapshot(connected=True)).has_data)
        v = weather_view(Snapshot(connected=True, weather=WeatherState(air_c=20.0, wetness_pct=30.0)))
        self.assertTrue(v.has_data)
        self.assertIsNone(v.forecast)  # nunca inventada
        self.assertAlmostEqual(v.dry_pct, 70.0)

    def test_forecast_sorted_and_limited(self):
        slots = [WeatherSlot(m) for m in (60, 15, 45, 30, 90)]
        v = weather_view(Snapshot(connected=True, weather=WeatherState(air_c=20.0, forecast=slots)))
        self.assertEqual([s.minutes for s in v.forecast], [15, 30, 45, 60])


class Layouts(unittest.TestCase):
    def test_module_and_size(self):
        self.assertIn("weather", MODULES)
        self.assertIn("forecast", MODULES)  # a previsão é um módulo separado do clima
        self.assertEqual(design_size("weather", {}), WEATHER_DESIGN)
        self.assertEqual(design_size("forecast", {}), FORECAST_DESIGN)

    def test_old_saved_layout_starts_hidden(self):
        d = preset_corrida().to_dict()
        d["modules"].pop("weather")
        lay = Layout.from_dict(d)
        self.assertFalse(lay.modules["weather"].visible)
        self.assertTrue(preset_corrida().modules["weather"].visible)
        self.assertIn("weather", NEW_HIDDEN)
        self.assertIn("forecast", NEW_HIDDEN)


if __name__ == "__main__":
    unittest.main()


class Sof(unittest.TestCase):
    def test_sof_of_my_class(self):
        from kerbhud.core.irating import sof
        from kerbhud.core.model import CarState
        from kerbhud.core.standings import field_sof
        mk = lambda i, ir, cls: CarState(idx=i, irating=ir, class_name=cls)  # noqa: E731
        snap = Snapshot(connected=True, player_idx=0, cars=[mk(0, 2000, "GT3"), mk(1, 3000, "GT3"), mk(2, 5000, "LMP2")])
        self.assertEqual(field_sof(snap), round(sof([2000.0, 3000.0])))
        self.assertIsNone(field_sof(Snapshot(connected=True, cars=[CarState(idx=0)])))  # sem iRating (LMU): sem SOF
