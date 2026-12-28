"""Synthetic fixtures for the local story report. No game files required."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.audit import story
from tools.inventory.rom import Invalid


def fixture():
    first = dict(steps=[dict(id="i.a", after="", classification="grouped",
                             links=["q01", "set01"], quests=["q01"])],
                 quests=[dict(id="q01", tasks=[], actions=[], steps=["i.a"], prerequisites=[])],
                 conversations=[dict(id="set01", entries=2, calls=[], untraced=[1])],
                 scenes=[dict(id="scene01", operations=1, calls=[dict(conversation=1)], quests=[])],
                 dependencies=[dict(quest="q01", requires="q02", step="i.a", sources=[],
                                    classification="outside-predecessor-chain")],
                 unknowns=dict(actor_mismatches=[], limits=["Partial coverage"]))
    second = dict(steps=[dict(id="ii.b", after="i.a", classification="adapted",
                              links=["journal.00", "ball.1"])],
                  journal=[dict(id="journal.00", topic="Example", category="main", links=["ii.b"]),
                           dict(id="journal.01", topic="Optional", category="side", links=[])],
                  balls=[dict(id="ball.1", area=2, flag=4)], games={}, bonus={}, unknowns=[])
    return first, second


def authored(key, after=""):
    return dict(id=key, after=after, label="</script><script>bad()</script>",
                location="Test area", anchor="Approach", path="main", args=(), level=0)


def sample(third=False):
    first, second = fixture()
    routes = dict(legacy1=[authored("i.a")], legacy2=[authored("ii.b", "i.a")])
    with (patch.object(story, "read_image", side_effect=lambda game: (game, "ignored", object())),
          patch.object(story.route, "read_routes", return_value=routes),
          patch.object(story.story_first, "reconcile", return_value=first),
          patch.object(story.story_second, "reconcile", return_value=second)):
        return story.audit(["legacy2", "legacy1"] + (["buu"] if third else []))


class StoryReportTest(unittest.TestCase):
    def test_required_inputs_and_duplicate(self):
        with patch.object(story, "read_image", side_effect=lambda key: (key, "", None)):
            for paths in (["legacy1", "buu"], ["legacy1", "legacy2", "legacy1"]):
                with self.assertRaises(Invalid):
                    story.audit(paths)

    def test_step_count_and_order_checked(self):
        first, _ = fixture()
        for steps in ([], [authored("i.b")], [authored("i.a", "i.b")]):
            with self.assertRaises(Invalid):
                story._attach_steps(first, steps)

    def test_cross_links_and_unmatched_records_survive(self):
        report = sample()
        self.assertFalse(report["buu_identity_checked"])
        rows = {row["id"]: row for row in story.records(report)}
        self.assertEqual(list(rows)[:2], ["i.a", "ii.b"])
        self.assertEqual(rows["i.a"]["links"], ["q01", "set01"])
        self.assertEqual(rows["set01"]["links"], ["i.a"])
        self.assertEqual(rows["scene01"]["links"], ["set01"])
        self.assertEqual(rows["ball.1"]["links"], ["ii.b"])
        self.assertEqual(report["summary"]["exceptions"],
                         dict(Conversation=1, Scene=1, Prerequisite=1, Journal=1))
        self.assertEqual(report["summary"]["categories"]["Journal"], 2)

    def test_export_is_self_contained_and_unique(self):
        report = sample(third=True)
        checks = story.ROOT / "checks"
        checks.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=checks) as root:
            out = story.export(report, Path(root))
            self.assertNotEqual(story.export(report, Path(root)), out)
            self.assertEqual(json.loads((out / "story.json").read_bytes()), report)
            html = (out / "index.html").read_text(encoding="utf8")
            self.assertNotIn("<script>bad()", html)
            payload = json.loads(html.split('id="report">')[1].split("</script>")[0])
            self.assertTrue(payload["verified"])
            self.assertEqual(payload["rows"], list(story.records(report)))


if __name__ == "__main__":
    unittest.main()
