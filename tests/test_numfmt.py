import unittest

from kerbhud.core import numfmt as NF
from kerbhud.core.model import CarState, SessionState, Snapshot
from kerbhud.core.module_options import specs_for
from kerbhud.core.relative import RelativeEntry, get_relative_options, relative_design_size, DESIGN_W
from kerbhud.core.standings import build_standings, column_layout, get_standings_options, standings_design_size


class NumFmtTest(unittest.TestCase):
    def test_defaults_are_the_old_texts(self):
        tf = NF.TextFormat()
        self.assertTrue(tf.is_default)
        self.assertEqual([NF.gap(x, 0, tf) for x in (0.1234, 12.34, 125.3)], ["+0.123", "+12.3", "+2:05.3"])
        self.assertEqual(NF.gap(None, 2, tf), "+2L")
        self.assertEqual(NF.laptime(83.456), "1:23.456")
        self.assertEqual(NF.leader(tf), "—")

    def test_decimals_and_sign(self):
        tf = NF.get_text_format({"gap_decimals": "2", "gap_sign": "none"})
        self.assertEqual(NF.gap(1.2345, 0, tf), "1.23")
        self.assertEqual(NF.gap(12.345, 0, tf), "12.35")
        self.assertEqual(NF.gap(None, 3, tf), "3L")
        self.assertEqual(NF.gap(125.34, 0, tf), "2:05.34")
        self.assertEqual(NF.laptime(83.456, 1), "1:23.5")
        self.assertEqual(NF.laptime(83.456, 2), "1:23.46")
        self.assertEqual(NF.laptime(None), "—")

    def test_relative_gap(self):
        auto = NF.TextFormat()
        self.assertEqual((NF.relative_gap(1.234, "ahead", auto), NF.relative_gap(12.34, "behind", auto)), ("-1.23", "+12.3"))
        tf = NF.get_text_format({"gap_decimals": "3", "gap_sign": "none"})
        self.assertEqual(NF.relative_gap(1.2345, "ahead", tf), "1.234")

    def test_leader_texts(self):
        self.assertEqual(NF.leader(NF.get_text_format({"leader_text": "lead"})), "LEAD")
        self.assertEqual(NF.leader(NF.get_text_format({"leader_text": "blank"})), "")
        self.assertEqual(NF.leader(NF.get_text_format({"leader_text": "zero"})), "+0.000")
        self.assertEqual(NF.leader(NF.get_text_format({"leader_text": "zero", "gap_sign": "none", "gap_decimals": "1"})), "0.0")

    def test_invalid_values_fall_back(self):
        tf = NF.get_text_format({"gap_decimals": "9", "lap_decimals": "x", "leader_text": 5, "name_case": "x",
                                 "name_align": None, "name_extra": 9999})
        self.assertEqual((tf.gap_decimals, tf.lap_decimals, tf.leader_text, tf.name_case, tf.name_align, tf.name_extra),
                         ("auto", 3, "dash", "normal", "left", 150))
        self.assertEqual(NF.get_text_format({"name_extra": -5}).name_extra, 0)
        self.assertEqual(NF.name_case("Ana Silva", "upper"), "ANA SILVA")
        self.assertEqual(NF.name_case("Ana Silva", "lower"), "ana silva")

    def _snap(self):
        cars = [CarState(idx=i, driver_name=n, position=i, class_name="GT3", best_lap=b, last_lap=b + 0.5,
                         gap_leader=g, car_number=str(i))
                for i, (n, b, g) in enumerate((("Ana Silva", 80.123, 0.0), ("Beto Souza", 80.5, 1.2345),
                                                ("Caio Lima", 81.0, 14.5)), start=1)]
        cars[0].is_player = True
        return Snapshot(connected=True, session=SessionState(session_type="Race"), cars=cars, player_idx=1)

    def test_standings_uses_the_format(self):
        snap = self._snap()
        base = build_standings(snap, get_standings_options({}))
        rows = {r.name: r for r in base.rows}
        self.assertEqual((rows["Ana Silva"].gap_text, rows["Beto Souza"].gap_text, rows["Caio Lima"].gap_text),
                         ("—", "+1.234", "+14.5"))
        self.assertEqual(rows["Ana Silva"].best_text, "1:20.123")
        o = get_standings_options({"gap_decimals": "2", "gap_sign": "none", "lap_decimals": 1, "leader_text": "lead",
                                   "name_case": "upper"})
        rows = {r.name: r for r in build_standings(snap, o).rows}
        self.assertEqual(rows["ANA SILVA"].gap_text, "LEAD")
        self.assertEqual(rows["ANA SILVA"].int_text, "LEAD")
        self.assertEqual(rows["BETO SOUZA"].gap_text, "1.23")
        self.assertEqual(rows["ANA SILVA"].best_text, "1:20.1")

    def test_name_column_extra_width(self):
        base = column_layout(get_standings_options({}))
        wide = column_layout(get_standings_options({"name_extra": 60}))
        name = lambda cols: next(c for c in cols if c.key == "name")
        self.assertEqual(name(wide).w - name(base).w, 60)
        self.assertEqual(standings_design_size({"name_extra": 60})[0] - standings_design_size({})[0], 60)
        self.assertEqual(relative_design_size({"name_extra": 40})[0], DESIGN_W + 40)

    @staticmethod
    def _entry(side, gap, dist):
        return RelativeEntry(car=CarState(idx=2), side=side, delta_pct=0.01, distance_m=dist, gap_s=gap, lap_diff=0,
                             trend=None, state="neutral", fight=False, same_class=True, faster_class=False, in_pit=False)

    def test_relative_entry_gap_text(self):
        e = self._entry("ahead", 2.345, None)
        self.assertEqual(e.gap_text, "-2.35")
        self.assertEqual(e.gap_text_fmt(get_relative_options({"gap_sign": "none", "gap_decimals": "1"}).text), "2.3")
        far = self._entry("behind", None, 120.0)
        self.assertEqual(far.gap_text_fmt(NF.TextFormat()), "+120 m")

    def test_options_in_text_tab(self):
        for mod in ("standings", "relative"):
            keys = {o.key: o for o in specs_for(mod) if o.group == "textos"}
            for k in ("gap_decimals", "gap_sign", "name_case", "name_align", "name_extra"):
                self.assertIn(k, keys, f"{mod}:{k}")
        self.assertIn("leader_text", {o.key for o in specs_for("standings")})
        self.assertNotIn("leader_text", {o.key for o in specs_for("relative")})
        o = {x.key: x for x in specs_for("standings")}
        self.assertEqual(o["lap_decimals"].get({"lap_decimals": 2}), 2)
        self.assertEqual(o["name_align"].get({"name_align": "center"}), "center")


if __name__ == "__main__":
    unittest.main()
