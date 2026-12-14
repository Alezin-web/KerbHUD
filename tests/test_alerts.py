"""Aviso na borda do Relative (core/alerts.py): classe mais rápida e bandeira, em lados opostos."""
import unittest

from kerbhud.core.alerts import (DIST_GREEN, DIST_RED, DIST_YELLOW, AlertOpts, class_banner, distance_color,
                                 flag_banner, get_alert_options, sample_banners)
from kerbhud.core.model import CarState, Sim
from kerbhud.core.relative import RelativeEntry, get_rel_extra


def entry(cls, gap, trend="closing", faster=True, present=True, in_pit=False):
    car = CarState(idx=hash((cls, gap)) % 1000, class_name=cls)
    return RelativeEntry(car, "behind", -0.01, 50.0, gap, 0, trend, "alert", False, False, faster, in_pit, present=present)


class AlertOptionTests(unittest.TestCase):
    def test_entry_ease_overshoots_then_settles(self):
        from kerbhud.core.alerts import ease_out_back
        self.assertAlmostEqual(ease_out_back(0.0), 0.0)
        self.assertAlmostEqual(ease_out_back(1.0), 1.0)
        self.assertGreater(max(ease_out_back(i / 20) for i in range(21)), 1.03)

    def test_defaults_and_sanitising(self):
        self.assertEqual(get_alert_options({}), AlertOpts())
        o = get_alert_options({"alert_show": True, "alert_s": 5, "alert_side": "left", "alert_style": "blink",
                               "alert_size": "large", "alert_flags": False})
        self.assertEqual((o.show, o.start_s, o.side, o.style, o.size, o.flags), (True, 5.0, "left", "blink", "large", False))
        bad = get_alert_options({"alert_s": 9, "alert_side": "x", "alert_style": "y", "alert_size": "z"})
        self.assertEqual((bad.start_s, bad.side, bad.style, bad.size), (3.0, "top", "distance", "normal"))

    def test_lives_inside_the_relative_extra_options(self):
        self.assertTrue(get_rel_extra({"alert_show": True}).alert.show)
        self.assertFalse(get_rel_extra({}).alert.show)


class ClassBannerTests(unittest.TestCase):
    O = AlertOpts(show=True, start_s=3.0)

    def test_text_names_the_nearest_class_and_counts_the_rest(self):
        b = class_banner([entry("Hypercar", 2.0), entry("LMP2", 2.5), entry("LMP2", 2.9)], self.O)
        self.assertEqual(b.text, "HYPER 2.0s · +2 LMP2")
        self.assertEqual(b.side, "top")

    def test_only_inside_the_start_distance_and_only_faster_approaching(self):
        self.assertIsNone(class_banner([entry("Hypercar", 3.5)], self.O))
        self.assertIsNotNone(class_banner([entry("Hypercar", 3.5)], AlertOpts(show=True, start_s=4.0)))
        self.assertIsNone(class_banner([entry("Hypercar", 1.0, trend="receding")], self.O))
        self.assertIsNone(class_banner([entry("Hypercar", 1.0, faster=False)], self.O))
        self.assertIsNone(class_banner([entry("Hypercar", 1.0, present=False)], self.O))
        self.assertIsNone(class_banner([entry("Hypercar", 1.0, in_pit=True)], self.O))
        self.assertIsNone(class_banner([entry("Hypercar", 1.0)], AlertOpts(show=False)))

    def test_distance_colors_and_blink_style(self):
        self.assertEqual(distance_color(3.5), DIST_GREEN)
        self.assertEqual(distance_color(2.0), DIST_YELLOW)
        self.assertEqual(distance_color(0.4), DIST_RED)
        d = class_banner([entry("Hypercar", 0.5)], self.O)
        self.assertEqual((d.color, d.blink), (DIST_RED, False))
        b = class_banner([entry("Hypercar", 0.5)], AlertOpts(show=True, style="blink"))
        self.assertTrue(b.blink)
        self.assertNotEqual(b.color, DIST_RED)  # cor da classe (Hypercar), não a da distância


