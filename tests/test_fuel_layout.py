import unittest

from kerbhud.core.fuel import (FUEL_BASE_H, FUEL_ROW_H, Meter, fuel_design_size, fuel_row_usage, get_fuel_layout)
from kerbhud.core.layout import MODULES, design_size


class FuelLayoutTest(unittest.TestCase):
    def test_default_matches_the_original_size(self):
        spec = MODULES["fuel"]
        w, h = design_size("fuel", {})
        self.assertAlmostEqual(w, spec.design_w, delta=2)
        self.assertEqual(h, spec.design_h)
        lay = get_fuel_layout({})
        self.assertEqual(lay.rows, ("avg", "max", "min"))
        self.assertEqual(lay.cols, ("use", "laps", "add", "finish"))

    def test_rows_columns_and_history_change_the_size(self):
        full_w, full_h = fuel_design_size({})
        w, h = fuel_design_size({"row_max": False, "row_min": False, "row_last": True})
        self.assertEqual(h, FUEL_BASE_H + 2 * FUEL_ROW_H)
        self.assertLess(h, full_h)
        self.assertLess(fuel_design_size({"col_laps": False, "col_finish": False})[0], full_w)
        self.assertLess(fuel_design_size({"show_history": False})[0], full_w)

    def test_never_empty(self):
        lay = get_fuel_layout({"row_avg": False, "row_max": False, "row_min": False,
                               "col_use": False, "col_laps": False, "col_add": False, "col_finish": False})
        self.assertEqual(lay.rows, ("avg",))
        self.assertEqual(lay.cols, ("use",))

    def test_row_values(self):
        m = Meter("L", level=30.0, per_lap=2.0, last_lap=2.2, max_per_lap=2.4, min_per_lap=1.9, laps_to_go=10.0, reserve=0.5)
        self.assertEqual(fuel_row_usage(m, "avg"), 2.0)
        self.assertEqual(fuel_row_usage(m, "last"), 2.2)
        self.assertAlmostEqual(fuel_row_usage(m, "need"), 30.0 / 10.5)
        self.assertIsNone(fuel_row_usage(Meter("L", level=30.0), "need"))  # sem voltas até o fim: sem alvo


if __name__ == "__main__":
    unittest.main()
