"""Synthetic checks for the Phase 8H route and evidence guards."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import phase8h
from phase8h_verify import EXPECTED, PAGES, journal, museum, outcome


class RouteTests(unittest.TestCase):
    def test_inputs_only_no_recovery_or_duplicate_steps(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(phase8h, "CHECKS", Path(tmp)), \
                patch.object(phase8h, "private", side_effect=lambda p: p):
            script = Path(tmp) / "buttons.txt"
            script.write_text("D12,N5", encoding="ascii")
            path = Path(tmp) / "run.json"
            legs = [dict(name=name, room="ii.area.263", input=script.name, frames=17,
                         sha256=sha256(script.read_bytes()).hexdigest()) for name in ("start", "middle", "finish")]

            def write_and_check(steps):
                path.write_text(json.dumps(dict(route="main", legs=steps)), encoding="ascii")
                phase8h.plan(path)

            write_and_check(legs)
            for change in (dict(frames=18), dict(sha256="wrong"), dict(name="profile"),
                           dict(name="start"), dict(crossing=True), dict(name="../finish")):
                with self.subTest(change=change), self.assertRaises(RuntimeError):
                    write_and_check([*legs[:2], dict(legs[2], **change)])
            script.write_text("N17", encoding="ascii")
            with self.assertRaises(RuntimeError):
                write_and_check(legs)

    def test_retries_and_timings(self):
        first = dict(leg="start", frames=60, total=60, titles=[35], zero_hp=[[7, 0, [99, 1, 1]]],
                     credits=[], clear=[], slowest_us_frame=[3000, 4], visits=[[99, 1, 1]], exhibits=[])
        last = dict(first, leg="end", total=120, titles=[52], zero_hp=[], credits=[35], clear=[12])
        legs = [dict(name=part["leg"], frames=60) for part in (first, last)]
        summary = outcome([first, last], legs)
        self.assertEqual((summary["credits"], summary["deaths"], summary["title_returns"]), (95, [7], [35, 112]))
        for change in (dict(titles=[]), dict(total=121), dict(clear=[]), dict(credits=[10]),
                       dict(leg="start"), dict(slowest_us_frame=[10_000_000, 10])):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                outcome([first, dict(last, **change)], legs)
        with self.assertRaises(RuntimeError):
            outcome([dict(first, zero_hp=[[40, 0, []]]), last], legs)

        post = dict(last, titles=[40, 52], zero_hp=[[45, 1, [7, 3, 1]], [52, 1, [1, 1, 1]]])
        self.assertEqual(outcome([first, post], legs)["deaths"], [7, 105])
        with self.assertRaises(RuntimeError):
            outcome([first, dict(post, zero_hp=[[40, 0, [7, 2, 1]]])], legs)

    def test_receipts_by_id(self):
        receipts = list(EXPECTED) + [f"optional.{n}" for page in PAGES for n in page]
        receipts += [f"optional.{n}" for n in (*range(244, 272), 1190)]
        doc = dict(progress=dict(rewards=receipts, quests=dict.fromkeys(range(166), "complete"),
                                 events=["ii.field.322", "ii.field.67", "iii.credits"]))
        journal(doc)
        bad = deepcopy(doc)
        bad["progress"]["events"].remove("ii.field.322")
        with self.assertRaises(RuntimeError):
            journal(bad)
        receipts[-1] = receipts[0]
        with self.assertRaises(RuntimeError):
            journal(doc)

    def test_unlock_requires_all_turn_ins_and_both_partners(self):
        story = dict(flags=[255]*33, supplies=[0]*83, chars=[dict(skills=[12]) for _ in range(5)])
        museum(story)
        for key, i, value in (("flags", 27, 254), ("supplies", 82, 1), ("chars", 4, dict(skills=[]))):
            bad = deepcopy(story)
            bad[key][i] = value
            with self.assertRaises(RuntimeError):
                museum(bad)
