import unittest

from kerbhud.core.carstats import CarStats
from kerbhud.core.model import CarDamage, CarState, CarStatus, SessionState, Snapshot
from kerbhud.core.standings import (COLUMN_KEYS, DEFAULT_COLUMNS, build_standings, car_integrity,
                                    column_layout, get_standings_options, sanitize_order)


def snap(t, cars, session="Race", damage=None):
    s = Snapshot(connected=True, session=SessionState(track_name="Spa", session_type=session), cars=cars, player_idx=1,
                 damage=damage)
    s.timestamp = t
    return s


def car(i, pos, laps, status=CarStatus.RUNNING, **kw):
    return CarState(idx=i, driver_name=f"P{i}", position=pos, laps_completed=laps, status=status, class_name="GT3",
                    car_number=str(i), is_player=(i == 1), **kw)


class CarStatsTest(unittest.TestCase):
    def test_stops_counted_on_pit_entry_and_stint_restarts(self):
        st = CarStats()
        plan = [(0, 5, CarStatus.RUNNING), (10, 6, CarStatus.RUNNING), (20, 7, CarStatus.PITS), (30, 7, CarStatus.PITS),
                (40, 7, CarStatus.RUNNING), (50, 9, CarStatus.RUNNING), (60, 10, CarStatus.PITS), (70, 10, CarStatus.RUNNING)]
        for t, laps, status in plan:
            c = car(1, 1, laps, status)
            st.update(snap(float(t), [c]))
        self.assertEqual(st.stops(c), 2)
        self.assertEqual(st.stint_laps(c), 0)  # acabou de sair dos boxes
        c2 = car(1, 1, 12)
        self.assertEqual(st.stint_laps(c2), 2)

    def test_game_value_wins_over_derived(self):
        st = CarStats()
        c = car(1, 1, 5, pit_stops=3)
        st.update(snap(0.0, [c]))
        self.assertEqual(st.stops(c), 3)

    def test_first_sight_in_pit_is_not_a_stop(self):
        st = CarStats()
        c = car(1, 1, 0, CarStatus.PITS)
        st.update(snap(0.0, [c]))
        self.assertEqual(st.stops(c), 0)

    def test_position_change_needs_old_sample(self):
        st = CarStats()
        st.update(snap(0.0, [car(1, 5, 1)]))
        now = car(1, 3, 1)
        st.update(snap(3.0, [now]))
        self.assertIsNone(st.pos_change(now, 3.0))  # amostra muito nova
        st.update(snap(30.0, [now]))
        self.assertEqual(st.pos_change(now, 30.0), 2)  # ganhou 2 posições (era 5, agora 3)
        st.update(snap(200.0, [now]))
        self.assertIsNone(st.pos_change(now, 200.0))  # fora da janela de 60 s: sem amostra

    def test_resets_with_new_session(self):
        st = CarStats()
        st.update(snap(0.0, [car(1, 1, 5, CarStatus.RUNNING)]))
        st.update(snap(1.0, [car(1, 1, 5, CarStatus.PITS)]))
        st.update(snap(2.0, [car(1, 1, 5)], session="Qualify"))
        self.assertEqual(st.stops(car(1, 1, 5)), 0)

    def test_integrity_from_damage_zones(self):
        s = snap(0.0, [car(1, 1, 1)], damage=CarDamage(zones=[0, 0, 0, 0, 0, 0, 0, 0]))
        self.assertEqual(car_integrity(s), 100.0)
        s = snap(0.0, [car(1, 1, 1)], damage=CarDamage(zones=[2, 2, 2, 2, 0, 0, 0, 0]))
        self.assertEqual(car_integrity(s), 50.0)
        self.assertIsNone(car_integrity(snap(0.0, [car(1, 1, 1)], damage=CarDamage())))
        self.assertIsNone(car_integrity(snap(0.0, [car(1, 1, 1)])))

    def test_new_columns_are_optional_and_orderable(self):
        for k in ("model", "stops", "stint", "pen", "pitreq", "integrity", "ptrend"):
            self.assertIn(k, COLUMN_KEYS)
            self.assertNotIn(k, DEFAULT_COLUMNS)
            self.assertIn(k, sanitize_order(None))
        o = get_standings_options({"columns": {k: True for k in ("model", "stops", "ptrend")}})
        self.assertEqual({"model", "stops", "ptrend"} - {c.key for c in column_layout(o)}, set())

    def test_rows_carry_the_new_values(self):
        st = CarStats()
        me, other = car(1, 1, 5, pit_stops=1, penalties=2, pit_request=True, car_model="Porsche 911"), car(2, 2, 5)
        s0 = snap(0.0, [me, other])
        st.update(s0)
        s1 = snap(30.0, [car(1, 1, 6, pit_stops=1, penalties=2, pit_request=True, car_model="Porsche 911"),
                         car(2, 2, 6)],
                  damage=CarDamage(zones=[2, 0, 0, 0, 0, 0, 0, 0]))
        st.update(s1)
        view = build_standings(s1, get_standings_options({}), None, None, None, None, st)
        rows = {r.car.idx: r for r in view.rows}
        r = rows[1]
        self.assertEqual((r.stops, r.penalties, r.pit_request, r.integrity, r.model), (1, 2, True, 87.5, "Porsche 911"))
        self.assertEqual(r.stint_laps, 1)
        self.assertIsNone(rows[2].integrity)  # só o carro do piloto local tem dano conhecido
        self.assertIsNone(rows[2].penalties)


if __name__ == "__main__":
    unittest.main()
