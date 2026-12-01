import unittest
from kerbhud.core.damage import damage_view, get_damage_view_mode
from kerbhud.core.layout import MODULES, design_size
from kerbhud.core.model import CarDamage, Sim, TireSet, TireWheel
from kerbhud.core.tireview import get_tire_view_mode, tire_view, tires_design_size
from test_demo_coverage import at


class CompactTires(unittest.TestCase):
    def test_modes_and_size(self):
        self.assertEqual(get_tire_view_mode({}), "full")
        self.assertEqual(get_tire_view_mode({"view": "x"}), "full")
        self.assertEqual(design_size("tires", {"view": "compact"}), tires_design_size({"view": "compact"}))
        self.assertLess(design_size("tires", {"view": "compact"})[0], design_size("tires", {})[0])
        self.assertLessEqual(MODULES["tires"].min_w, tires_design_size({"view": "compact"})[0])

    def test_inner_layer_used_and_fallback(self):
        snap = at("lmu", 10)
        c = tire_view(snap).cells["fl"]
        self.assertTrue(c.has_inner)
        self.assertAlmostEqual(c.inner_c, sum(c.inner) / 3)
        w = snap.tires.wheels["fl"]
        w.inner_c = None  # iRacing: sem camada interna, usa a temperatura informada
        c2 = tire_view(snap).cells["fl"]
        self.assertFalse(c2.has_inner)
        self.assertEqual(c2.inner, c2.temps)


class DamageGroups(unittest.TestCase):
    def test_lmu_groups(self):
        v = damage_view(at("lmu", 22))
        self.assertEqual(v.susp, "danger")
        self.assertEqual(v.susp_corners["fl"], "danger")
        self.assertIn(v.body, ("ok", "warn", "danger"))

    def test_iracing_unknowns_are_none(self):
        snap = at("corrida", 20)
        snap.sim = Sim.IRACING
        snap.damage = CarDamage(repair_required_s=10.0)
        snap.tires = None
        v = damage_view(snap)
        self.assertIsNone(v.aero); self.assertIsNone(v.body); self.assertIsNone(v.susp); self.assertIsNone(v.tyre)

    def test_text_view_has_own_wider_size(self):
        from kerbhud.core.damage import damage_design_size
        self.assertEqual(design_size("damage", {}), (220.0, 290.0))
        tw, th = design_size("damage", {"view": "text"})
        self.assertGreater(tw, th * 1.0)
        self.assertEqual((tw, th), damage_design_size({"view": "text"}))

    def test_mode(self):
        self.assertEqual(get_damage_view_mode({"view": "text"}), "text")
        self.assertEqual(get_damage_view_mode({"view": "?"}), "figure")


if __name__ == "__main__":
    unittest.main()


class RefitWindow(unittest.TestCase):
    def test_standings_expands_by_the_new_columns_at_same_text_scale(self):
        from kerbhud.core.layout import refit_size
        old, new = {"show_ir_delta": False}, {"show_ir_delta": True}
        w, h = refit_size("standings", old, new, 1000.0, 600.0, fixed_scale_px=1.5)
        self.assertGreater(w, 1000.0)
        self.assertAlmostEqual(w - 1000.0, 36.0 * 1.5)
        self.assertEqual(h, 600.0)
        self.assertIsNone(refit_size("standings", old, old, 1000.0, 600.0, 1.0))
        # desligar encolhe de volta
        self.assertAlmostEqual(refit_size("standings", new, old, w, h, 1.5)[0], 1000.0)

    def test_last_gain_column_also_expands(self):
        from kerbhud.core.layout import refit_size
        w, _h = refit_size("standings", {}, {"columns": {"lastdiff": True}}, 1000.0, 600.0, 1.0)
        self.assertGreater(w, 1000.0)

    def test_damage_text_has_minimum_scale(self):
        from kerbhud.core.layout import refit_size
        w, h = refit_size("damage", {}, {"view": "text"}, 130.0, 170.0)  # janela pequena da figura
        tw, th = design_size("damage", {"view": "text"})
        self.assertGreaterEqual(w, tw * 0.8 - 0.01)
        self.assertGreaterEqual(h, th * 0.8 - 0.01)

    def test_other_modules_untouched(self):
        from kerbhud.core.layout import refit_size
        self.assertIsNone(refit_size("fuel", {}, {"row_max": False}, 500.0, 300.0))


class IRatingMigration(unittest.TestCase):
    def _lay(self, version, opts=None):
        from kerbhud.core.layout import preset_corrida
        lay = preset_corrida()
        lay.version = version
        lay.modules["standings"].options = dict(opts or {"scale": 0.0006})
        x, y, _w, h = lay.modules["standings"].rect
        lay.modules["standings"].rect = (x, y, 0.60, h)
        return lay

    def test_saved_layouts_get_the_option_on_and_a_wider_window(self):
        from kerbhud.core.layout import migrate_layout
        for ver, opts in ((4, {"scale": 0.0006}), (5, {"scale": 0.0006, "show_ir_delta": False})):
            lay = self._lay(ver, opts)
            w0 = lay.modules["standings"].rect[2]
            self.assertTrue(migrate_layout(lay))
            st = lay.modules["standings"]
            self.assertNotIn("show_ir_delta", st.options)  # padrão = ligado
            self.assertAlmostEqual(st.rect[2] - w0, 36.0 * 0.0006, places=5)

    def test_already_widened_v5_is_not_widened_twice(self):
        from kerbhud.core.layout import migrate_layout
        lay = self._lay(5, {"scale": 0.0006, "show_ir_delta": True})
        w0 = lay.modules["standings"].rect[2]
        migrate_layout(lay)
        self.assertEqual(lay.modules["standings"].rect[2], w0)
