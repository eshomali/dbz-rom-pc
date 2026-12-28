"""Fail-closed checks for the input-chain verifier, independent of a content install."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from earned_walls import DIRECT, chunks, digest, movement, repeat, replay, start_gate, verdict, verify


GATE = dict(id="III07", gate="8-7.0", event=518, world=[8, 7], index=0, fighter=4, required=120,
            xp_floor=400, rect=dict(x0=0, x1=40, y0=0, y1=32), facing=None,
            required_flags=[-187], flag=187, set_flags=[], reset=False, box=[8, 8, 40, 16])


def pose(frame, y, opening=False):
    trigger = dict(obj={"List": [0, 0]}, act={"Button": None}, rect=GATE["rect"], forced=False)
    return dict(frame=frame, last=[2, "door"], player=[16, y, 100, 20, 26, 1, 120, 400],
                current=4, area=[8, 7, 1], nodes=[], triggers=[trigger], held=64,
                walk=["111111", "111111" if opening else "100001", "111111"],
                busy=False, running=False, menu=None, arrival=False, fade="Normal",
                story_flags=[187] if opening else [])


def start(before=None, **changes):
    action = dict(pose(2, 16), press=1, nodes=[[518, 0]])
    action.update(changes)
    return start_gate(action, before or pose(1, 16), {"door": GATE}, "run", {})


class EarnedTests(unittest.TestCase):
    def test_original_or_derived_save_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seed = root / "start.sav"
            seed.write_bytes(b"synthetic")
            with self.assertRaisesRegex(RuntimeError, "original R1"):
                verify([root], None, root)
            with self.assertRaisesRegex(RuntimeError, "outside"):
                replay(root, root, None, {})

    def test_repeat_requires_identical_replayed_report_and_original_observer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "checks").mkdir()
            path = root / "earned.json"
            observer = root / "test.bin"
            observer.write_bytes(b"baseline")
            proof = dict(schema=1, root=DIRECT, observer=digest(observer), runs={"a": {"directory": "run000"}})
            raw = json.dumps(proof).encode()
            path.write_bytes(raw)

            def cold(sources, binary, out):
                self.assertEqual(sources, [root / "run000"])
                self.assertEqual(binary, observer)
                (out / "earned.json").write_bytes(raw)
                return proof

            with patch("earned_walls.ROOT", root), patch("earned_walls.verify", side_effect=cold):
                self.assertEqual(repeat(path, observer), proof)
                path.write_bytes(json.dumps(dict(proof, verified={"III02": {}})).encode())
                with self.assertRaisesRegex(RuntimeError, "differs"):
                    repeat(path, observer)
                proof["runs"]["a"]["directory"] = "../run000"
                path.write_bytes(json.dumps(proof).encode())
                with self.assertRaisesRegex(RuntimeError, "directory"):
                    repeat(path, observer)
                observer.write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError, "observer"):
                    repeat(path, observer)

    def test_held_input_spans_observation_boundaries(self):
        self.assertEqual(list(chunks("RA4,N3", [2, 5])),
                         [(2, "17,2"), (5, "17,2 0,1"), (7, "0,2")])
        with self.assertRaises(RuntimeError):
            list(chunks("A4", [5]))
        with self.assertRaises(ValueError):
            list(chunks("A1,details", []))

    def test_input_close_to_wrong_action_does_not_count(self):
        for changes in [dict(press=0), dict(last=[1, "door"]), dict(nodes=[[517, 0]]),
                        dict(last=[2, "other"]), dict(current=0), dict(area=[8, 6, 1])]:
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                start(**changes)
        for changes in [dict(triggers=[]), dict(story_flags=[187]), dict(busy=True)]:
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                start(dict(pose(1, 16), **changes))

    def test_success_requires_the_handler_and_the_mask(self):
        self.assertEqual(verdict(dict(start(), nodes={1}), GATE, pose(3, 16, True)), "opened")
        for changes in [dict(level=119), dict(xp=399), dict(fighter=3), dict(nodes=set())]:
            row = dict(start(), nodes={1})
            row.update(changes)
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                verdict(row, GATE, pose(3, 16, True))
        for changes in [dict(walk=pose(3, 16)["walk"]), dict(story_flags=[])]:
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                verdict(dict(start(), nodes={1}), GATE, dict(pose(3, 16, True), **changes))

    def test_controller_walk_and_blocked_refusal(self):
        path = [pose(n, y, True) for n, y in enumerate(range(16, -1, -2), 4)]
        sample = start()
        self.assertIsNone(movement(sample, GATE, path, "opened"))
        self.assertEqual(sample["crossing"], 12)
        for bad in [path[:3], [path[-1]], [dict(r, held=0) for r in path],
                    [dict(path[0], area=[8, 8, 1]), *path], [dict(path[0], menu="Pause"), *path]]:
            self.assertTrue(movement(start(), GATE, bad, "opened"))
        denied = dict(start(), level=119, xp=399, nodes={4})
        self.assertEqual(verdict(denied, GATE, pose(3, 16)), "denied")
        self.assertTrue(movement(denied, GATE, path, "denied"))
        self.assertIsNone(movement(denied, GATE, (pose(n, 16) for n in range(4, 12)), "denied"))
        for still in (dict(held=192), dict(player=pose(4, 20)["player"])):
            with self.subTest(still=still):
                self.assertTrue(movement(denied, GATE, (dict(pose(n, 16), **still)
                                                        for n in range(4, 14)), "denied"))
        interrupted = [dict(pose(n, 16), held=0 if n == 8 else 64) for n in range(4, 16)]
        self.assertTrue(movement(denied, GATE, interrupted, "denied"))
        no_motion = [pose(4, 16, True), pose(5, 16, True), *[dict(p, held=0) for p in path]]
        self.assertTrue(movement(start(), GATE, no_motion, "opened"))
