"""Synthetic reconciliation cases. No ROM, campaign pack or saved game required."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.audit import story_review as review
from tools.inventory.rom import Invalid


def synthetic_story():
    # Exercise the same story.records iterator as the offline report. Keep
    # just the prompts and a non-prompt control for each type of route.
    first = dict(steps=[], quests=[], conversations=[], scenes=[], dependencies=[],
                 unknowns=dict(actor_mismatches=[]))
    second = dict(steps=[], journal=[], games={}, bonus={}, balls=[])
    for i, (key, (area, after, _)) in enumerate(review.STEPS.items()):
        record = dict(id=key, after=after, order=i, label="example", location="sample",
                      path="main", links=[], fight_target=1 if key in ("ii.duel", "ii.perfect", "ii.juniors") else 0)
        if key.startswith("i."):
            first["steps"].append(dict(record, room=area, path="example", classification="adaptation"))
        else:
            second["steps"].append(dict(record, area=area, classification="outside_journal"))
    for game in first, second:
        game["steps"].append(dict(id="example", order=0, label="sample", location="sample",
                                  path="main", links=[], classification="matched"))
    for key in review.QUESTS:
        first["quests"].append(dict(id=key, steps=[], prerequisites=[],
                                    tasks=[dict(id="sample", room=1, kind="synthetic")],
                                    actions=[dict(id="test", kind="example")]))
    for key, (target, _) in review.DEPENDENCIES.items():
        quest, requires = key.split("/")
        kind = "outside-predecessor-chain" if quest == "q21" else "same-confirmation"
        sources = ["test.delivery"] if quest == "q21" else [target]
        first["dependencies"].append(dict(quest=quest, requires=requires, step=target, sources=sources,
                                          classification=kind))
    for i, key in enumerate(review.DIALOGUE):
        first["conversations"].append(dict(id=key, entries=10, calls=[], untraced=list(range(7 if i == 0 else 6))))
    for key in review.SCENES:
        first["scenes"].append(dict(id=key, calls=[], operations=1, unclassified_operations=1, quests=[]))
    for n in review.JOURNAL:
        a, b = {37: ({"item_count": 1}, {"flag": 206}), 38: ({"flag": 298}, {"flag": 211}),
                42: ({"flag": 219}, {"flag": 134})}.get(n, ({"flag": 0}, {"flag": 1}))
        second["journal"].append(dict(id=f"journal.{n:02}", index=n, category="sample", links=[],
                                      topic="test", condition_a=a, condition_b=b))
    return dict(schema=2, legacy1=first, legacy2=second, summary=dict(exceptions=review.EXPECTED.copy()))


def synthetic_optional(data):
    awards = [dict(flag=i) for i in range(218, 243)]
    awards[0]["trade"] = dict(obtained=33)
    awards[1]["trade"] = dict(request_flag=134, obtained=56, item=44)
    return dict(
        journal=deepcopy([r for r in data["legacy2"]["journal"] if r["index"] in (37, 38)]),
        capsules=dict(start_flag=206, item=17, capacity=25, reward_item=1, awards=awards),
        namekians=dict(start_flag=211, complete_flag=298, rescues=[dict(flag=i) for i in range(291, 298)],
                       ship=dict(area=169, requires_clear=300, sets=[299, 300])),
        sparring=[dict(enemy=n, sets=i) for i, n in enumerate((106, 64, 98), 212)],
        cooler=dict(area=172, enemy=29, sets=301, xp=600000),
        guided=dict(matching_anchors=[1, 33, 56, 134, 206, 211, *range(218, 243), *range(291, 299),
                                      302, 303, 305, 306],
                    adapted_anchors=[196, 212, 213, 214, 400, 401, 402, 403, 404]),
    )


class StoryReviewTest(unittest.TestCase):
    def setUp(self):
        self.data = synthetic_story()
        self.extra = synthetic_optional(self.data)

    def test_each_prompt_has_a_unique_trace_and_an_existing_reference(self):
        before = deepcopy((self.data, self.extra))
        result = review.reconcile(self.data, self.extra)
        self.assertEqual(before, (self.data, self.extra))
        self.assertEqual(result["summary"], dict(
            total=91, untraced_entries=127, optional_checked=True, measured_cases=0,
            by_kind=dict(Step=38, Quest=6, Prerequisite=11, Conversation=21, Scene=2, Journal=13),
            by_classification={"playable": 41, "unresolved": 47, "intentionally adapted": 3}))
        rows = result["rows"]
        self.assertEqual(len({r["id"] for r in rows}), 91)
        self.assertEqual(len({r["trace"] for r in rows}), 91)
        for row in rows:
            with self.subTest(key=row["id"]):
                self.assertTrue(row["trace"] and row["evidence"])
                self.assertTrue((review.ROOT / row["reference"]).is_file())
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_optional_links_require_matching_evidence(self):
        standalone = review.reconcile(self.data)
        self.assertFalse(standalone["summary"]["optional_checked"])
        self.assertEqual(standalone["summary"]["by_classification"], {"playable": 41, "unresolved": 50})
        self.assertFalse(any(link.startswith("optional.") for r in standalone["rows"] for link in r["links"]))
        rows = {r["id"]: r for r in review.reconcile(self.data, self.extra)["rows"]}
        self.assertIn("optional.219", rows["journal.37"]["links"])
        self.assertIn("optional.219", rows["journal.42"]["links"])
        self.assertIn("optional.298", rows["journal.38"]["links"])
        self.assertIn("optional.298", rows["ii.ship"]["links"])
        self.assertEqual(rows["journal.39"]["classification"], "unresolved")
        self.assertEqual(rows["journal.29"]["classification"], "unresolved")
        self.assertEqual(rows["q21/q16"]["classification"], "playable")
        self.assertEqual(rows["q11/q08"]["classification"], "unresolved")
        self.assertIn("600,000", rows["ii.cooler"]["evidence"])

    def test_missing_new_or_duplicate_prompts_fail_even_with_unchanged_totals(self):
        for change in ("missing", "duplicate", "unknown", "changed"):
            data = deepcopy(self.data)
            steps = data["legacy2"]["steps"]
            if change == "missing":
                steps.pop(0)
            elif change == "duplicate":
                steps[1] = steps[0]
            elif change == "unknown":
                steps[0]["id"] = "ii.placeholder"
            else:
                steps[0]["after"] = "ii.spar"
            with self.subTest(change=change), self.assertRaises(Invalid):
                review.reconcile(data, self.extra)

    def test_invalid_sets_and_collapsed_conditions_fail(self):
        sets = self.data["legacy1"]["conversations"]
        sets[0]["untraced"].append(10)
        with self.assertRaises(Invalid):
            review.reconcile(self.data)
        sets[0]["untraced"].pop()
        self.data["legacy1"]["dependencies"][0]["classification"] = "outside-predecessor-chain"
        with self.assertRaises(Invalid):
            review.reconcile(self.data)

    def test_reject_stale_or_incomplete_optional_report(self):
        for change in ("condition", "trade", "award", "rescue", "anchor", "ship", "boss", "drill"):
            broken = deepcopy(self.extra)
            if change == "condition":
                broken["journal"][0]["condition_a"] = {"flag": 1}
            elif change == "trade":
                broken["capsules"]["awards"][1]["trade"]["request_flag"] = 999
            elif change == "award":
                broken["capsules"]["awards"][-1]["flag"] = 218
            elif change == "rescue":
                broken["namekians"]["rescues"].pop()
            elif change == "anchor":
                broken["guided"]["matching_anchors"].remove(219)
            elif change == "ship":
                broken["namekians"]["ship"]["sets"].pop()
            elif change == "boss":
                broken["cooler"]["enemy"] = 0
            else:
                broken["sparring"].pop()
            with self.subTest(change=change), self.assertRaises(Invalid):
                review.reconcile(self.data, broken)

    def test_both_guided_routes_need_complete_rounds_and_earlier_deliveries(self):
        visits, fights = [], []
        for step, key in enumerate(["test.delivery", "i.crater", *review.STEPS], 1):
            count = {"ii.perfect": 2, "ii.duel": 2, "ii.juniors": 4}.get(key, 0)
            for route in ("Full", "Postgame" if key == "i.detour.safety" else "Main"):
                row = dict(Route=route, Objective=key, Step=step)
                visits.append(dict(row, Leader="example"))
                fights.extend(dict(row, Round=i, Rounds=count, Target=1) for i in range(1, count + 1))
        measured = dict(progress=visits, combat=fights)
        result = review.reconcile(self.data, self.extra, measured)
        self.assertEqual(result["summary"]["measured_cases"], 41)
        rows = {r["id"]: r for r in result["rows"]}
        self.assertEqual(rows["i.detour.safety"]["visits"][1]["Route"], "Postgame")
        self.assertEqual(len(rows["ii.juniors"]["visits"][0]["rounds"]), 4)
        self.assertNotIn("visits", rows["q11/q08"])
        visits[0]["Step"] = 3
        with self.assertRaises(Invalid):
            review.reconcile(self.data, self.extra, measured)
        visits[0]["Step"] = 1
        fights.pop()
        with self.assertRaises(Invalid):
            review.reconcile(self.data, self.extra, measured)

    def test_cli_outputs_a_new_private_report_every_time(self):
        checks = review.ROOT / "checks"
        checks.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=checks) as folder, patch("builtins.print"):
            root = Path(folder)
            args = []
            for filename, data in (("story.json", self.data), ("optional.json", self.extra)):
                path = root / filename
                path.write_text(json.dumps(data), encoding="utf8")
                args.append(str(path))
            with patch.object(review, "ROOT", root):
                review.main(args)
                review.main(args)
            reports = list(root.glob("checks/story-review-*/story-review.json"))
            self.assertEqual(len(reports), 2)
            self.assertEqual(reports[0].read_bytes(), reports[1].read_bytes())
            self.assertEqual(json.loads(reports[0].read_bytes()), review.reconcile(self.data, self.extra))


if __name__ == "__main__":
    unittest.main()
