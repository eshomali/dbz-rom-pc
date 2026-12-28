"""Small replay checks that run without any installed games."""
from pathlib import Path
import unittest

from replay_trace import commands, Trace
from tournament import chase, until
from tournament_verify import compare, expected_xp


class Controller:
    directory = "synthetic"

    def __init__(self):
        self.state = {"frame": 0, "area": [1, 1, 1]}
        self.sent = []

    def send(self, message):
        self.sent.append(message)

    def play(self, buttons):
        self.state["frame"] += sum(count for _, count in commands(buttons))


class ReplayTests(unittest.TestCase):
    def test_input_only(self):
        self.assertEqual(list(commands("N12,URB,l2,r")), [(0, 12), (82, 1), (512, 2), (256, 1)])
        for bad in ("", "A0", "AAA", "N-1", "X", "A,script", "N100001", "x10", "N,A1,"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(commands(bad))
        with self.assertRaisesRegex(RuntimeError, "private"):
            Trace(Path(__file__).parent / "unsafe")

    def test_deadline_and_diagnostic(self):
        t = Controller()
        until(t, "arrival", lambda r: r["frame"] == 3, 3)
        self.assertEqual(t.sent, [])
        with self.assertRaisesRegex(RuntimeError, "fade timed out.*frame.*5"):
            until(t, "fade", lambda r: False, 2)
        self.assertEqual(t.sent, ["picture"])
        with self.assertRaisesRegex(RuntimeError, "attack timed out"):
            until(t, "attack", lambda r: False, 3, "A,N4")
        self.assertEqual(t.state["frame"], 5)

    def test_cold_compare_catches_first_edge_and_length(self):
        sample = dict(frame=1, held=1, press=1)
        compare([sample], [sample])
        with self.assertRaisesRegex(RuntimeError, "frame 1.*press"):
            compare([sample, sample], [dict(sample, press=0), {}])
        with self.assertRaisesRegex(RuntimeError, "length changed at frame 2"):
            compare([sample], [sample, sample])

    def test_combat_uses_nearest_target_and_handles_cutscenes(self):
        r = dict(busy=False, menu=None, running=False, player=[100, 90],
                 enemies=[[1, 86, 35, 20, 175], [2, 86, 108, 89, 175]])
        self.assertEqual(chase(r), "RA,R4")
        r["enemies"].pop()
        self.assertEqual(chase(r), "LU4")
        r["busy"] = True
        self.assertEqual(chase(r), "A,N4")

    def test_gate_and_full_button_script(self):
        self.assertEqual(expected_xp(False)[-4:], [22429, 22829, 23054, 23279])
        self.assertEqual(expected_xp(True)[-3:], [7325, 7550, 7775])
        script = Path(__file__).parent / "inputs/tournament.txt"
        inputs = list(commands(script.read_text(encoding="ascii").strip()))
        self.assertEqual(sum(count for _, count in inputs), 26658)
        self.assertFalse(any(mask & 8 for mask, _ in inputs))
