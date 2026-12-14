import unittest

from kerbhud.core import numfmt as NF
from kerbhud.core.model import CarState, SessionState, Snapshot
from kerbhud.core.module_options import specs_for
from kerbhud.core.standings import (COLUMN_KEYS, DEFAULT_COLUMNS, SPACER, HeaderLine, StandingsRow, build_standings,
                                    get_standings_options, merge_favorites, select_lines_by_counts)
from kerbhud.core.standings_struct import (DEFAULT_HEADER, effective_columns, get_struct, is_favorite, parse_favorites,
                                           session_kind)


def car(i, pos, name, cls="GT3", num=None, **kw):
    return CarState(idx=i, driver_name=name, position=pos, class_name=cls, car_number=num or str(i), best_lap=80.0 + i,
                    last_lap=81.0, gap_leader=float(i), laps_completed=3, is_player=(i == 1), **kw)


def snap(cars, session="Race"):
    return Snapshot(connected=True, session=SessionState(session_type=session, track_name="Spa"), cars=cars, player_idx=1)


class StructTest(unittest.TestCase):
    def test_defaults(self):
        st = get_struct({}, COLUMN_KEYS, DEFAULT_COLUMNS)
        self.assertEqual((st.group_gap, st.favorites, st.session_columns, st.header_items), (False, (), False, DEFAULT_HEADER))
        self.assertIsNone(st.columns_race)

    def test_favorites_parsing_and_matching(self):
        self.assertEqual(parse_favorites(" Alex ; #12,alex ,, "), ("alex", "#12"))
        self.assertEqual(parse_favorites(None), ())
        favs = parse_favorites("silva, #7")
        self.assertTrue(is_favorite(car(2, 2, "Ana Silva"), favs))
        self.assertTrue(is_favorite(car(3, 3, "Beto Souza", num="7"), favs))
        self.assertFalse(is_favorite(car(4, 4, "Caio Lima", num="17"), favs))
        self.assertFalse(is_favorite(car(1, 1, "Eu Silva"), favs))  # eu não sou favorito de mim mesmo

    def test_session_columns(self):
        o = {"session_columns": True, "columns_race": {"gap": False, "tire": True}}
        st = get_struct(o, COLUMN_KEYS, DEFAULT_COLUMNS)
        base = DEFAULT_COLUMNS
        race = effective_columns(base, st, "Race")
        self.assertNotIn("gap", race)
        self.assertEqual(effective_columns(base, st, "Qualify"), base)  # sem conjunto próprio: usa o geral
        off = get_struct({"columns_race": {"gap": False}}, COLUMN_KEYS, DEFAULT_COLUMNS)
        self.assertEqual(effective_columns(base, off, "Race"), base)  # opção desligada: ignora
        self.assertEqual([session_kind(x) for x in ("Race", "Lone Qualify", "Open Practice", None)],
                         ["race", "qualify", "practice", "practice"])

    def test_header_items(self):
        st = get_struct({"header_items": {"time": False, "sof": True, "air": True}}, COLUMN_KEYS, DEFAULT_COLUMNS)
        self.assertNotIn("time", st.header_items)
        self.assertIn("sof", st.header_items)
        self.assertIn("count", st.header_items)  # o que não foi dito segue o padrão

    def test_interval_format_is_separate_from_gap(self):
        tf = NF.get_text_format({"gap_decimals": "3", "int_decimals": "1", "int_sign": "none", "int_leader": "lead"})
        tfi = NF.for_interval(tf)
        self.assertEqual((NF.gap(1.2345, 0, tf), NF.gap(1.2345, 0, tfi)), ("+1.234", "1.2"))
        self.assertEqual((NF.leader(tf), NF.leader(tfi)), ("—", "LEAD"))
        same = NF.for_interval(NF.TextFormat())
        self.assertEqual(same, NF.TextFormat())
        o = get_standings_options({"gap_decimals": "3", "int_decimals": "1", "int_sign": "none"})
        rows = {r.car.idx: r for r in build_standings(snap([car(1, 1, "A"), car(2, 2, "B")]), o).rows}
        self.assertEqual((rows[2].gap_text, rows[2].int_text), ("+1.000", "1.0"))

    def _groups(self, opts, n=12):
        cars = [car(i, i, f"Pilot{i}") for i in range(1, n + 1)]
        cars += [car(100 + j, n + 1 + j, f"Gtp{j}", cls="GTP", num=str(100 + j)) for j in range(3)]
        return build_standings(snap(cars), opts).groups

    def test_favorites_stay_visible_and_gap_between_classes(self):
        opts = get_standings_options({"favorites": "pilot11", "top_rows": 1, "around_rows": 1, "group_gap": True})
        groups = self._groups(opts)
        lines = select_lines_by_counts(groups, 40, opts)
        names = [l.name for l in lines if isinstance(l, StandingsRow)]
        self.assertIn("Pilot11", names)  # longe do topo e do piloto, mas favorito: aparece
        fav = next(l for l in lines if isinstance(l, StandingsRow) and l.name == "Pilot11")
        self.assertTrue(fav.favorite)
        self.assertEqual(sum(1 for l in lines if l is SPACER), 1)  # um espaço entre as duas classes
        i = lines.index(SPACER)
        self.assertIsInstance(lines[i + 1], HeaderLine)
        plain = get_standings_options({"top_rows": 1, "around_rows": 1})
        self.assertNotIn("Pilot11", [l.name for l in select_lines_by_counts(self._groups(plain), 40, plain) if isinstance(l, StandingsRow)])
        self.assertNotIn(SPACER, select_lines_by_counts(self._groups(plain), 40, plain))

    def test_merge_favorites_inserts_cut_marks(self):
        opts = get_standings_options({"favorites": "pilot8"})
        g = self._groups(opts)[0]
        out = merge_favorites(g, g.rows[:3] + [None] + g.rows[-1:])
        self.assertIn(g.rows[7], out)
        self.assertEqual(out.count(None), 2)  # 1-3 … 8 … 12

    def test_options_listed(self):
        keys = {o.key: o for o in specs_for("standings")}
        for k in ("favorites", "fav_color", "group_gap", "session_columns", "header_items", "columns_practice",
                  "columns_qualify", "columns_race", "int_decimals", "int_sign", "int_leader"):
            self.assertIn(k, keys)
        self.assertEqual(keys["favorites"].kind, "text")
        self.assertEqual(keys["header_items"].kind, "slots")  # liga/desliga e reordena (aba "Cabeçalho e rodapé")
        self.assertEqual(keys["footer_items"].kind, "slots")
        self.assertEqual(keys["favorites"].get({"favorites": "A, #3"}), "a, #3")
        self.assertEqual(keys["columns_race"].get({}), set(DEFAULT_COLUMNS))
        self.assertNotIn("favorites", {o.key for o in specs_for("relative")})


if __name__ == "__main__":
    unittest.main()
