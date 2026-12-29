"""Public synthetic tests for the private R5 source audits."""
import unittest

from tools.audit.r5_sources import census
from tools.audit.r5_sources_transit import validate
from tools.inventory.rom import Invalid


def slot(room, index, cls, x, when):
    return dict(room=room, slot=index, cls=cls, at=[x, 30], when=when, role="field")


class CensusTests(unittest.TestCase):
    def test_conditional_does_not_erase_repeated_or_colocated(self):
        rows = [
            slot(11, 0, 1, 10, {"always": True}),
            slot(11, 1, 1, 10, {"flag_set": 5}),
            slot(11, 2, 1, 12, {"flag_clear": 5}),
            slot(12, 0, 1, 10, {"never": True}),
            slot(11, 3, 2, 10, {"script": "sample"}),
        ]
        definitions = {i: {} for i in (1, 2, 3, 4)}
        result = census(definitions, rows, extra={3})
        self.assertEqual(result["placements"], 5)
        self.assertEqual(result["room_classes"], 3)
        self.assertEqual(result["repeated_groups"], 1)
        self.assertEqual(result["repeated_members"], 3)
        self.assertEqual(result["colocated_groups"], 1)
        self.assertEqual(result["colocated_members"], 2)
        self.assertEqual(result["unplaced"], [4])
        self.assertEqual(result["entry"]["flag_clear"], 1)
        self.assertEqual(result["entry"]["never"], 1)
        self.assertEqual(definitions[1]["placements"], 4)
        self.assertEqual([r["same_class"] for r in rows], [3, 3, 3, 1, 1])

    def test_rejects_unknown_class_predicate_and_reused_slot(self):
        for cls, index, when in ((2, 1, {"always": True}), (1, 1, {"maybe": 8}),
                                 (1, 1, {"flag_set": 0, "always": True}), (1, 0, {"never": True})):
            with self.subTest(cls=cls, index=index, when=when):
                with self.assertRaises(Invalid):
                    census({1: {}}, [slot(11, 0, 1, 4, {"always": True}),
                                     slot(11, index, cls, 6, when)])


class TransitTests(unittest.TestCase):
    def setUp(self):
        self.frames = [
            dict(frame=2500 + i, area=297 if i < 1194 else 298, leader=1, hp=10,
                 xp=20, flag146=i >= 514, sequence=0, watchers=[], enemies=[],
                 xy=[336, 88], scroll=[152, 56]) for i in range(1420)]
        self.frames[200].update(watchers=[[200, 152], [224, 176]], enemies=[[292, 176, 3550]])
        self.frames[339]["enemies"] = [[384, 230, 3550]]
        self.frames[668]["scroll"] = [223, 8]
        self.frames[998]["xy"] = [434, 186]
        self.frames[1180].update(xy=[696, 448], scroll=[424, 352])
        self.frames[1255]["xy"] = [-32, 128]
        self.frames[1419].update(xy=[160, 304], enemies=[[288, 232, 3550]])

    def test_expected_samples(self):
        validate(self.frames)

    def test_regressions(self):
        for i, k, wrong in ((30, "leader", 0), (801, "hp", 9), (1401, "xp", 30),
                            (845, "enemies", [[0, 0, 1]]), (668, "scroll", [0, 8]),
                            (514, "flag146", False), (1193, "area", 298), (89, "frame", 0)):
            with self.subTest(frame=i, field=k):
                rows = self.frames.copy()
                rows[i] = {**rows[i], k: wrong}
                with self.assertRaises(Invalid):
                    validate(rows)


if __name__ == "__main__":
    unittest.main()
