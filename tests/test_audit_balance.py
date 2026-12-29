"""Synthetic failures must never be exported as earned progression."""
import unittest

from tools.audit.balance import measurements, route_lines
from tools.inventory.rom import Invalid


class BalanceTests(unittest.TestCase):
    def test_gero_replays_do_not_inflate_campaign(self):
        def battle(key):
            return [f"Level {key} 0 10 39 40 7870",
                    f"Combat {key} stage 1/1 leader 10 type 607 ticks 505 hp 62 lost 0 "
                    "ep 12 xp +0 tries 1 probe swing=true shot=false"]
        forks = []
        for first, last in (("ii.cliff", "ii.trail"), ("ii.trail", "ii.cliff")):
            for key in ("ii.track", first, last):
                forks.extend(battle(key))
                forks.append(f"R5 Gero {first} won {key} leader 10 XP [] frame 25000")
        live = ["Progress ii.track in 10 0 []", *battle("ii.track")]
        self.assertEqual(list(route_lines(forks + live)), live)
        for invalid in [forks[:3], forks[:-1], forks[3:], forks[1:], forks + forks]:
            with self.subTest(count=len(invalid)), self.assertRaises(Invalid):
                list(route_lines(invalid))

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
