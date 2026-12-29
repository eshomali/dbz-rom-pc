import unittest

from tests import source_cast_two as source
from tools.audit import r3, r3_runtime
from tools.inventory.rom import Invalid


class RuntimeChecks(unittest.TestCase):
    def test_thresholds(self):
        for op, minimum in [(13, 29), (14, 30)]:
            program = [(2, 11), (0, 2), (11, None), (0, 2), (2, 22),
                       (0, minimum), (op, None), (4, None), (17, None)]
            for slot, lvl, active in ((2, 29, False), (1, 50, False), (2, 30, True), (2, 31, True)):
                self.assertEqual(source.evaluate(program, {}, slot, lvl, ()), active)

    def test_opposing_flags_and_items(self):
        program = [(0, 36), (2, 21), (0, 67), (2, 19), (4, None),
                   (0, 68), (2, 20), (4, None), (17, None)]
        possibilities = list(source.scenarios(program))
        self.assertEqual(len(possibilities), 2)
        self.assertEqual({source.evaluate(program, dict(flags), slot, level, items)
                          for flags, slot, level, items in possibilities}, {False, True})
        self.assertFalse(source.evaluate(program, {67: 1, 68: 1}, 3, 6, (36,)))
        self.assertTrue(source.evaluate(program, {67: 1}, 3, 6, (36,)))
        with self.assertRaises(ValueError):
            source.evaluate([(2, 99)], {}, 3, 6, ())

    def test_distinguish_overlapping_controls(self):
        class Image:
            @staticmethod
            def word(at):
                return 100 + at
        first = dict(kind="conditional", role="sequence", rect=(8, 2, 16, 12), at_source=12)
        self.assertNotEqual(source.expected(Image, first), source.expected(Image, dict(first, at_source=24)))

    def test_returns_require_actor_lock_and_every_order(self):
        steps = {"i.test": {"room": 3}, "i.raditz": {"room": 9}, "ii.depart": {}}
        observed = {"i.test": {"full": {"actors": [0, 14]}}}
        trials = [f"R3 delivery {k} {v} orders, partial saves and duplicate rejection"
                  for k, v in r3.ORDERS.items()]
        trials += ["R3 return i.raditz 9 locked", "R3 return i.test 3 sheet 14"]
        self.assertTrue(r3.returns(trials, steps, observed)["i.raditz"]["locked"])
        for bad in (trials[1:], trials[:-1], trials + trials[-1:],
                    trials[:-2] + ["R3 return i.raditz 9 sheet 0", trials[-1]],
                    trials[:-1] + ["R3 return i.test 3 sheet 15"]):
            with self.assertRaises(Invalid):
                r3.returns(bad, steps, observed)

    def test_partial_matrix_fails(self):
        with self.assertRaises(Invalid):
            source.compare(None, [], [])
        with self.assertRaises(Invalid):
            r3_runtime._second({"runs": []}, {})
        with self.assertRaises(Invalid):
            r3_runtime._first({"runs": {}}, {}, {})

    def test_reject_partial_story_evidence(self):
        with self.assertRaises(Invalid):
            r3_runtime._quests({"runs": {}}, {})
        with self.assertRaises(Invalid):
            r3_runtime._optional({"staged": True, "runs": {"egg": []}})
        with self.assertRaises(Invalid):
            r3_runtime._controls({"scenes": []}, {})

    def test_cargo_route_cannot_skip_a_crossing_or_grant_an_early_reward(self):
        rows = []

        def add(area, flags, control):
            rows.append(dict(frame=len(rows) * 400, area=area, hp=85, leader=0, control=control,
                             flags=sorted(flags)))

        installed = [0, 1, 113]
        add(252, installed, 1)
        for i in range(3):
            for area in [252, 246, 246, 253]:
                add(area, installed + [114 + i], 0)
            installed += [117 + i]
            if i == 2:
                installed += [93]
            for area in ([253, 253, 246, 252] if i < 2 else [253, 253]):
                add(area, installed, 1)
        rows[-1]["frame"] = 9136
        report = dict(mode="single-staged-landing", rows=rows, controller_frames=9136)
        self.assertEqual(r3_runtime._carry(report), 9136)
        for index, change in [(7, dict(area=252)), (6, dict(flags=[0, 1, 93, 113, 117])),
                              (10, dict(frame=1)), (17, dict(hp=84)), (18, dict(control=1))]:
            edited = list(rows)
            edited[index] = dict(edited[index], **change)
            with self.assertRaises(Invalid):
                r3_runtime._carry(dict(report, rows=edited))