class FlagBannerTests(unittest.TestCase):
    def test_flag_uses_the_chosen_side_and_top_for_center(self):
        from kerbhud.core.alerts import flag_side
        for side in ("top", "bottom", "left", "right"):
            self.assertEqual(flag_banner(["yellow"], AlertOpts(show=True, side=side)).side, side)
            self.assertEqual(flag_side(AlertOpts(side=side)), side)
        self.assertEqual(flag_banner(["yellow"], AlertOpts(show=True, side="center")).side, "top")

    def test_most_important_flag_wins_and_off_switches(self):
        o = AlertOpts(show=True)
        self.assertEqual(flag_banner(["green", "yellow", "blue"], o).flag_key, "blue")
        self.assertTrue(flag_banner(["checkered"], o).checker)
        self.assertTrue(flag_banner(["caution"], o).stripes)
        self.assertEqual(flag_banner(["caution"], o, Sim.IRACING).text, "PRECAUÇÃO")
        self.assertEqual(flag_banner(["caution"], o, Sim.LMU).text, "FULL COURSE YELLOW / SAFETY CAR")
        self.assertIsNone(flag_banner([], o))
        self.assertIsNone(flag_banner(["yellow"], AlertOpts(show=True, flags=False)))
        self.assertIsNone(flag_banner(["yellow"], AlertOpts(show=False)))


class ReserveTests(unittest.TestCase):
    def test_reserve_is_only_the_chosen_side(self):
        from kerbhud.core.alerts import STRIP_T, alert_reserve
        t = STRIP_T["normal"]
        self.assertEqual(alert_reserve(AlertOpts(show=False)), (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="top")), (0.0, t, 0.0, 0.0))
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="bottom")), (0.0, 0.0, 0.0, t))
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="left")), (t, 0.0, 0.0, 0.0))
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="right")), (0.0, 0.0, t, 0.0))
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="center")), (0.0, t, 0.0, 0.0))  # bandeira em cima
        self.assertEqual(alert_reserve(AlertOpts(show=True, side="center", flags=False)), (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(alert_reserve(AlertOpts(show=True, size="large"))[1], STRIP_T["large"])

    def test_design_size_grows_by_the_reserve_only_when_on(self):
        from kerbhud.core.alerts import STRIP_T
        from kerbhud.core.relative import relative_design_size
        w0, h0 = relative_design_size({})
        w1, h1 = relative_design_size({"alert_show": True})
        self.assertEqual((w1, h1), (w0, h0 + STRIP_T["normal"]))
        w2, h2 = relative_design_size({"alert_show": True, "alert_side": "left"})
        self.assertEqual((w2, h2), (w0 + STRIP_T["normal"], h0))


class RefitOffsetTests(unittest.TestCase):
    def test_window_moves_so_the_panel_stays_in_place(self):
        from kerbhud.core.alerts import STRIP_T
        from kerbhud.core.layout import design_size, refit_offset
        dw, dh = design_size("relative", {})
        dx, dy = refit_offset("relative", {}, {"alert_show": True}, dw, dh)  # escala 1
        self.assertEqual((dx, dy), (0.0, -STRIP_T["normal"]))  # a margem de cima desloca a janela para cima
        dx, dy = refit_offset("relative", {}, {"alert_show": True, "alert_side": "left"}, dw, dh)
        self.assertEqual((dx, dy), (-STRIP_T["normal"], 0.0))
        self.assertEqual(refit_offset("relative", {"alert_show": True}, {"alert_show": True, "alert_s": 5}, dw, dh), (0.0, 0.0))
        self.assertEqual(refit_offset("standings", {}, {"alert_show": True}, dw, dh), (0.0, 0.0))


class SampleTests(unittest.TestCase):
    def test_sample_has_both_banners_on_opposite_sides(self):
        s = sample_banners(AlertOpts(show=True, side="left"))
        self.assertEqual([(b.kind, b.side) for b in s], [("class", "left"), ("flag", "left")])
        self.assertEqual(len(sample_banners(AlertOpts(show=True, flags=False))), 1)


if __name__ == "__main__":
    unittest.main()
