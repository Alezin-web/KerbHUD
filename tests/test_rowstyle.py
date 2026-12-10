import unittest
from types import SimpleNamespace

from kerbhud.core import rowstyle as RS
from kerbhud.core.module_options import specs_for


class RowStyleTest(unittest.TestCase):
    def test_defaults_match_the_old_look(self):
        rs = RS.get_row_style({})
        self.assertTrue(rs.is_default)
        self.assertEqual((rs.me_hex(), rs.me_alpha()), ("#f2b01e", 0.62))
        self.assertEqual((rs.row_alpha(0), rs.row_alpha(1)), (0.78, 0.5))

    def test_invalid_values_fall_back(self):
        rs = RS.get_row_style({"row_theme": "x", "me_color": "nope", "me_strength": "abc", "bg_alpha": 500,
                               "class_color_1": "zzz", "col_color_name": 5})
        self.assertEqual((rs.theme, rs.me_color, rs.me_strength, rs.bg_alpha), ("dark", "gold", 62, 100))
        self.assertEqual(rs.class_colors[0], RS.AUTO)
        self.assertIsNone(rs.text_color("name"))

    def test_zebra_and_background_opacity(self):
        rs = RS.get_row_style({"zebra": False, "bg_alpha": 50})
        self.assertEqual((rs.row_alpha(0), rs.row_alpha(1)), (0.39, 0.39))
        self.assertEqual(RS.get_row_style({"bg_alpha": 0}).row_alpha(0), 0.0)

    def test_column_colors_per_module(self):
        o = {"col_color_best": "purple", "col_bg_gap": "blue", "col_color_name": "cyan"}
        st = RS.get_row_style(o, "standings")
        self.assertEqual((st.text_color("best"), st.bg_color("gap"), st.text_color("name")),
                         (RS.PALETTE["purple"][1], RS.PALETTE["blue"][1], RS.PALETTE["cyan"][1]))
        rel = RS.get_row_style(o, "relative")  # o Relative só tem nome e diferença
        self.assertIsNone(rel.text_color("best"))
        self.assertEqual(rel.bg_color("gap"), RS.PALETTE["blue"][1])

    def test_theme_swaps_and_restore(self):
        mod = SimpleNamespace(WHITE="#f4f4f5", GRAY="#8b8b95", PANEL_ALT="#1a1a20", GREEN="#14c05a", RED="#e10600")
        rs = RS.get_row_style({"row_theme": "light", "colorblind": True})
        with RS.themed(rs, mod):
            self.assertEqual(mod.WHITE, "#16161a")
            self.assertEqual(mod.GREEN, "#2aa0ff")
            self.assertEqual(mod.RED, "#ff8a00")
        self.assertEqual((mod.WHITE, mod.GREEN, mod.PANEL_ALT), ("#f4f4f5", "#14c05a", "#1a1a20"))
        try:  # restaura mesmo com erro no desenho
            with RS.themed(rs, mod):
                raise RuntimeError
        except RuntimeError:
            pass
        self.assertEqual(mod.WHITE, "#f4f4f5")
        with RS.themed(RS.RowStyle(), mod):  # padrão: não mexe em nada
            self.assertEqual(mod.WHITE, "#f4f4f5")

    def test_class_color_map_numbers_classes_by_best_position(self):
        rs = RS.get_row_style({"class_color_1": "red", "class_color_3": "green"})
        pairs = [("#aaa", 3), ("#bbb", 1), ("#ccc", 7), ("#aaa", 9)]
        m = RS.class_color_map(pairs, rs)
        self.assertEqual(m["#bbb"], RS.PALETTE["red"][1])  # a classe do líder é a 1
        self.assertEqual(m["#ccc"], RS.PALETTE["green"][1])  # terceira
        self.assertNotIn("#aaa", m)  # segunda: automática
        self.assertEqual(RS.class_color_map(pairs, RS.RowStyle()), {})

    def test_neighbours(self):
        self.assertEqual(RS.neighbours(2, 4), {1, 3})
        self.assertEqual(RS.neighbours(0, 1), set())
        self.assertEqual(RS.neighbours(None, 5), set())

    def test_options_exist_for_both_modules_and_read_back(self):
        for mod in ("standings", "relative"):
            opts = {o.key: o for o in specs_for(mod)}
            for key in ("row_theme", "colorblind", "me_color", "me_strength", "rivals", "rival_color", "zebra",
                        "bg_alpha", "class_color_1", "class_color_4", "col_color_name", "col_bg_gap"):
                self.assertIn(key, opts, f"{mod}:{key}")
                self.assertEqual(opts[key].group, "cores")
        o = {o.key: o for o in specs_for("standings")}
        self.assertEqual(o["me_color"].get({"me_color": "blue"}), "blue")
        self.assertEqual(o["zebra"].get({"zebra": False}), False)
        self.assertEqual(o["col_color_best"].get({"col_color_best": "red"}), "red")
        self.assertIn("col_color_best", o)
        self.assertNotIn("col_color_best", {x.key for x in specs_for("relative")})


if __name__ == "__main__":
    unittest.main()
