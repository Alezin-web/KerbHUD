import unittest

from kerbhud.core.liftpoints import LIGHTS, LiftAdvisor, find_zones, lift_distance_m
from kerbhud.core.model import CarState, CarStatus, Inputs, SessionState, Snapshot

L = 5000.0


def lap_samples(t0=0.0, n=400):
    """Volta sintética: gás cheio de 0.10 a 0.40 (1500 m), freada em 0.40-0.45, curva, gás de 0.60 a 0.90."""
    out = []
    for k in range(n):
        pct = k / n
        brk = 0.8 if 0.40 <= pct < 0.45 else 0.0
        thr = 1.0 if (0.10 <= pct < 0.40 or 0.60 <= pct < 0.90) and not brk else (0.0 if brk else 0.3)
        if 0.90 <= pct < 0.93:
            brk = 0.7
            thr = 0.0
        out.append((pct, thr, brk, 70.0, t0 + k * 0.25))
    return out


def snap(pct, thr, brk, spd=70.0, status=CarStatus.RUNNING):
    return Snapshot(connected=True, cars=[CarState(idx=0, is_player=True, lap_dist_pct=pct, status=status)], player_idx=0,
                    session=SessionState(track_length_m=L), inputs=Inputs(throttle=thr, brake=brk, speed_ms=spd))


class Zones(unittest.TestCase):
    def test_finds_braking_zones_after_long_straights(self):
        z = find_zones(lap_samples(), L)
        self.assertEqual(len(z), 2)
        self.assertAlmostEqual(z[0].onset_pct, 0.40, places=2)
        self.assertGreater(z[0].straight_m, 1400)

    def test_short_full_throttle_is_not_a_zone(self):
        s = [(k / 100, 1.0 if k < 5 else 0.0, 0.0, 50.0, k) for k in range(100)]
        s[10] = (0.10, 0.0, 0.9, 50.0, 10)
        self.assertEqual(find_zones(s, L), [])

    def test_lift_distance_scales_with_saving_and_is_capped(self):
        z = find_zones(lap_samples(), L)[0]
        a = lift_distance_m(z, 2.0, 0.6, 100.0, 2)
        b = lift_distance_m(z, 4.0, 0.6, 100.0, 2)
        self.assertAlmostEqual(b, 2 * a, places=3)
        self.assertEqual(lift_distance_m(z, 90.0, 0.6, 100.0, 1), 200.0)  # teto
        self.assertEqual(lift_distance_m(z, 0.0, 0.6, 100.0, 2), 0.0)


class Advisor(unittest.TestCase):
    def _learn(self, adv):
        t = 0.0
        for pct, thr, brk, spd, _ in lap_samples():
            adv.update(snap(pct, thr, brk, spd), t, 5.0)
            t += 0.25
        adv.update(snap(0.0, 1.0, 0.0), t, 5.0)  # cruza a linha: fecha a volta
        return t

    def test_off_until_a_clean_lap_and_when_no_saving_needed(self):
        adv = LiftAdvisor()
        self.assertEqual(adv.update(snap(0.0, 1, 0), 0.0, 5.0).state, "off")
        self._learn(adv)
        self.assertEqual(len(adv.zones), 2)
        self.assertEqual(adv.update(snap(0.3, 1, 0), 9.0, None).state, "off")
        self.assertEqual(adv.update(snap(0.3, 1, 0), 9.0, 0.0).state, "off")

    def test_lights_fill_then_lift(self):
        adv = LiftAdvisor()
        self._learn(adv)
        far = adv.update(snap(0.12, 1, 0), 20.0, 5.0)
        self.assertEqual(far.state, "far")
        v = adv.update(snap(0.40 - (far.lift_m + 60) / L, 1, 0), 21.0, 5.0)
        self.assertEqual(v.state, "approach")
        self.assertTrue(0 < v.lit < LIGHTS)
        v2 = adv.update(snap(0.40 - (far.lift_m - 20) / L, 1, 0), 22.0, 5.0)
        self.assertEqual((v2.state, v2.lit), ("lift", LIGHTS))

    def test_pit_lap_is_not_learned(self):
        adv = LiftAdvisor()
        t = 0.0
        for k, (pct, thr, brk, spd, _) in enumerate(lap_samples()):
            adv.update(snap(pct, thr, brk, spd, CarStatus.PITS if k == 50 else CarStatus.RUNNING), t, 5.0)
            t += 0.25
        adv.update(snap(0.0, 1, 0), t, 5.0)
        self.assertEqual(adv.zones, [])


class InputsUi(unittest.TestCase):
    pass
