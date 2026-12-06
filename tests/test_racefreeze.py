import unittest

from kerbhud.core.model import CarState, CarStatus
from kerbhud.core.racefreeze import RaceEndFreeze


def car(idx, pos, pct=0.5, laps=10, status=CarStatus.RUNNING, cls="GT3", me=False):
    return CarState(idx=idx, position=pos, class_position=pos, lap_dist_pct=pct, laps_completed=laps, status=status,
                    class_name=cls, driver_name=f"P{idx}", is_player=me)


class RaceEndFreezeTest(unittest.TestCase):
    def test_before_the_end_nothing_changes(self):
        f = RaceEndFreeze()
        cars = [car(1, 1), car(2, 2)]
        self.assertEqual([c.idx for c in f.apply(cars, False)], [1, 2])

    def test_leaving_cars_keep_their_place_after_the_flag(self):
        f = RaceEndFreeze()
        f.apply([car(1, 1), car(2, 2), car(3, 3), car(4, 4)], False)
        # bandeirada: o 2º some da lista (desconectou) e o 3º sai do mundo
        after = f.apply([car(1, 1, pct=0.2), car(3, 3, pct=-1, status=CarStatus.OUT, ), car(4, 4)], True)
        pos = {c.idx: c.position for c in after}
        self.assertEqual(pos, {1: 1, 2: 2, 3: 3, 4: 4})  # ninguém sobe de posição
        self.assertEqual(next(c for c in after if c.idx == 2).status, CarStatus.FINISHED)
        self.assertEqual(next(c for c in after if c.idx == 3).status, CarStatus.FINISHED)
        self.assertFalse(next(c for c in after if c.idx == 2).in_session)  # apagado (60%), no mesmo lugar

    def test_still_running_cars_keep_updating(self):
        f = RaceEndFreeze()
        f.apply([car(1, 1), car(2, 2)], False)
        after = f.apply([car(1, 1, pct=0.9), car(2, 2, pct=0.7)], True)
        self.assertEqual({c.idx: c.lap_dist_pct for c in after}, {1: 0.9, 2: 0.7})

    def test_classes_are_renumbered_without_gaps(self):
        f = RaceEndFreeze()
        f.apply([car(1, 1, cls="A"), car(2, 2, cls="B"), car(3, 3, cls="A")], False)
        after = f.apply([car(1, 1, cls="A"), car(3, 3, cls="A")], True)
        byi = {c.idx: (c.position, c.class_position) for c in after}
        self.assertEqual(byi, {1: (1, 1), 2: (2, 1), 3: (3, 2)})

    def test_new_session_forgets_everything(self):
        f = RaceEndFreeze()
        f.apply([car(1, 1), car(2, 2)], False)
        f.reset()
        self.assertEqual([c.idx for c in f.apply([car(1, 1)], True)], [1])

    def test_cars_out_before_the_flag_are_not_resurrected(self):
        f = RaceEndFreeze()
        f.apply([car(1, 1), car(2, 2, status=CarStatus.OUT, pct=-1)], False)  # já tinha abandonado
        after = f.apply([car(1, 1), car(2, 2, status=CarStatus.OUT, pct=-1)], True)
        self.assertEqual(next(c for c in after if c.idx == 2).status, CarStatus.OUT)


if __name__ == "__main__":
    unittest.main()
