import unittest

from kerbhud.core.irdeltaanim import PULSE_S, IrDeltaAnimator


class IrDeltaAnim(unittest.TestCase):
    def test_new_car_enters_without_pulse(self):
        a = IrDeltaAnimator()
        a.update({1: 30}, 0.0)
        self.assertEqual(a.value(1), 30)
        self.assertEqual(a.pulse(1, 0.0), (0.0, 0))

    def test_number_rolls_to_the_new_value_with_a_pulse(self):
        a = IrDeltaAnimator()
        a.update({1: 30}, 0.0)
        a.update({1: 42}, 0.1)  # a projeção mudou: +30 -> +42
        mid = a.value(1)
        self.assertTrue(30 <= mid <= 42)
        s, d = a.pulse(1, 0.1)
        self.assertEqual(d, 1)
        self.assertGreater(s, 0.9)
        for k in range(1, 40):
            a.update({1: 42}, 0.1 + k * 0.05)
        self.assertEqual(a.value(1), 42)
        self.assertEqual(a.pulse(1, 0.1 + PULSE_S + 0.01), (0.0, 0))  # o pulso acaba

    def test_loss_pulses_red_direction_and_crosses_zero(self):
        a = IrDeltaAnimator()
        a.update({1: 5}, 0.0)
        a.update({1: -8}, 0.05)
        self.assertEqual(a.pulse(1, 0.05)[1], -1)
        for k in range(1, 60):
            a.update({1: -8}, 0.05 + k * 0.05)
        self.assertEqual(a.value(1), -8)

    def test_gone_cars_are_forgotten_and_fallback_works(self):
        a = IrDeltaAnimator()
        a.update({1: 3, 2: 4}, 0.0)
        a.update({1: 3}, 1.0)
        self.assertEqual(a.value(2, 99), 99)
        a.reset()
        self.assertEqual(a.value(1, 7), 7)


if __name__ == "__main__":
    unittest.main()
