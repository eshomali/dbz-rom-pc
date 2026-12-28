"""Synthetic Legacy II collectible and conditional-trigger checks."""
import struct
import unittest
from unittest.mock import patch

from tools.audit import optional
from tools.inventory.rom import BUS, Image, Invalid


class OptionalTests(unittest.TestCase):
    def test_review_changed_and_duplicate_anchors(self):
        source = 'const STOPS: &[Stop] = &[Stop(7,5,(11,23),"Synthetic stop"),];'
        stops = optional._stops(source)
        self.assertEqual(optional._compare(stops, {7: dict(area=5, positions=[[11, 23]])}, {}),
                         dict(matching_anchors=[7], adapted_anchors=[]))
        with self.assertRaisesRegex(Invalid, "location"):
            optional._compare(stops, {7: dict(area=5, xy=[11, 24])}, {})
        with self.assertRaisesRegex(Invalid, "duplicate"):
            optional._stops(source.replace("];", 'Stop(7,6,(0,0),"Conflict"),];'))
        with self.assertRaisesRegex(Invalid, "missing"):
            optional._compare(stops, {}, {})

    def test_group_by_flag_even_when_an_alternate_comes_first(self):
        ordinary = dict(area=3, flag=17, event=40)
        alternate = dict(area=2, flag=17, event=None)
        npc = dict(area=3, flag=16, event=8)
        rows = optional._identities([alternate, ordinary], [npc], 2)
        self.assertEqual([r["kind"] for r in rows], ["npc", "field"])
        self.assertEqual(rows[1]["area"], 3)
        self.assertEqual(rows[1]["alternatives"], [alternate])

    def test_one_verified_event_required_per_field_flag(self):
        with self.assertRaisesRegex(Invalid, "ambiguous"):
            optional._identities([dict(flag=4, event=None)], [], 1)
        with self.assertRaisesRegex(Invalid, "ambiguous"):
            optional._identities([dict(flag=4, event=7), dict(flag=4, event=8)], [], 1)

    def test_script_cannot_reuse_an_existing_reward(self):
        grant = dict(flag=5, event=7)
        with self.assertRaisesRegex(Invalid, "repeated"):
            optional._identities([grant], [grant], 2)
        with self.assertRaisesRegex(Invalid, "repeated"):
            optional._identities([], [grant, grant], 2)
        with self.assertRaisesRegex(Invalid, "capacity"):
            optional._identities([], [grant], 2)

    def test_condition_requires_conjunction_and_exact_polarity(self):
        both = Image(bytes([0, 6, 2, 19, 0, 7, 2, 20, 4, 17]))
        self.assertTrue(optional._condition(both, 0, 6, -7))
        self.assertFalse(optional._condition(both, 0, 6, 7))
        either = Image(both.data[:-2] + bytes([5, 17]))
        self.assertFalse(optional._condition(either, 0, 6, -7))

    @patch.object(optional.legacy2, "AREAS", 0)
    def test_return_only_pickup_has_no_event_pointer(self):
        raw = bytearray(0x10000)
        raw[6] = 1
        struct.pack_into("<I", raw, 28, BUS + 20000)
        struct.pack_into("<I", raw, 20000, BUS + 20200)
        struct.pack_into("<6I", raw, 20200, 0x20009, 7, 12, 22, BUS + 0xFFC1, 0)
        struct.pack_into("<H", raw, 0xFFC0, 0x4770)
        row, = optional._placements(Image(raw), 7)
        self.assertIsNone(row["event"])
        self.assertEqual(row["flag"], 9)
        raw[0xFFC0] = 0
        with self.assertRaisesRegex(Invalid, "handler"):
            list(optional._placements(Image(raw), 7))

    @patch.object(optional.legacy2, "AREAS", 0)
    def test_reject_pickup_with_different_write_flag(self):
        raw = bytearray(0x10000)
        raw[6] = 1
        struct.pack_into("<I", raw, 28, BUS + 20000)
        struct.pack_into("<I", raw, 20000, BUS + 20200)
        struct.pack_into("<6I", raw, 20200, 0x20009, 7, 12, 22, BUS + 0xFFE7, BUS + 20500)
        struct.pack_into("<I", raw, 20504, BUS + 20600)
        struct.pack_into("<HB5B", raw, 20600, 2, 0, 0, 8, 2, 27, 17)
        with self.assertRaisesRegex(Invalid, "own flag"):
            list(optional._placements(Image(raw), 7))
        raw[20604] = 9
        row, = optional._placements(Image(raw), 7)
        self.assertEqual(row["event"], 20500)


if __name__ == "__main__":
    unittest.main()
