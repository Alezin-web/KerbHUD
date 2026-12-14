"""Etiquetas por piloto no Standings (core/tags.py): FIN, bandeira preta, cronômetro roxo/verde e tempo no pit."""
import unittest

from kerbhud.core.model import CarState, CarStatus, SessionState, Snapshot
from kerbhud.core.standings import build_standings, get_standings_options
from kerbhud.core.tags import (TAG_GUTTER, PitTimer, TagOpts, enter_motion, get_tag_options, pop_scale, session_best,
                               tags_for)


def snap_of(cars, t=100.0, session="Race"):
    return Snapshot(connected=True, session=SessionState(session_type=session, track_name="X"), cars=cars,
                    player_idx=cars[0].idx, timestamp=t)


class TagOptionsTests(unittest.TestCase):
    def test_defaults_and_sanitising(self):
        self.assertEqual(get_tag_options({}), TagOpts())
        o = get_tag_options({"tag_finish": False, "tag_pit": "lixo", "tag_purple": False})
        self.assertFalse(o.finish)
        self.assertFalse(o.purple)
        self.assertEqual(o.pit, "both")

    def test_tags_are_off_by_default_and_reserve_a_gutter_only_when_on(self):
        from kerbhud.core.standings import standings_design_size
        self.assertFalse(get_standings_options({}).tags.show)
        self.assertTrue(get_standings_options({"tag_show": True}).tags.show)
        off = standings_design_size({})[0]
        on = standings_design_size({"tag_show": True})[0]
        self.assertAlmostEqual(on - off, TAG_GUTTER)  # a janela ganha só a faixa das etiquetas (não há coluna)

    def test_tag_size_option_scales_the_gutter(self):
        from kerbhud.core.tags import TAG_SIZES, gutter_units
        self.assertEqual(get_tag_options({"tag_size": "lixo"}).size, "S")
        self.assertAlmostEqual(gutter_units(get_tag_options({"tag_show": True, "tag_size": "L"})), TAG_GUTTER * TAG_SIZES["L"])
        self.assertEqual(gutter_units(get_tag_options({"tag_size": "L"})), 0.0)

    def test_motion_helpers(self):
        dx0, a0 = enter_motion(0.0)
        dx1, a1 = enter_motion(1.0)
        self.assertLess(dx0, -30.0)
        self.assertEqual((dx1, a1), (0.0, 1.0))
        self.assertEqual((a0, pop_scale(0.0), pop_scale(1.0)), (0.0, 1.0, 1.0))
        self.assertGreater(pop_scale(0.25), 1.2)


class PitTimerTests(unittest.TestCase):
    def test_counts_time_in_pit_and_remembers_last_stop(self):
        timer = PitTimer()
        car = CarState(idx=1, laps_completed=5, status=CarStatus.RUNNING)
        timer.update(snap_of([car], 100.0))
        self.assertIsNone(timer.live(1, 100.0))
        car.status = CarStatus.PITS
        timer.update(snap_of([car], 110.0))
        self.assertAlmostEqual(timer.live(1, 117.0), 7.0)
        car.status = CarStatus.RUNNING
        timer.update(snap_of([car], 142.0))
        self.assertIsNone(timer.live(1, 143.0))
        lap, secs = timer.last(1)
        self.assertEqual(lap, 6)
        self.assertAlmostEqual(secs, 32.0)

    def test_resets_when_the_session_changes(self):
        timer = PitTimer()
        car = CarState(idx=1, status=CarStatus.PITS)
        timer.update(snap_of([car], 10.0))
        car.status = CarStatus.RUNNING
        timer.update(snap_of([car], 40.0))
        self.assertIsNotNone(timer.last(1))
        timer.update(snap_of([car], 50.0, session="Qualify"))
        self.assertIsNone(timer.last(1))


class TagsForTests(unittest.TestCase):
    def test_finish_black_and_watches(self):
        fast = CarState(idx=1, best_lap=90.0)
        slow = CarState(idx=2, best_lap=95.0)
        best = session_best(snap_of([fast, slow]))
        self.assertEqual(best, 90.0)
        o = TagOpts()
        self.assertEqual([t.kind for t in tags_for(fast, "FIN", "", best, None, o, 0.0)], ["finish", "purple"])
        self.assertEqual([t.kind for t in tags_for(slow, "DSQ", "pb", best, None, o, 0.0)], ["black", "green"])
        self.assertEqual(tags_for(slow, "", "", best, None, o, 0.0), ())

    def test_each_tag_can_be_switched_off(self):
        fast = CarState(idx=1, best_lap=90.0)
        o = TagOpts(finish=False, black=False, purple=False, green=False, pit="off")
        self.assertEqual(tags_for(fast, "FIN", "pb", 90.0, PitTimer(), o, 0.0), ())

    def test_pit_modes(self):
        timer = PitTimer()
        car = CarState(idx=1, laps_completed=2, status=CarStatus.PITS)
        timer.update(snap_of([car], 0.0))
        live = tags_for(car, "PIT", "", None, timer, TagOpts(), 12.0)
        self.assertEqual([(t.kind, t.text) for t in live], [("pit_live", "12s")])
        self.assertEqual(tags_for(car, "PIT", "", None, timer, TagOpts(pit="last"), 12.0), ())
        car.status = CarStatus.RUNNING
        timer.update(snap_of([car], 30.0))
        after = tags_for(car, "", "", None, timer, TagOpts(), 31.0)
        self.assertEqual([(t.kind, t.text) for t in after], [("pit_last", "L3 30s")])
        self.assertEqual(tags_for(car, "", "", None, timer, TagOpts(pit="live"), 31.0), ())

    def test_build_standings_fills_tags_only_when_the_column_is_on(self):
        cars = [CarState(idx=1, driver_name="A", position=1, class_position=1, best_lap=90.0, status=CarStatus.FINISHED)]
        off = build_standings(snap_of(cars), get_standings_options({}))
        self.assertEqual(off.rows[0].tags, ())
        on = build_standings(snap_of(cars), get_standings_options({"tag_show": True}))
        self.assertEqual([t.kind for t in on.rows[0].tags], ["finish", "purple"])


if __name__ == "__main__":
    unittest.main()
