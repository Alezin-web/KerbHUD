import unittest

from kerbhud.core.grid import apply_grid_order, is_pre_start, qualify_order
from kerbhud.core.model import CarState


def car(idx, pos=None, cls="GT3"):
    return CarState(idx=idx, position=pos, class_name=cls)


class GridOrder(unittest.TestCase):
    def test_states(self):
        self.assertTrue(all(is_pre_start(s) for s in (1, 2, 3)))
        self.assertFalse(any(is_pre_start(s) for s in (0, 4, 5, 6, None)))

    def test_qualify_order_uses_only_the_order_and_ignores_garbage(self):
        res = [{"CarIdx": 7, "Position": 2}, {"CarIdx": 3, "Position": 0}, {"CarIdx": 5, "Position": 1},
               {"CarIdx": 3, "Position": 9}, {"Position": 4}, {"CarIdx": "x", "Position": 1}]
        self.assertEqual(qualify_order(res), [3, 5, 7])  # base 0 ou 1 dá no mesmo
        self.assertEqual(qualify_order([{"CarIdx": 7, "Position": 3}, {"CarIdx": 2, "Position": 1}]), [2, 7])
        self.assertEqual(qualify_order(None), [])

    def test_grid_beats_whoever_entered_the_track_first(self):
        # eu (idx 1) fui P4 na classificação; entrei na pista antes dos outros e o jogo/ordem ao vivo me poria em P2
        cars = [car(1, 2), car(2, 1), car(3, 3), car(4, 4)]
        quali = [4, 3, 2, 1]
        apply_grid_order(cars, quali)
        self.assertEqual({c.idx: c.position for c in cars}, {4: 1, 3: 2, 2: 3, 1: 4})

    def test_class_positions_and_missing_cars(self):
        cars = [car(1, None, "A"), car(2, None, "B"), car(3, None, "A"), car(9, None, "A")]
        apply_grid_order(cars, [3, 2, 1])  # o 9 não se classificou: vai atrás
        by = {c.idx: (c.position, c.class_position) for c in cars}
        self.assertEqual(by, {3: (1, 1), 2: (2, 1), 1: (3, 2), 9: (4, 3)})

    def test_falls_back_to_official_positions_then_gives_up(self):
        cars = [car(1, 2), car(2, 1)]
        self.assertTrue(apply_grid_order(cars, []))
        self.assertEqual({c.idx: c.position for c in cars}, {2: 1, 1: 2})
        self.assertFalse(apply_grid_order([car(1), car(2)], []))


if __name__ == "__main__":
    unittest.main()
