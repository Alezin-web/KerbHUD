"""Notas de pista: arquivo por circuito, próxima curva com nota e a distância até ela."""
import tempfile
import unittest
from pathlib import Path

from kerbhud.core import tracknotes as TN
from kerbhud.core.corners import Corner


def corners(*pcts):
    return [Corner(i + 1, p, 0, 0, 0, 1) for i, p in enumerate(pcts)]


class TestStore(unittest.TestCase):
    def test_save_load_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            st = TN.NotesStore(Path(d) / "notes")
            self.assertTrue(st.load("x").empty)
            st.save("iracing-spa", TN.TrackNotes("Geral", {1: "Frear no 150", 2: "  ", 3: "x" * 500}))
            n = st.load("iracing-spa")
            self.assertEqual(n.general, "Geral")
            self.assertEqual(set(n.corners), {1, 3})  # nota vazia não é salva
            self.assertEqual(len(n.corners[3]), TN.MAX_NOTE)
            (Path(d) / "notes" / "ruim.json").write_text("{nada", encoding="utf-8")
            self.assertTrue(st.load("ruim").empty)


class TestUpcoming(unittest.TestCase):
    def setUp(self):
        self.c = corners(0.10, 0.30, 0.55, 0.80)
        self.n = TN.TrackNotes("", {1: "C1 nota", 3: "C3 nota", 4: "C4 nota"})

    def test_next_corner_with_note_and_distance(self):
        u = TN.upcoming(0.25, self.c, self.n, 4000.0, 400)  # C2 não tem nota: pula para a C3
        self.assertEqual([x.number for x in u], [3])  # longe: só a próxima (a seguinte fica para quando chegar perto)
        self.assertAlmostEqual(u[0].dist_m, 1200.0)
        u = TN.upcoming(0.52, self.c, self.n, 4000.0, 2000)
        self.assertEqual([x.number for x in u], [3, 4])
        self.assertAlmostEqual(u[0].dist_m, 120.0)

    def test_wraps_around_the_lap_and_skips_just_passed(self):
        u = TN.upcoming(0.95, self.c, self.n, 4000.0, 1000)
        self.assertEqual(u[0].number, 1)
        self.assertAlmostEqual(u[0].dist_m, 600.0)
        u = TN.upcoming(0.551, self.c, self.n, 4000.0, 400)  # acabou de passar do ápice da C3
        self.assertEqual(u[0].number, 4)

    def test_all_corners_and_no_data(self):
        u = TN.upcoming(0.25, self.c, self.n, 4000.0, 400, only_with_notes=False)
        self.assertEqual(u[0].number, 2)
        self.assertEqual(TN.upcoming(None, self.c, self.n, 4000.0, 400), [])
        self.assertEqual(TN.upcoming(0.2, [], self.n, 4000.0, 400), [])

    def test_options_and_size(self):
        o = TN.get_notes_options({"lookahead_m": 7, "text_size": "L", "show_next": False})
        self.assertEqual((o.lookahead_m, o.text_size, o.show_next), (400, "L", False))
        self.assertGreater(TN.notes_design_size({"text_size": "L"})[0], TN.notes_design_size({})[0])
        self.assertEqual(TN.fmt_dist(1234), "1.2 km")
        self.assertEqual(TN.fmt_dist(237), "240 m")


if __name__ == "__main__":
    unittest.main()
