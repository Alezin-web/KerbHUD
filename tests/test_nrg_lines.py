import unittest

from kerbhud.core.model import CarState
from kerbhud.core.standings import (ColumnSpec, HeaderLine, SPACER, StandingsRow, get_standings_options, column_layout,
                                    nrg_line_widths)


def row(energy):
    r = StandingsRow.__new__(StandingsRow)
    r.energy_pct = energy
    return r


class NrgPerClassTest(unittest.TestCase):
    def cols(self, order=None):
        o = get_standings_options({"columns": {"nrg": True}})
        return column_layout(o)

    def test_class_without_nrg_ends_before_the_nrg_column(self):
        cols = self.cols()
        nrg = next(c for c in cols if c.key == "nrg")
        full = nrg.x + nrg.w
        lines = [HeaderLine("LMP2", "#fff", 2), row(None), row(None), HeaderLine("GT3", "#0f0", 2), row(80.0), row(None)]
        w = nrg_line_widths(lines, cols, full)
        self.assertEqual(w[:3], [nrg.x] * 3)
        self.assertEqual(w[3:], [full] * 3)

    def test_no_change_when_every_or_no_class_has_nrg_or_column_absent(self):
        cols = self.cols()
        full = 1000.0
        both = [HeaderLine("A", "#fff", 1), row(10.0), HeaderLine("B", "#fff", 1), row(20.0)]
        none = [HeaderLine("A", "#fff", 1), row(None), HeaderLine("B", "#fff", 1), row(None)]
        self.assertEqual(nrg_line_widths(both, cols, full), [full] * 4)
        self.assertEqual(nrg_line_widths(none, cols, full), [full] * 4)
        no_nrg = [c for c in cols if c.key != "nrg"]
        mixed = [HeaderLine("A", "#fff", 1), row(None), HeaderLine("B", "#fff", 1), row(20.0)]
        self.assertEqual(nrg_line_widths(mixed, no_nrg, full), [full] * 4)

    def test_untouched_when_nrg_is_not_the_last_column(self):
        cols = self.cols()
        moved = [c for c in cols if c.key != "nrg"]
        last = moved[-1]
        moved.insert(0, ColumnSpec("nrg", 0.0, 100.0, "left"))
        mixed = [HeaderLine("A", "#fff", 1), row(None), HeaderLine("B", "#fff", 1), row(20.0)]
        self.assertEqual(nrg_line_widths(mixed, moved, 900.0), [900.0] * 4)
