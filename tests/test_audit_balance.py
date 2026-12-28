"""Synthetic failures must never be exported as earned progression."""
import unittest

from tools.audit.balance import measurements
from tools.inventory.rom import Invalid


class BalanceTests(unittest.TestCase):
    def test_reject_hidden_boost_and_low_level(self):
        opening = ["Party training 0", "Progress training in 0 20 [10, -1, -1, -1, -1]"]
        with self.assertRaisesRegex(Invalid, "changed XP"):
            measurements(opening + ["Level training 0 0 3 3 30"])
        with self.assertRaisesRegex(Invalid, "below recommended"):
            measurements(opening + ["Level training 0 0 3 2 10"])

    def test_handoff_cannot_inject_xp(self):
        with self.assertRaisesRegex(Invalid, "during the handoff"):
            measurements(["Party ii.depart Trunks",
                          "Progress ii.depart in 9 0 [16000, 15000, 13500, 15800, 13000]",
                          "Progress ii.depart out 0 100 [17700, 15000, 13500, 15800, 13000]"])

    def test_reject_partial_test_run(self):
        with self.assertRaisesRegex(Invalid, "all three"):
            measurements(["Party training 0", "Progress training in 0 20 [10, -1, -1, -1, -1]",
                          "Progress training out 0 20 [30, -1, -1, -1, -1]",
                          "test result: ok. 1 passed; 0 failed"])
