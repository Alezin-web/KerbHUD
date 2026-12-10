import unittest
from dataclasses import replace

from kerbhud.core.model import CarState, SessionState, Sim, Snapshot
from kerbhud.core.standings import (DEFAULT_COLUMNS, ORDER, LapGainTracker, build_standings, column_layout,
                                    get_standings_options, sanitize_order, standings_design_size)


def _snap(cars, track="Monza", stype="Race"):
    return Snapshot(sim=Sim.LMU, connected=True, session=SessionState(track_name=track, session_type=stype), cars=cars,
                    player_idx=0)


def _car(idx, last=None, best=None, tire="M", rear=None):
    return CarState(idx=idx, is_player=idx == 0, driver_name=f"P{idx}", car_number=str(idx), position=idx + 1,
                    class_position=idx + 1, last_lap=last, best_lap=best, tire=tire, tire_rear=rear, class_name="GT3")


class TimesAfterLapTest(unittest.TestCase):
    def snap(self, session_type, me_best=None, me_last=None):
        from kerbhud.core.model import CarState, SessionState, Snapshot
        me = CarState(idx=1, driver_name="Eu", is_player=True, best_lap=me_best, last_lap=me_last, position=1)
        other = CarState(idx=2, driver_name="Outro", best_lap=90.0, position=2)
        return Snapshot(connected=True, session=SessionState(session_type=session_type), cars=[me, other], player_idx=1)

    def test_hidden_in_practice_and_qualy_until_anyone_has_a_time(self):
        from kerbhud.core.standings import TIME_COLUMNS, get_standings_options, times_hidden
        o = get_standings_options({})
        self.assertTrue(o.times_after_lap)  # padrão: ligado
        self.assertEqual(TIME_COLUMNS, {"int", "gap", "best", "last", "recent", "trend"})
        for st in ("Practice", "Qualify", "Lone Qualify"):
            self.assertFalse(times_hidden(self.snap(st), o))  # outro piloto já tem tempo, eu não: as colunas aparecem
            self.assertFalse(times_hidden(self.snap(st, me_best=88.0), o))
            nobody = self.snap(st)
            nobody.cars[1].best_lap = None
            self.assertTrue(times_hidden(nobody, o))  # ninguém tem tempo ainda: escondidas
            nobody.cars[1].last_lap = 91.0
            self.assertFalse(times_hidden(nobody, o))

    def test_race_option_hides_times_until_anyone_has_a_lap(self):
        from kerbhud.core.standings import get_standings_options, times_hidden
        o = get_standings_options({"times_after_lap_race": True})
        race = self.snap("Race")
        self.assertFalse(times_hidden(race, o))  # outro já tem volta
        race.cars[1].best_lap = None
        self.assertTrue(times_hidden(race, o))  # ninguém completou volta
        self.assertFalse(times_hidden(race, get_standings_options({})))  # padrão: desligado na corrida
        self.assertFalse(times_hidden(self.snap("Practice", me_best=80.0), get_standings_options({"times_after_lap": False, "times_after_lap_race": True})))

    def test_never_hidden_in_race_when_off_or_without_a_local_driver(self):
        from kerbhud.core.standings import get_standings_options, times_hidden
        o = get_standings_options({})
        self.assertFalse(times_hidden(self.snap("Race"), o))
        self.assertFalse(times_hidden(self.snap("Practice"), get_standings_options({"times_after_lap": False})))
        sp = self.snap("Practice")
        sp.cars[0].is_player = False  # espectador: tem tempo de outro piloto, mostra
        self.assertFalse(times_hidden(sp, o))


class ColumnOrderTest(unittest.TestCase):
    def test_status_is_its_own_column_after_the_name_even_in_old_saved_orders(self):
        from kerbhud.core.standings import sanitize_order
        self.assertEqual(sanitize_order(["pos", "num", "name", "gap"])[:4], ("pos", "num", "name", "status"))  # layout antigo
        o = get_standings_options({"column_order": ["status", "pos", "num", "name"]})  # pessoa pôs o status onde quis
        self.assertEqual([c.key for c in column_layout(o)][:4], ["status", "pos", "num", "name"])
        off = get_standings_options({"columns": {"status": False}})
        self.assertNotIn("status", [c.key for c in column_layout(off)])  # desligada: some (e o nome ganha a largura)
        w_on = {c.key: c.w for c in column_layout(get_standings_options({}))}
        w_off = {c.key: c.w for c in column_layout(off)}
        self.assertEqual(w_on["name"] + w_on["status"], w_off["name"])  # a largura total do módulo não muda
        self.assertEqual(standings_design_size({}), standings_design_size({"columns": {"status": False}}))

    def test_default_order_is_the_original_one(self):
        o = get_standings_options({})
        self.assertEqual(o.order, ORDER)
        self.assertEqual([c.key for c in column_layout(o)][:4], ["pos", "num", "flag", "name"])
        self.assertNotIn("lastdiff", DEFAULT_COLUMNS)  # a coluna nova é opcional

    def test_custom_order_is_applied_without_changing_the_width(self):
        base = standings_design_size({})
        o = get_standings_options({"column_order": ["name", "pos", "num", "status", "last", "best"]})
        keys = [c.key for c in column_layout(o)]
        self.assertEqual(keys[:4], ["name", "pos", "num", "status"])
        self.assertLess(keys.index("last"), keys.index("best"))
        self.assertEqual(standings_design_size({"column_order": ["name", "pos", "num", "status", "last", "best"]}), base)
        x = [c.x for c in column_layout(o)]
        self.assertEqual(x, sorted(x))  # sem sobreposição

    def test_invalid_order_is_cleaned_and_completed(self):
        self.assertEqual(sanitize_order(["gap", "gap", "xx", "pos"]), ("gap", "pos") + tuple(k for k in ORDER if k not in ("gap", "pos")))
        self.assertEqual(sanitize_order("lixo"), ORDER)
        self.assertEqual(sanitize_order(None), ORDER)


