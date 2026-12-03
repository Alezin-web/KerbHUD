import unittest
from kerbhud.core.relative import format_driver_name, get_relative_options


class NameFormat(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(format_driver_name("Alex Emanuel", "full"), "Alex Emanuel")
        self.assertEqual(format_driver_name("Alex Emanuel", "initial_first"), "A. Emanuel")
        self.assertEqual(format_driver_name("alex emanuel", "initial_last"), "alex E.")
        self.assertEqual(format_driver_name("Alex M. Emanuel", "initial_first"), "A. Emanuel")
        self.assertEqual(format_driver_name("Alex", "initial_last"), "Alex")
        self.assertEqual(format_driver_name("", "initial_first"), "")

    def test_option_default_and_invalid(self):
        self.assertEqual(get_relative_options({}).name_format, "full")
        self.assertEqual(get_relative_options({"name_format": "x"}).name_format, "full")
        self.assertEqual(get_relative_options({"name_format": "initial_last"}).name_format, "initial_last")


if __name__ == "__main__":
    unittest.main()
