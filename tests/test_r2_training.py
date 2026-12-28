"""R2 training projections on synthetic inputs, without a mounted game."""
import unittest

from tools.audit import r2_training as training
from tools.inventory.rom import Invalid


class Training(unittest.TestCase):
    def test_curve_join_and_obsolete_tables(self):
        stock = [dict(level=i, total_xp=(i-50)*1000) for i in range(50, 201)]
        xp = training.thresholds(stock)
        self.assertEqual([xp[n] for n in (1, 55, 60, 61, 200)], [0, 14850, 17700, 18700, 157700])
        stock[-1]["total_xp"] = 0
        with self.assertRaises(Invalid):
            training.thresholds(stock)

    def test_ceiling_counts_not_floor(self):
        self.assertEqual(training.costs(912, 303, 304), dict(reference_kills=3, last_level_kills=1))
        self.assertEqual(training.costs(0, 305, 304), dict(reference_kills=0, last_level_kills=2))
        with self.assertRaises(Invalid):
            training.costs(7, 7, 0)

    def test_wall_splits_floor_before_enemy_search(self):
        tiles = bytearray(65536)
        for i in range(6):
            tiles[256*i:256*i+3] = b"\x01"*3
        self.assertEqual(training.components(tiles)[0][0], training.components(tiles)[0][1280])
        training.close_wall(tiles, (0, 16, 24, 24))
        self.assertNotEqual(training.components(tiles)[0][0], training.components(tiles)[0][1280])

    def test_returns_require_a_directed_path_without_other_sites(self):
        a, b, c = ("a", 1), ("b", 1), ("c", 1)
        graph = {a: [b], b: [c], c: [a]}
        self.assertEqual(training.roundtrips(graph, a, set())[b], ([a, b], [b, c, a]))
        self.assertNotIn(b, training.roundtrips(graph, a, {"c"}))
        self.assertNotIn(b, training.roundtrips({a: [b]}, a, set()))

    def test_exclusions_and_tier_separation(self):
        obj = {"list": {"list": 1}, "condition": {"always": True}, "on_defeat": None}
        foe = {"exp": 20, "boss": None}
        self.assertEqual(training.eligible(obj, foe), "always")
        tag = training.eligible(dict(obj, condition={"flag_clear": 18}), foe)
        self.assertEqual(tag, "flag_clear 18")
        self.assertFalse(training.compatible(tag, [18]))
        self.assertFalse(training.compatible("flag_set 19", [-19]))
        self.assertTrue(training.compatible(tag, [19]))
        for condition in ({"never": True}, {"script": "other"}, {"flag_set": 0}):
            self.assertIsNone(training.eligible(dict(obj, condition=condition), foe))
        for other in (dict(foe, boss="boss"), dict(foe, exp=0)):
            self.assertIsNone(training.eligible(obj, other))
        self.assertIsNone(training.eligible(dict(obj, on_defeat="event"), foe))

    def test_unknown_predicates_cannot_promote_pre_chapter_foes(self):
        cond = {"script": "gate"}

        def code(op):
            return "fn main() { return int(not_flag(7) != 0 " + op + " get_flag(8) != 0); }"

        self.assertEqual(training.requirements(cond, lambda _: code("&&")), [-7, 8])
        with self.assertRaises(Invalid):
            training.requirements(cond, lambda _: code("||"))

    def test_ground_after_flight_is_jump_target(self):
        edge = {"to": "1-2", "variant": 0, "dest": [24, -8]}
        source = "warp(1, 2, 0, 24, -8); jump_to(0, 24, 64, 25);"
        self.assertEqual(training.landing_pad(source, edge), (24, 64))
        for invalid in (source + source, source.split(" jump_to")[0], source.replace("-8", "0")):
            with self.assertRaises(Invalid):
                training.landing_pad(invalid, edge)


if __name__ == "__main__":
    unittest.main()
