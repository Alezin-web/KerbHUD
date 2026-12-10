import unittest

from kerbhud.core.autoprofile import (AutoProfileSwitcher, ProfileRule, SETTLE_S, best_rule, context_of, parse_rules)
from kerbhud.core.model import CarState, SessionState, Sim, Snapshot
from kerbhud.core.settings_schema import settings_to_patch, validate_patch
from kerbhud.core.wheels import get_wheel_size
from kerbhud.core.module_options import specs_for

LAYOUTS = {"Corrida", "Treino", "Broadcast", "Telemetria"}


def snap(sim=Sim.LMU, track="Circuit de la Sarthe", car="Ferrari 499P", demo=False, connected=True, player=True):
    cars = [CarState(idx=1, driver_name="Eu", is_player=player, car_model=car, class_name="Hypercar")]
    return Snapshot(sim=sim, connected=connected, is_demo=demo, session=SessionState(track_name=track), cars=cars, player_idx=1 if player else None)


class AutoProfileTest(unittest.TestCase):
    def test_parse_rules(self):
        text = """# comentário
        lmu | le mans | hypercar => Corrida
        iRacing | spa | => Treino
        * | * | gt3 => Broadcast
        sim_desconhecido | x | y => Corrida
        sem seta
        iracing | spa | porsche =>
        """
        rules = parse_rules(text)
        self.assertEqual(rules, [ProfileRule("lmu", "le mans", "hypercar", "Corrida"),
                                 ProfileRule("iracing", "spa", "", "Treino"),
                                 ProfileRule("", "", "gt3", "Broadcast")])
        self.assertEqual(parse_rules(None), [])
        self.assertEqual(parse_rules("a => b\n" * 100).__len__(), 0)  # jogo "a" inválido
        self.assertEqual(len(parse_rules("lmu => X\n" * 100)), 40)

    def test_context(self):
        self.assertEqual(context_of(snap()), ("lmu", "circuit de la sarthe", "ferrari 499p hypercar"))
        self.assertIsNone(context_of(snap(demo=True)))
        self.assertIsNone(context_of(snap(connected=False)))
        self.assertIsNone(context_of(snap(player=False)))
        self.assertIsNone(context_of(None))

    def test_most_specific_rule_wins_and_unknown_layout_is_skipped(self):
        rules = parse_rules("lmu => Corrida\nlmu | sarthe => Treino\nlmu | sarthe | 499 => Telemetria\nlmu | sarthe | 499 => Fantasma")
        ctx = context_of(snap())
        self.assertEqual(best_rule(rules, ctx, LAYOUTS).layout, "Telemetria")
        self.assertEqual(best_rule(rules, ctx, {"Corrida", "Treino"}).layout, "Treino")
        self.assertIsNone(best_rule(rules, ("iracing", "spa", "x"), {"Treino"}))
        self.assertEqual(best_rule(parse_rules("lmu => Corrida\nlmu => Treino"), ctx, LAYOUTS).layout, "Corrida")  # empate: a primeira

    def test_switcher_waits_switches_once_and_respects_manual_changes(self):
        sw = AutoProfileSwitcher()
        rules = parse_rules("lmu | sarthe => Treino\niracing | spa => Broadcast")
        run = lambda s, t, cur="Corrida", on=True: sw.update(s, rules, on, cur, LAYOUTS, t)
        self.assertIsNone(run(snap(), 0.0))
        self.assertIsNone(run(snap(), SETTLE_S - 1))  # ainda não estabilizou
        self.assertEqual(run(snap(), SETTLE_S + 0.1), "Treino")
        self.assertIsNone(run(snap(), 60.0, cur="Corrida"))  # a pessoa voltou ao Corrida na mão: não briga
        self.assertIsNone(run(snap(), 120.0, cur="Treino"))
        # contexto mudou (outra pista/jogo): recomeça
        s2 = snap(sim=Sim.IRACING, track="Spa-Francorchamps", car="Porsche 911")
        self.assertIsNone(run(s2, 130.0, cur="Treino"))
        self.assertEqual(run(s2, 130.0 + SETTLE_S + 1, cur="Treino"), "Broadcast")

    def test_disabled_demo_and_no_match(self):
        sw = AutoProfileSwitcher()
        rules = parse_rules("lmu => Treino")
        self.assertIsNone(sw.update(snap(), rules, False, "Corrida", LAYOUTS, 0.0))
        self.assertIsNone(sw.update(snap(), rules, False, "Corrida", LAYOUTS, 100.0))  # desligado: nunca troca
        self.assertIsNone(sw.update(snap(demo=True), rules, True, "Corrida", LAYOUTS, 200.0))
        sw2 = AutoProfileSwitcher()
        sw2.update(snap(), rules, True, "Treino", LAYOUTS, 0.0)
        self.assertIsNone(sw2.update(snap(), rules, True, "Treino", LAYOUTS, 10.0))  # já está nele

    def test_settings_roundtrip(self):
        patch = settings_to_patch({"auto_profiles_enabled": True, "auto_profiles": "lmu => X"})
        self.assertEqual((patch["auto_profiles_enabled"], patch["auto_profiles"]), (True, "lmu => X"))
        self.assertEqual(settings_to_patch({})["auto_profiles"], "")
        out = validate_patch({"auto_profiles_enabled": 1, "auto_profiles": "x" * 5000})[0]
        self.assertTrue(out["auto_profiles_enabled"])
        self.assertEqual(len(out["auto_profiles"]), 4000)

    def test_wheel_size(self):
        self.assertEqual([get_wheel_size(o) for o in ({}, {"wheel_size": 125}, {"wheel_size": "150"}, {"wheel_size": 99}, {"wheel_size": "x"})],
                         [100, 125, 150, 100, 100])
        o = {x.key: x for x in specs_for("inputs")}["wheel_size"]
        self.assertEqual(o.get({"wheel_size": 125}), 125)
        self.assertEqual([v for v, _l in o.choices], [100, 125, 150])


if __name__ == "__main__":
    unittest.main()
