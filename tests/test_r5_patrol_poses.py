"""Exercise the field pose evidence checks without loading game data."""
import unittest

from r5_patrol_poses import coverage, draws, frames


def animation(raw, frame):
    return {"raw_index": raw, "directions": {"down": [{"frame": frame}]}}


class PatrolPoses(unittest.TestCase):
    def test_only_passive_walk_attack_and_guard_can_be_absent(self):
        patrol = {(1090, 1), (1298, 8)}
        island = {(1208, 1), (1208, 2)}
        required = patrol | island | {(1090, 8)}
        self.assertEqual(coverage(required, patrol, patrol | island), {(1090, 8)})
        for missing in patrol:
            with self.assertRaises(RuntimeError):
                coverage(required, patrol, island | (patrol - {missing}))
        with self.assertRaises(RuntimeError):
            coverage(required, patrol | island, set())
        with self.assertRaises(RuntimeError):
            coverage(required, set(), island)

    def test_both_passive_wildlife_need_a_surviving_hit(self):
        sheets = (1090, 1097)
        required = {(s, raw) for s in sheets for raw in (1, 2, 5, 8, 10)}
        visible = {(s, raw) for s in sheets for raw in (1, 10)} | {(1208, 1), (1208, 2)}
        missing = coverage(required, set(), visible)
        self.assertEqual(missing, {(s, raw) for s in sheets for raw in (2, 5, 8)})
        for sheet in sheets:
            with self.subTest(sheet=sheet), self.assertRaises(RuntimeError):
                coverage(required, set(), visible - {(sheet, 10)})

    def test_two_actions_cannot_claim_the_same_frame(self):
        actions = {"idle": animation(1, 2), "walk": animation(2, 3)}
        sheets = {"1298": {"style": "patrol", "animations": actions}}
        self.assertEqual(frames(sheets), {(1298, 2): 1, (1298, 3): 2})
        actions["walk"] = animation(2, 2)
        with self.assertRaises(RuntimeError):
            frames(sheets)

    def test_require_activated_type_and_unique_draw_on_completed_branch(self):
        log = ("R5 encounterII 38 2 5110\n"
               "R5 patrol pose 1298 1 2 5110 0 20\n"
               "test third_test::play_third ... ok\n"
               "test result: ok. 1 passed")
        table, sites = {(1298, 2): 1}, {5110: 1298}
        self.assertEqual(draws(log, table, sites), ({(1298, 1)}, set()))
        for change in [("R5 encounterII", "Skipped"), ("1298 1", "1298 2"),
                       ("5110 0", "5111 0"), ("0 20", "39 20"), ("0 20", "0 360"),
                       ("1 passed", "0 passed"), ("\ntest third", "\nR5 patrol pose 1298 1 2 5110 0 20\ntest third")]:
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                draws(log.replace(*change), table, sites)

    def test_positive_pixels_must_follow_a_live_draw(self):
        log = ("R5 encounterI 2 11 1652\n"
               "R5 patrol pose 1090 1 0 1652 1 2\n"
               "R5 patrol pixels 1090 1 0 1652 1 3 420\n"
               "test third_test::play_third ... ok\n"
               "test result: ok. 1 passed")
        table, sites = {(1090, 0): 1}, {1652: 1090}
        self.assertEqual(draws(log, table, sites), ({(1090, 1)}, {(1090, 1)}))
        for change in [("420", "0"), ("420", "38401"), ("patrol pose", "skipped"),
                       ("R5 patrol pixels", "R5 encounterI 2 12 1653\nR5 patrol pixels"),
                       ("420", "420\nR5 patrol pixels 1090 1 0 1652 1 3 420")]:
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                draws(log.replace(*change), table, sites)
