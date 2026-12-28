"""Negative tests for the read-only III replay audit. No cartridge or saves needed."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tools.audit import r3_native as native
from tools.inventory.rom import Invalid


def frame(leader=0, elapsed=True):
    party = [[i, int(i == leader), {3: 21, 9: 55}.get(i, 1), 50, 14] for i in range(11)]
    return dict(frame=1, held=0, area=[2, 1, 1], busy=False, running=False, nodes=[[103, 1]],
                years=elapsed, current=leader, party=party, player=[], story_flags=[13], flight=None,
                menu=None)


def carry():
    return dict(goku_known=[7, 20], goku_visible=[7], goku_loadout=[7, 20], gohan_points=2,
                future=dict(form=55, flags=0, rec=dict(level=50, xp=14)))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Timeline(unittest.TestCase):
    def test_ending_requires_flight_pad_lobby_credits_and_title(self):
        areas = [[14, 1, 1], [0, 50, 1], [4, 1, 1], [4, 20, 1], [4, 21, 1]]
        rows = [dict(frame=n, area=areas[min(n-1, 4)], story_flags=[149], years=True,
                     last=[n, "s011"] if n == 3 else None,
                     nodes=[[{5: 190, 6: 311, 7: 312}[n], 0]] if 5 <= n <= 7 else [],
                     menu="Title" if n == 109 else "Credits" if n >= 8 else None)
                for n in range(1, 110)]
        changes = {1: dict(credits=False, points=10), 8: dict(credits=True, points=10)}
        self.assertEqual(native.ending_steps(rows, changes)["credits_frames"], 101)
        for index, patch in [(1, dict(area=areas[0])), (2, dict(last=None)), (5, dict(nodes=[])),
                             (8, dict(menu=None)), (29, dict(story_flags=[])), (-1, dict(menu=None))]:
            bad = rows.copy()
            bad[index] = {**rows[index], **patch}
            with self.subTest(index=index), self.assertRaises(Invalid):
                native.ending_steps(bad, changes)
        changes[8]["points"] = 0
        with self.assertRaises(Invalid):
            native.ending_steps(rows, changes)

    def test_held_masks(self):
        self.assertEqual(list(native._buttons(b"N4,AR")), [(b'"held":0,', 4), (b'"held":17,', 1)])
        for data in (b"A0", b"LL", b"Q3", b"AB,"):
            with self.assertRaises(Invalid):
                list(native._buttons(data))

    def test_frame_validation_even_when_signature_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "buttons.txt").write_bytes(b"N2")
            record = dict(buttons=digest(b"N2"), frames=2, saves={})
            a, b = frame(), dict(frame(), frame=2)
            for final, valid in ((b, True), (a, False), (dict(b, held=1), False)):
                raw = b"".join(json.dumps(q, separators=(",", ":")).encode() + b"\n" for q in [a, final])
                (directory / "trace.jsonl").write_bytes(raw)
                if valid:
                    self.assertEqual(len(list(native._frames(directory, digest(raw), record, {}))), 2)
                    with self.assertRaises(Invalid):
                        list(native._frames(directory, "wrong", record, {}))
                else:
                    with self.assertRaises(Invalid):
                        list(native._frames(directory, digest(raw), record, {}))

    def test_carry_requires_frame_one_and_earned_moves(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r3.jsonl"
            for obj in (dict(carry(), frame=3), dict(carry(), frame=1, goku_known=[])):
                raw = json.dumps(obj).encode()
                path.write_bytes(raw)
                with self.assertRaises(Invalid):
                    native._carry(path, digest(raw), 5)

    def test_handoff_disallows_loss(self):
        before = native._state(frame(0, False), carry())
        row = frame(1)
        log = []
        native._transition(before, native._state(row, carry()), row, "r", log, [])
        self.assertEqual(log[0]["points"], 2)
        for key, value in (("gohan_points", 0), ("goku_known", [7]), ("goku_loadout", [7])):
            with self.assertRaises(Invalid):
                modified = native._state(row, {**carry(), key: value})
                native._transition(before, modified, row, "r", [], [])

    def test_future_trunks_preserved(self):
        for change in ("child", "future", "xp", "equip"):
            row, observed = frame(3), carry()
            with self.assertRaises(Invalid):
                if change == "child":
                    row["party"][3][2] = 55
                elif change == "future":
                    row["party"][9][1] = 1
                elif change == "xp":
                    row["party"][9][4] += 10
                else:
                    observed["future"]["equip"] = [3]
                native._transition(native._state(frame(2), carry()), native._state(row, observed),
                                   row, "r", [], [])

    def test_skipped_milestones_and_missing_party(self):
        with self.assertRaises(Invalid):
            native._state(dict(frame(), story_flags=[13, 54]), None)
        with self.assertRaises(Invalid):
            native._state(frame(3, False), None)
        with self.assertRaises(Invalid):
            native._lineage([dict(action="milestone", flag=149)], None)

    def test_fusion_must_restore_both_members(self):
        start, fused, separated = frame(0), frame(7), frame(4)
        prior = native._state(start, None)
        during = native._state(fused, None)
        pending = native._fusion(prior, during, fused, "r", None, [])
        with self.assertRaises(Invalid):
            native._fusion(during, native._state(separated, None), separated, "r", pending, [])
        separated["party"][0][1] = 3
        log = []
        self.assertIsNone(native._fusion(during, native._state(separated, None), separated, "r", pending, log))
        self.assertEqual(log[0]["slot"], 7)

    def test_old_live_loadout_and_captured_save(self):
        state = native._state(frame(0), carry())
        captured = native._saved(state)
        self.assertEqual(captured["carry"]["goku_loadout"], [7])
        self.assertEqual(captured["carry"]["goku_known"], [7, 20])
        self.assertEqual(state["carry"]["goku_loadout"], [7, 20])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r3.jsonl"
            raw = json.dumps(dict(carry(), frame=1, credits=False)).encode()
            path.write_bytes(raw)
            # New observers check the live ledger on every recorded change.
            with self.assertRaises(Invalid):
                native._carry(path, digest(raw), 1)

    def test_scripted_loss_of_gohan_points_rejected(self):
        before = native._state(frame(1), carry())
        after = native._state(frame(1), dict(carry(), gohan_points=0))
        with self.assertRaises(Invalid):
            native._transition(before, after, frame(1), "r", [], [])
        spends = []
        native._transition(before, after, dict(frame(1), menu="Status"), "r", [], spends)
        self.assertEqual(spends[0]["spent"], 2)