class LastLapGainTest(unittest.TestCase):
    def test_gain_and_loss_against_the_previous_best(self):
        t = LapGainTracker()
        t.update(_snap([_car(0, 91.0, 90.0)]))  # primeira leitura: ficou 1.0 s atrás da melhor
        self.assertAlmostEqual(t.update(_snap([_car(0, 91.0, 90.0)]))[0], 1.0)
        g = t.update(_snap([_car(0, 89.5, 89.5)]))  # nova volta que é a nova melhor: ganhou 0.5 s
        self.assertAlmostEqual(g[0], -0.5)
        g = t.update(_snap([_car(0, 90.2, 89.5)]))
        self.assertAlmostEqual(g[0], 0.7)

    def test_unknown_when_there_is_no_previous_best(self):
        t = LapGainTracker()
        self.assertNotIn(0, t.update(_snap([_car(0, 90.0, 90.0)])))  # só vi a melhor: não dá para dizer
        self.assertNotIn(1, t.update(_snap([_car(1), _car(0, 90.0, 90.0)])))

    def test_resets_on_a_new_session(self):
        t = LapGainTracker()
        t.update(_snap([_car(0, 91.0, 90.0)]))
        self.assertEqual(t.update(_snap([_car(0)], stype="Practice")), {})

    def test_rows_carry_the_gain(self):
        snap = _snap([_car(0, 91.0, 90.0), _car(1, 92.0, 92.0)])
        view = build_standings(snap, get_standings_options({}), gains={0: 1.0})
        rows = {r.car.idx: r for r in view.rows}
        self.assertEqual(rows[0].last_gain, 1.0)
        self.assertIsNone(rows[1].last_gain)


class RearTireTest(unittest.TestCase):
    def test_rear_tire_only_when_different(self):
        snap = _snap([_car(0, tire="H", rear="M"), _car(1, tire="M", rear="M"), _car(2, tire="S")])
        rows = {r.car.idx: r for r in build_standings(snap, get_standings_options({})).rows}
        self.assertEqual((rows[0].tire, rows[0].tire_rear), ("H", "M"))
        self.assertIsNone(rows[1].tire_rear)  # igual à frente: um pneu só
        self.assertIsNone(rows[2].tire_rear)  # o jogo não informa o de trás
        off = {r.car.idx: r for r in build_standings(snap, get_standings_options({"tire_axles": False})).rows}
        self.assertIsNone(off[0].tire_rear)

    def test_session_style_validation(self):
        self.assertEqual(get_standings_options({"session_style": "lixo"}).session_style, "icon")
        self.assertEqual(get_standings_options({"session_style": "both"}).session_style, "both")


class TireLettersTest(unittest.TestCase):
    def test_letters_front_and_rear(self):
        snap = _snap([_car(0, tire="M"), _car(1, tire="H", rear="M"), _car(2, tire=None)])
        rows = {r.car.idx: r for r in build_standings(snap, get_standings_options({"tire_style": "letters"})).rows}
        self.assertEqual(rows[0].tire_letters, "MMMM")  # sem o pneu de trás informado: vale o da frente
        self.assertEqual(rows[1].tire_letters, "HHMM")
        self.assertEqual(rows[2].tire_letters, "")
        off = {r.car.idx: r for r in build_standings(snap, get_standings_options({})).rows}
        self.assertEqual(off[0].tire_letters, "")

    def test_letters_column_is_wider_and_style_validated(self):
        w_ring = {c.key: c.w for c in column_layout(get_standings_options({}))}["tire"]
        w_let = {c.key: c.w for c in column_layout(get_standings_options({"tire_style": "letters"}))}["tire"]
        self.assertGreater(w_let, w_ring)
        self.assertEqual(get_standings_options({"tire_style": "lixo"}).tire_style, "ring")


class SectorGapTest(unittest.TestCase):
    def test_sector_gaps(self):
        from kerbhud.core.laptiming import sector_gaps
        self.assertEqual(sector_gaps([30.2, 40.0, None], [30.0, 40.0, 31.0]), [30.2 - 30.0, 0.0, None])
        self.assertEqual(sector_gaps([30.0], []), [None])


if __name__ == "__main__":
    unittest.main()
