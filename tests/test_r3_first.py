"""Legacy I source/Windows joins using tiny synthetic records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.audit import r3_dialogue as dialogue, r3_first as first
from tools.inventory.rom import Invalid


def line(who, nxt, *pages):
    return dict(speaker=who, next=nxt, pages=list(pages))


class LegacyOneDialogue(unittest.TestCase):
    def setUp(self):
        self.group = [line(4, 1, "A", "B"), line(2, 2, "C"), line(255, 3),
                      line(4, 4, "D"), line(255, 3), line(4, 6, "D"), line(255, 5)]

    def test_branch_stops_before_repeat(self):
        self.assertEqual(first.branch(self.group, 0),
                         dict(start=0, boundary=2, resume=3, speakers=[4, 2], pages=3))
        report = first.conversation(self.group, {0: ["NPC"]}, {}, {5: ["consumer"]})
        self.assertEqual(report["direct"], [0, 1, 2])
        self.assertEqual(report["indirect"], [3, 4])
        self.assertEqual(report["untraced"], [5, 6])
        self.assertEqual(report["starts"][1]["callers"], [])

    def test_selector_writes_do_not_count_as_opening_dialogue(self):
        report = first.conversation(self.group, {}, {3: ["write"]}, {})
        self.assertEqual(report["direct"], [])
        self.assertEqual(report["indirect"], [3, 4])
        self.assertEqual(report["untraced"], [0, 1, 2, 5, 6])

    def test_cycles_and_dangling_branches_fail(self):
        for rows in [[line(1, 0, "x")], [line(1, 1, "x")], [line(255, 2)], [line(1, 1), line(255, 0)]]:
            with self.subTest(rows=rows), self.assertRaises(Invalid):
                first.branch(rows, 0)

    def test_scene_actor_is_candidate_only(self):
        reports = [first.conversation(self.group, {5: ["direct"]}, {}, {})]
        scenes = [dict(id="test", events=[dict(kind="spawn-and-focus", group=0, index=3)])]
        first.pending([self.group], reports, scenes)
        self.assertEqual(reports[0]["untraced"], list(range(5)))
        self.assertEqual(reports[0]["review"]["scene_candidates"], ["test.op03"])
        self.assertEqual(reports[0]["review"]["possible_if_global_zero"], list(range(5)))
        self.assertEqual(reports[0]["review"]["same_lines"], [3])

    def test_resolution_requires_spoken_caller_and_preserves_order(self):
        refs = {"quest": [(0, 5)], "scene": [(0, 3), (0, 0)]}
        self.assertEqual(dialogue.resolve(refs, [self.group], "scene quest"), [(0, 3), (0, 0), (0, 5)])
        for pairs in [[], [(0, 2)], [(0, 7)], [(3, 0)], [(-1, 0)]]:
            with self.subTest(pairs=pairs), self.assertRaises(Invalid):
                dialogue.resolve({"call": pairs}, [self.group], "call")

    def test_changed_file_is_never_overwritten(self):
        with TemporaryDirectory() as directory:
            file = Path(directory) / "test.json"
            dialogue.save(file, b"first", False)
            self.assertFalse(file.exists())
            dialogue.save(file, b"first", True)
            dialogue.save(file, b"first", True)
            with self.assertRaises(Invalid):
                dialogue.save(file, b"second", True)
            self.assertEqual(file.read_bytes(), b"first")
        with self.assertRaises(Invalid):
            dialogue.validate(b"[]")


class LegacyOneProgress(unittest.TestCase):
    def test_item_possession_is_not_delivery(self):
        links = [dict(step="door", sources=["pickup", "door"])]
        plays = {"Full": {"door": dict(order=3), "pickup": dict(order=1)}}
        merged, = first.dependencies(links, plays)
        self.assertTrue(merged["receipts"]["Full"]["merged"])
        self.assertEqual(merged["receipts"]["Full"]["parent"], "door")
        links[0]["sources"].append("handoff")
        with self.assertRaises(Invalid):
            first.dependencies(links, plays)
        plays["Full"]["handoff"] = dict(order=4)
        with self.assertRaises(Invalid):
            first.dependencies(links, plays)

    def test_actor_presence_and_trigger_are_distinct(self):
        area = dict(actors=[dict(at=[1, 1], sprite=2, condition=1, flag=0, kind=1, conversation=3, entry=4),
                            dict(at=[1, 1], sprite=2, condition=2, flag=0, kind=2)])
        quests = [dict(tasks=[dict(id="trigger", kind="after_talk", room=0, conversation=3, entry=4)],
                       actions=[dict(id="change", kind="change_actor", args=[0, 2, 4])])]
        keys = [("npc", "a00.actor000", "", "", "a"), ("enemy", "a00.actor001", "", "", "")]
        before, after = first._actors([area], [3], quests, keys)
        self.assertEqual((before["visibility"], after["visibility"]), ("before", "after"))
        self.assertEqual(before["tasks"], ["trigger"])
        self.assertEqual(after["tasks"], [])
        self.assertEqual(after["changes"], ["change"])
        self.assertIsNone(after["initial"])

    def test_windows_receipts_must_match_progress_and_resume(self):
        goal = dict(id="i.demo", after="", room=4, icon=7)
        lines = ["R3 resume i.demo before after"]
        for route in ("full", "direct"):
            receipt = dict(id="i.demo", route=route, room=4, icon=7,
                           before=dict(completed=[], active=["i.demo"], goku_xp=4),
                           after=dict(completed=["i.demo"], active=[], goku_xp=9))
            lines += ["Progress i.demo in 0 0 [4]", "Progress i.demo out 0 3 [9]",
                      "R3 step " + json.dumps(receipt)]
        result = first.ledger_routes(lines, [goal])
        self.assertEqual(result["Main"]["i.demo"], dict(order=1, xp=5, cash=3, route="Main"))
        for broken in [lines[1:], lines + [lines[-1]], [v.replace("[9]", "[10]") for v in lines],
                       [v.replace('"room": 4', '"room": 0') for v in lines]]:
            with self.subTest(lines=broken), self.assertRaises(Invalid):
                first.ledger_routes(broken, [goal])

    def test_escape_gets_no_fight_xp_and_must_train(self):
        def at(xp, skip):
            return dict(completed=["i.princess"], goku_xp=xp, events=["i.palace.escape"] if skip else [])

        full = {"i.princess": dict(before=at(100, False), after=at(150, False)),
                "i.fruit": dict(before=at(150, False), after=at(180, False))}
        escape = {key: dict(before=at(100, True), after=at(100, True))
                  for key in ("i.spirit.east", "i.spirit.south", "i.spirit.west", "i.spirit.guide", "i.fruit")}
        with self.assertRaises(Invalid):
            first.validate_escape(full, escape)
        escape["i.fruit"]["after"] = at(180, True)
        first.validate_escape(full, escape)
        escape["i.spirit.east"]["before"] = at(150, True)
        with self.assertRaises(Invalid):
            first.validate_escape(full, escape)

    def test_early_windows_are_exact_and_complete(self):
        lines = [f"R3 early {key} visits {count}" for key, count in first.EARLY.items()]
        self.assertEqual(first.runtime(lines, {}, {})["early"], first.EARLY)
        for bad in [lines[1:], lines+[lines[1]], [lines[0].replace("0", "1"), *lines[1:]],
                    ["R3 actors full i.demo 0 1"]]:
            with self.subTest(log=bad), self.assertRaises(Invalid):
                first.runtime(bad, {}, {})

    def test_standalone_windows_trace_cannot_supply_a_campaign_marker(self):
        solo = "test legacy_test::play_legacy_one ... ok"
        campaign = "test legacy_test::play_legacy_two ... ok"
        prefix = ["test legacy_test::play_legacy_one ... ignored, local packs", "Progress i.demo", solo]
        self.assertEqual(first.campaign_lines(prefix + [campaign]), [campaign])
        self.assertEqual(first.campaign_lines([campaign]), [campaign])
        for bad in [[campaign, solo], [solo, solo], [solo, "test result: FAILED."]]:
            with self.assertRaises(Invalid):
                first.campaign_lines(bad)

    def test_missing_runtime_is_not_credit(self):
        result = first.runtime([], {"i.first": (3, 4, 5)}, {("i.first", "approach"): 3})
        self.assertFalse(any(result.values()))

    def test_runtime_checks_every_value_and_duplicate(self):
        visits = {"i.one": (3, 2, 5), "i.two": (4, 1, 0)}
        phases = {("i.obj", "approach"): 4, ("i.obj", "complete"): 6}
        log = ["R3 meeting i.one room 3 pages 2 xp 5 saved once",
               "R3 meeting i.two room 4 pages 1 xp 0 saved once",
               "R3 dialogue i.obj approach pages 4",
               "R3 dialogue i.obj complete pages 6",
               "R3 escape i.princess xp 0 saved"]
        result = first.runtime(log, visits, phases)
        self.assertEqual((len(result["meetings"]), len(result["dialogue"]), result["escapes"]), (2, 2, 1))
        for bad in [log[1:], log[:2]+log[3:], log+[log[1]], log+[log[2]], log+[log[4]],
                    [log[0].replace("room 3", "room 4"), *log[1:]],
                    [log[0].replace("xp 5", "xp 0"), *log[1:]],
                    [*log[:3], log[3].replace("pages 6", "pages 2")],
                    [log[-1].replace("xp 0", "xp 50")], ["R3 flare i.restore usable true"]]:
            with self.subTest(log=bad), self.assertRaises(Invalid):
                first.runtime(bad, visits, phases)


if __name__ == "__main__":
    unittest.main()
