"""Itens do cabeçalho/rodapé (Standings e Relative) e conversão dos dados novos (óleo, TC, ABS, BB, umidade, hora, grip)."""
import datetime as dt
import unittest

from kerbhud.core import baritems as BI
from kerbhud.core.caraids import (format_time_of_day, humidity_pct, iracing_aids, iracing_grip, lmu_aids, lmu_grip)
from kerbhud.core.model import CarAids, CarState, SessionState, Snapshot, WeatherState
from kerbhud.core.relative import get_relative_options
from kerbhud.core.sessioninfo import SessionBar
from kerbhud.core.standings import get_standings_options


def snap(**kw):
    me = CarState(idx=1, driver_name="Eu", position=2, laps_completed=7, best_lap=95.123, last_lap=96.5, is_player=True)
    leader = CarState(idx=2, driver_name="Líder", position=1, laps_completed=9)
    s = Snapshot(connected=True, cars=[me, leader], player_idx=1,
                 session=SessionState(active=True, track_name="Spa", laps_total=20, time_of_day_s=15 * 3600 + 5 * 60,
                                      grip="Moderada"),
                 weather=WeatherState(air_c=21.0, track_c=30.0, humidity_pct=48.0),
                 aids=CarAids(oil_c=101.0, tc=3.0, abs=2.0, bias_front_pct=54.25))
    s.profile.irating = 2345
    for k, v in kw.items():
        setattr(s, k, v)
    return s


class TestParse(unittest.TestCase):
    def test_list_keeps_order_drops_unknown_and_repeated(self):
        self.assertEqual(BI.parse_items(["oil", "lixo", "lap", "oil"], ()), ("oil", "lap"))
        self.assertEqual(BI.parse_items(None, ("sof",)), ("sof",))
        self.assertEqual(BI.parse_items([], ("sof",)), ())  # lista vazia = a pessoa tirou tudo

    def test_old_standings_dict_becomes_ordered_list(self):
        got = BI.parse_items({"time": False, "sof": True}, ("time", "incidents", "lap", "count"),
                             ("time", "incidents", "lap", "count", "sof", "air", "track"))
        self.assertEqual(got, ("incidents", "lap", "count", "sof"))

    def test_relative_footer_default_follows_old_options(self):
        self.assertEqual(get_relative_options({}).extra.footer_items, ("session", "time", "lap"))
        self.assertEqual(get_relative_options({"temps": "air", "show_race_time": False}).extra.footer_items,
                         ("session", "air", "lap"))
        self.assertFalse(get_relative_options({"show_race_time": False, "show_lap": False}).show_footer)
        o = get_relative_options({"footer_items": ["best", "lap"], "header_items": ["grip", "sof"]})
        self.assertEqual((o.extra.header_items, o.extra.footer_items), (("grip", "sof"), ("best", "lap")))

    def test_standings_footer_turns_on_with_items(self):
        self.assertFalse(get_standings_options({"show_profile": False}).show_footer)
        o = get_standings_options({"show_profile": False, "footer_items": ["local_time"]})
        self.assertTrue(o.show_footer)
        self.assertEqual(o.struct.footer_items, ("local_time",))


class TestValues(unittest.TestCase):
    def test_every_item_from_a_full_snapshot(self):
        bar = SessionBar(name="RACE", time_text="00:10:00", incidents_text="2/17", lap_text="8/20", sof_text="2.1k",
                         cars_count=24)
        now = lambda: dt.datetime(2026, 12, 13, 9, 7)  # noqa: E731
        got = {it.key: (it.label, it.value) for it in BI.bar_items(BI.ITEMS, snap(), bar, "c", now)}
        self.assertEqual(set(got), set(BI.ITEMS))
        self.assertEqual(got["oil"], ("Oil", "101°C"))
        self.assertEqual(got["tc"], ("TC", "3"))
        self.assertEqual(got["bias"], ("BB", "54.2%"))
        self.assertEqual(got["best"][1], "1:35.123")
        self.assertEqual(got["last"][1], "1:36.500")
        self.assertEqual(got["my_ir"][1], "2345")
        self.assertEqual(got["humidity"][1], "48%")
        self.assertEqual(got["local_time"][1], "09:07")
        self.assertEqual(got["track_time"][1], "15:05")
        self.assertEqual(got["leader_lap"][1], "10/20")
        self.assertEqual(got["circuit"], ("", "Spa"))
        self.assertEqual(got["grip"], ("Grip", "Moderada"))
        self.assertEqual(got["oil"], ("Oil", "101°C"))
        self.assertEqual(BI.item_value("oil", snap(), bar, "f").value, "214°F")

    def test_missing_data_hides_the_item(self):
        s = snap(aids=None, weather=None)
        s.session.grip = s.session.time_of_day_s = None
        s.profile.irating = None
        got = {it.key for it in BI.bar_items(BI.ITEMS, s, SessionBar())}
        for k in ("oil", "tc", "abs", "bias", "humidity", "air", "track", "track_time", "grip", "my_ir", "sof", "time"):
            self.assertNotIn(k, got, k)
        self.assertIn("local_time", got)  # a hora do PC existe sempre
        self.assertEqual(BI.bar_items(BI.ITEMS, None, SessionBar()), [])

    def test_special_kinds(self):
        self.assertEqual(BI.item_value("incidents", snap(), SessionBar(incidents_text="3")).kind, "x")
        self.assertEqual(BI.item_value("count", snap(), SessionBar(cars_count=5)).kind, "helmet")


class TestConversions(unittest.TestCase):
    def test_iracing(self):
        a = iracing_aids(98.4, 4.0, 2.0, 55.5)
        self.assertEqual((round(a.oil_c, 1), a.tc, a.abs, a.bias_front_pct), (98.4, 4.0, 2.0, 55.5))
        self.assertIsNone(iracing_aids(None, None, None, None))
        self.assertIsNone(iracing_aids(None, None, None, 5.0))  # balanço fora da faixa possível
        self.assertEqual(iracing_grip("moderate usage"), "Moderada")
        self.assertEqual(iracing_grip("something new"), "something new")  # texto novo do jogo aparece como veio
        self.assertIsNone(iracing_grip(""))
        self.assertEqual(humidity_pct(0.42), 42.0)

    def test_lmu(self):
        a = lmu_aids(102.0, 3, 9, 0, 0, 0.44)  # sem ABS no carro (máximo 0)
        self.assertEqual((a.tc, a.abs, round(a.bias_front_pct, 1)), (3.0, None, 56.0))
        self.assertIsNone(lmu_aids(None, 0, 0, 0, 0, None))
        self.assertEqual(lmu_grip(2), "2")
        self.assertIsNone(lmu_grip(None))

    def test_time_of_day(self):
        self.assertEqual(format_time_of_day(13 * 3600 + 59 * 60 + 59), "13:59")
        self.assertEqual(format_time_of_day(None), "")


if __name__ == "__main__":
    unittest.main()
