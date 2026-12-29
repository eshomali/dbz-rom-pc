"""Synthetic checks for the native R5 evidence rules, no game inputs required."""
import sys
import unittest
from pathlib import Path

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_native import CASES, TRAINING, reward, validate_retry
from r5_native_inputs import controls, plans, stop


def party(deltas=None):
    return [[n, 0, 0, 1, 100 + (deltas or {}).get(n, 0)] for n in range(11)]


class NativeEvidence(unittest.TestCase):
    def test_phase_inventory(self):
        self.assertEqual(len(CASES), 56)
        self.assertEqual(len({(c[0], c[2]) for c in CASES}), len(CASES))
        self.assertTrue(all(0 < start < end for _, _, start, end, _, _ in CASES))
        self.assertEqual(set(TRAINING), {3, 33, 37})
        for i in (30, 37, 54):
            self.assertIn("retreat", plans(i))

    def test_awards(self):
        self.assertEqual(reward(0, party(), party({0: 400})), {0: 400})
        self.assertEqual(reward(44, party(), party()), {})
        self.assertEqual(reward(33, party(), party({2: 26725, 3: 26725, 5: 26725})),
                         {2: 26725, 3: 26725})
        for index, changed in ((0, {1: 400}), (0, {0: 800}), (44, {0: 20}),
                               (33, {2: 26725}), (33, {5: 26725})):
            with self.subTest(index=index, changes=changed), self.assertRaises(RuntimeError):
                reward(index, party(), party(changed))

    def test_recovery(self):
        pad = dict(area=[1, 10], current=0, party=party(), story_flags=[1], years=False)
        good = dict(pad, player=[0, 0, 1], menu=None, fade="Normal")
        validate_retry(pad, good)
        for key, value in dict(area=[1, 11], current=1, party=party({0: 1}), story_flags=[],
                               years=True, player=[0, 0, 0], menu="Title", fade="Out").items():
            with self.subTest(field=key), self.assertRaises(RuntimeError):
                validate_retry(pad, {**good, key: value})

    def test_controller(self):
        s = dict(player=[8, 4, 10, 1], enemies=[[0, 7, 4, 4, 10]], running=False)
        self.assertTrue(stop("pulse", s))
        self.assertFalse(stop("rush4", s))
        self.assertEqual(controls("rush4", "4", 3, s), "N1")
        self.assertEqual(controls("rush4", "4", 4, s), "LA1")
        self.assertEqual(controls("rush4", "4", 5, s), "L1")


if __name__ == "__main__":
    unittest.main()
