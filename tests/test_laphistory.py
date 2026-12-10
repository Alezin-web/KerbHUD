import unittest

from kerbhud.core.laphistory import LapHistory, get_lap_style
from kerbhud.core.model import CarState, SessionState, Snapshot
from kerbhud.core.module_options import specs_for
from kerbhud.core.standings import (COLUMN_KEYS, DEFAULT_COLUMNS, build_standings, column_layout,
                                    get_standings_options, sanitize_order)


def snap(last_by_idx, track="Spa", session="Race", best=None):
    cars = [CarState(idx=i, driver_name=f"P{i}", position=i, class_name="GT3", car_number=str(i), last_lap=lap,
                     best_lap=(best or {}).get(i, lap), is_player=(i == 1)) for i, lap in last_by_idx.items()]
    return Snapshot(connected=True, session=SessionState(track_name=track, session_type=session), cars=cars, player_idx=1)


class LapHistoryTest(unittest.TestCase):
    def test_records_only_new_laps(self):
        h = LapHistory()
        for lap in (90.0, 90.0, 89.0, None, 89.0, 91.0):
            h.update(snap({1: lap}))
        self.assertEqual(h.laps(1), [90.0, 89.0, 91.0])

    def test_recent_best_and_change(self):
        h = LapHistory()
        for lap in (95.0, 92.0, 93.0, 91.0, 94.0):
            h.update(snap({1: lap}))
        self.assertEqual(h.recent_best(1, 3), 91.0)  # entre as 3 últimas (93, 91, 94)
        self.assertEqual(h.recent_best(1, 5), 91.0)
        self.assertEqual(h.change(1, 3), 94.0 - 92.0)  # volta atual menos a de 3 voltas antes
        self.assertIsNone(h.change(1, 5))  # precisa de 6 voltas
        self.assertIsNone(h.recent_best(9, 3))

    def test_resets_on_new_session(self):
        h = LapHistory()
        h.update(snap({1: 90.0}))
        h.update(snap({1: 90.0}, session="Qualify"))
        self.assertEqual(h.laps(1), [90.0])  # recomeçou: não herda voltas da sessão anterior
        h.reset()
        self.assertEqual(h.laps(1), [])

    def test_lap_style_options(self):
        self.assertTrue(get_lap_style({}).is_default)
        s = get_lap_style({"recent_laps": "10", "last_colors": True, "best_style": "text"})
        self.assertEqual((s.recent_laps, s.last_colors, s.best_style), (10, True, "text"))
        self.assertEqual(get_lap_style({"recent_laps": 7, "best_style": "x"}).recent_laps, 5)

    def test_columns_are_optional_and_orderable(self):
        for k in ("recent", "trend"):
            self.assertIn(k, COLUMN_KEYS)
            self.assertNotIn(k, DEFAULT_COLUMNS)
            self.assertIn(k, sanitize_order(None))
        o = get_standings_options({"columns": {"recent": True, "trend": True}})
        keys = [c.key for c in column_layout(o)]
        self.assertIn("recent", keys)
        self.assertIn("trend", keys)
        self.assertNotIn("recent", [c.key for c in column_layout(get_standings_options({}))])

    def test_standings_rows_have_recent_trend_and_last_flags(self):
        h = LapHistory()
        opts = get_standings_options({"recent_laps": 3})
        # P1 e P2: 4 voltas; P1 faz a melhor da classe na última volta
        for l1, l2 in ((92.0, 93.0), (91.0, 92.5), (93.0, 92.0), (90.0, 92.2)):
            s = snap({1: l1, 2: l2}, best={1: min(l1, 90.0 if l1 == 90.0 else 91.0), 2: 92.0})
            h.update(s)
        view = build_standings(s, opts, None, None, {1: -1.0, 2: 0.2}, h)
        rows = {r.car.idx: r for r in view.rows}
        self.assertEqual(rows[1].recent_text, "1:30.000")
        self.assertAlmostEqual(rows[1].trend_s, 90.0 - 92.0)  # 90 - volta de 3 atrás (92)
        self.assertEqual(rows[1].last_flag, "class")  # última = a melhor da classe
        self.assertEqual(rows[2].last_flag, "")
        view2 = build_standings(s, opts, None, None, {1: -1.0, 2: -0.5}, h)
        self.assertEqual({r.car.idx: r.last_flag for r in view2.rows}[2], "pb")  # bateu a própria melhor
        # sem histórico: sem valores inventados
        view3 = build_standings(s, opts)
        self.assertEqual((view3.rows[0].recent_text, view3.rows[0].trend_s), ("—", None))

    def test_lap_options_listed(self):
        keys = {o.key for o in specs_for("standings") if o.group == "voltas"}
        self.assertEqual(keys, {"best_style", "last_colors", "recent_laps"})
        self.assertFalse([o for o in specs_for("relative") if o.group == "voltas"])


if __name__ == "__main__":
    unittest.main()
