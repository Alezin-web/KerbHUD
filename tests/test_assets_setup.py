import tempfile
import unittest
from pathlib import Path

from kerbhud.core import assets_setup as A
from kerbhud.core.flags import ALL_CODES
from kerbhud.core.logos import CANDIDATES


def _fill(d: Path, names, ext=".png"):
    d.mkdir(parents=True, exist_ok=True)
    for n in names:
        (d / f"{n}{ext}").write_bytes(b"x")


class AssetsSetup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.logos, self.flags = self.root / "logos", self.root / "flags"
        self.keys = [k for k, v in CANDIDATES.items() if v]

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_install_asks_for_both(self):
        ask, needs = A.should_ask({}, self.logos, self.flags)
        self.assertTrue(ask)
        self.assertEqual((needs.logos, needs.flags), (True, True))

    def test_already_downloaded_does_not_ask(self):
        _fill(self.logos, self.keys)
        _fill(self.flags, ALL_CODES)
        self.assertFalse(A.should_ask({}, self.logos, self.flags)[0])

    def test_only_what_is_missing(self):
        _fill(self.logos, self.keys)
        ask, needs = A.should_ask({}, self.logos, self.flags)
        self.assertTrue(ask)
        self.assertEqual((needs.logos, needs.flags), (False, True))

    def test_a_few_own_files_still_counts_as_missing(self):
        _fill(self.logos, self.keys[:2])
        self.assertTrue(A.assets_needed(self.logos, self.flags).logos)

    def test_declined_or_done_never_asks_again(self):
        for state in ("declined", "done"):
            self.assertFalse(A.should_ask({A.SETTING: state}, self.logos, self.flags)[0])


if __name__ == "__main__":
    unittest.main()
