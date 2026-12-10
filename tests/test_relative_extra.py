import unittest

from kerbhud.core.model import CarStatus
from kerbhud.core.relative import (BLOCKS, RelativeOptions, RelativeTracker, get_rel_extra, get_relative_options,
                                   relative_design_size, sanitize_blocks, ROW_H, HEADER_H, FOOTER_H, DESIGN_W)
from kerbhud.core.module_options import specs_for
from test_standings_relative import rel_snap


class RelExtraTest(unittest.TestCase):
    def test_defaults_and_fallbacks(self):
        ex = get_rel_extra({})
        self.assertEqual((ex.prox_ahead_s, ex.prox_behind_s, ex.approach, ex.class_warning, ex.show_absent, ex.row_extra),
                         (0.0, 0.0, False, False, True, 0))
        self.assertEqual(ex.block_order, BLOCKS)
        bad = get_rel_extra({"prox_ahead_s": 7, "prox_color": "x", "row_extra": 999, "class_warn_s": "z",
                             "lapdiff_plus_color": "nope", "block_order": ["irating", "x", "irating"]})
        self.assertEqual((bad.prox_ahead_s, bad.prox_color, bad.row_extra, bad.class_warn_s, bad.lapdiff_plus_color),
                         (0.0, "orange", 24, 6.0, "auto"))
        self.assertEqual(bad.block_order, ("irating", "num", "name", "license"))
        ok = get_rel_extra({"prox_ahead_s": "1.5", "prox_behind_s": 3, "lapdiff_minus_color": "red", "row_extra": -4})
        self.assertEqual((ok.prox_ahead_s, ok.prox_behind_s, ok.lapdiff_minus_color, ok.row_extra), (1.5, 3.0, "red", -4))
        self.assertEqual(sanitize_blocks(None), BLOCKS)

    def test_more_cars_per_side(self):
        o = get_relative_options({"ahead": 9, "behind": 99})
        self.assertEqual((o.ahead, o.behind), (9, 10))

    def test_row_extra_changes_design_height(self):
        base = relative_design_size({})
        self.assertEqual(base[1], HEADER_H + 7 * ROW_H + FOOTER_H)
        self.assertEqual(relative_design_size({"row_extra": 10})[1], base[1] + 7 * 10)
        self.assertEqual(relative_design_size({"row_extra": 10})[0], DESIGN_W)

    def test_garage_cars_fill_only_when_allowed(self):
        s = rel_snap(others=[{"idx": 1, "pct": 0.52}, {"idx": 2, "pct": 0.53, "status": CarStatus.GARAGE}])
        shown = lambda opts: [e.car.idx for e in RelativeTracker().update(s, opts, now=0.0).ahead]
        self.assertIn(2, shown(RelativeOptions(ahead=3, behind=1)))  # padrão: aparece apagado quando sobra espaço
        off = get_relative_options({"ahead": 3, "behind": 1, "show_absent": False})
        self.assertNotIn(2, shown(off))
        self.assertIn(1, shown(off))

    def test_closing_rate_follows_trend(self):
        tr = RelativeTracker()
        opts = RelativeOptions()
        for t, pct in ((0.0, 0.54), (1.0, 0.53), (2.0, 0.52)):  # o carro da frente se aproxima
            v = tr.update(rel_snap(others=[{"idx": 1, "pct": pct}]), opts, now=t)
        e = v.ahead[0]
        self.assertEqual(e.trend, "closing")
        self.assertGreater(e.closing_rate, 0.0)
        tr2 = RelativeTracker()
        v = tr2.update(rel_snap(others=[{"idx": 1, "pct": 0.52}]), opts, now=0.0)
        self.assertIsNone(v.ahead[0].closing_rate)  # sem histórico: nada inventado

    def test_options_listed(self):
        keys = {o.key: o for o in specs_for("relative")}
        for k in ("prox_ahead_s", "prox_behind_s", "prox_color", "approach", "closing_color", "receding_color",
                  "class_warning", "class_warn_s", "lapdiff_plus_color", "lapdiff_minus_color", "show_absent",
                  "row_extra", "block_order"):
            self.assertIn(k, keys)
        self.assertEqual(keys["block_order"].kind, "order")
        self.assertEqual(keys["block_order"].get({"block_order": ["name", "num"]})[:2], ["name", "num"])
        self.assertNotIn("prox_ahead_s", {o.key for o in specs_for("standings")})


if __name__ == "__main__":
    unittest.main()
