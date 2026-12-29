"""Synthetic checks for the exact motion follow-up. No private content needed."""
from pathlib import Path
import unittest

from tools.audit import r4_followup as audit
from tools.inventory.rom import Invalid
from tests.r4_branches import validate


class ControllerEvidence(unittest.TestCase):
    def test_commands_only_and_in_order(self):
        branch = dict(label="hit", steps=[[2, 6]], at=3)
        self.assertEqual(validate([branch], 4), {"base", "hit"})
        for bad in (dict(at=5), dict(label="../bad"), dict(edit="hp"), dict(steps=[[1024, 1]]),
                    dict(steps=[[0, 0]]), dict(label="base")):
            with self.assertRaises(RuntimeError):
                validate([{**branch, **bad}], 4)
        with self.assertRaises(RuntimeError):
            validate([branch, branch], 4)

    def test_each_earned_fixture_has_one_ordered_plan(self):
        seen = set()
        for group, n, steps in audit.plans():
            self.assertNotIn((group, n), seen)
            seen.add((group, n))
            self.assertEqual(len(validate(steps, steps[-1]["at"])), len(steps) + 1)
        self.assertIn(("summon", 21), seen)

    def test_wrong_track_or_invisible_frame_cannot_pass(self):
        row = dict(kind="player", raw=5, dir=1, frame=2, flip=True, tick=6,
                   pixels=2, bounds=[1, 1, 3, 3])
        track = dict(raw_index=5, directions=dict(up=[dict(frame=2, flip=True)], left=[]))
        audit.check_draw(row, track, 8)
        for bad in (dict(dir=2), dict(pixels=0), dict(tick=9), dict(flip=False),
                    dict(raw=6), dict(frame=0), dict(kind="preview")):
            with self.assertRaises(Invalid):
                audit.check_draw({**row, **bad}, track, 8)

    def test_same_sheet_other_role_cannot_be_ruled_out(self):
        row = dict(sheet=7, raw=4, action="motion", status="excluded", reason="stationary")
        wanted = {(7, 4): "motion"}
        self.assertEqual(audit.exclusions([[row]], wanted), {(7, 4): "stationary"})
        for state in ("verified", "open"):
            self.assertFalse(audit.exclusions([[row], [{**row, "status": state}]], wanted))
        for state, result in (("pending", "open"), ("hidden", "transparent"), ("unbound", "unused")):
            status, _ = audit.resolve((7, 4), dict(pack="base"), {}, {(7, 4): "stationary"},
                                      {(7, 4): dict(status=state, reason="independent")})
            self.assertEqual(status, result)

    def test_conditional_and_earned_evidence(self):
        self.assertEqual(audit.fighter(95, 10)[0], "open")
        for raw in (16, 17):
            self.assertEqual(audit.fighter(105, raw)[0], "open")
        self.assertEqual(audit.fighter(109, 14)[0], "unused")
        witness = dict(kind="player", label="charge", tick=40, pixels=100)
        status, _ = audit.resolve((109, 14), dict(pack="base", forms=[3]),
                                  {(109, 14): witness}, {}, {})
        self.assertEqual(status, "visible")

    def test_source_label_escaped_in_review(self):
        report = dict(summary=dict(status=dict(open=1)), rows=[
            dict(status="open", group="Roster", action="rise", reason="pending", actor="<name>",
                 sheet=7, raw=3, shot=None)])
        html = audit.page(report, Path("."))
        self.assertIn("&lt;name&gt;", html)
        self.assertNotIn("<name>", html)
