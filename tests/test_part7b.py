import math
import unittest
from dataclasses import replace

from kerbhud.core.corners import detect_corners
from kerbhud.core.layout import refit_size
from kerbhud.core.relative import get_rel_extra, get_relative_options
from kerbhud.core.standings import column_layout, columns_width, get_standings_options, standings_design_size


def rounded_rect(n=400, a=300.0, b=120.0, r=40.0):
    """Superelipse (retângulo de cantos arredondados) percorrida uma vez."""
    pts = []
    # forma por superelipse (cantos arredondados, 4 curvas)
    e = 4.0
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        pts.append((a * math.copysign(abs(c) ** (2 / e), c), b * math.copysign(abs(s) ** (2 / e), s)))
    return pts


class TestCorners(unittest.TestCase):
    def test_four_corners_on_rounded_rectangle(self):
        cs = detect_corners(rounded_rect())
        self.assertEqual(len(cs), 4)
        self.assertEqual([c.number for c in cs], [1, 2, 3, 4])
        self.assertEqual(len({c.sign for c in cs}), 1)

    def test_numbered_in_lap_order(self):
        cs = detect_corners(rounded_rect())
        self.assertEqual([c.idx for c in cs], sorted(c.idx for c in cs))

    def test_straight_line_loop_and_tiny_input_have_none(self):
        self.assertEqual(detect_corners([(i, 0) for i in range(10)]), [])
        circle = [(100 * math.cos(2 * math.pi * i / 400), 100 * math.sin(2 * math.pi * i / 400)) for i in range(400)]
        self.assertLessEqual(len(detect_corners(circle)), 1)


class TestCompactAndRefit(unittest.TestCase):
    def test_compact_is_narrower(self):
        full = get_standings_options({"columns": {"model": True, "stops": True, "stint": True}})
        comp = get_standings_options({"columns": {"model": True, "stops": True, "stint": True}, "compact": True})
        self.assertTrue(comp.compact)
        self.assertLess(columns_width(column_layout(comp)), columns_width(column_layout(full)))
        self.assertLess(standings_design_size({"compact": True})[0], standings_design_size({})[0])

    def test_turning_on_a_column_widens_the_window(self):
        old = {}
        new = {"columns": {"model": True}}
        w = 1000.0
        got = refit_size("standings", old, new, w, 600.0, 1.0)
        self.assertIsNotNone(got)
        self.assertGreater(got[0], w)
        back = refit_size("standings", new, old, got[0], 600.0, 1.0)
        self.assertAlmostEqual(back[0], w, delta=0.5)


class TestRelativeTemps(unittest.TestCase):
    def test_default_off_and_footer_follows_option(self):
        self.assertEqual(get_rel_extra({}).temps, "off")
        self.assertEqual(get_rel_extra({"temps": "both"}).temps, "both")
        self.assertEqual(get_rel_extra({"temps": "lixo"}).temps, "off")
        o = get_relative_options({"show_race_time": False, "show_lap": False, "temps": "track"})
        self.assertTrue(o.show_footer)
        o = get_relative_options({"show_race_time": False, "show_lap": False})
        self.assertFalse(o.show_footer)
