"""Synthetic checks for the Windows Legacy I sweep. No local assets needed."""

from base64 import b64encode
import unittest

from tests.r7_forage import check, destinations, gifts
from tools.inventory.rom import Invalid


class Forage(unittest.TestCase):
    @staticmethod
    def sites(rows, anchors=((0, 0),)):
        collision = dict(width=8, height=4, walk=b64encode(bytes([0, 32])))
        return list(destinations([dict(at=at) for at in rows], collision, anchors))

    def test_rim_margin(self):
        self.assertEqual(self.sites([(71, 8)]), [(71, 8)])
        self.assertEqual(self.sites([(72, 8)]), [(48, 8)])

    def test_relocation_preserves_stack_and_reserves_other_sites(self):
        self.assertEqual(self.sites([(72, 8), (48, 8), (72, 8)]), [(48, 0), (48, 8), (48, 0)])

    def test_no_reachable_bank(self):
        with self.assertRaises(Invalid):
            self.sites([(0, 0)], ())

    def test_capped_and_deferred_grants(self):
        self.assertEqual(gifts(["R7 giftI main i.detour.lab 3 3 3 3", "R7 giftI deferred i.detour.lab 0 0 0 1"]),
                         {("main", "i.detour.lab"): 1, ("deferred", "i.detour.lab"): 1})
        for row in ["i.detour.lab 3 3 3 4", "i.island.return 0 0 1 1", "i.revive 2 2 2 3"]:
            with self.subTest(row=row), self.assertRaises(Invalid):
                gifts(["R7 giftI main " + row])

    def test_missing_and_failed_windows_results_are_rejected(self):
        for line in ["test result: ok. 1 passed", "test result: FAILED"]:
            with self.subTest(line=line), self.assertRaises(Invalid):
                check([line], [])


if __name__ == "__main__":
    unittest.main()
