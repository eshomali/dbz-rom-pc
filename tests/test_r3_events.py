"""Synthetic ALFE scripts and descriptors only."""
import struct
import unittest

from tools.audit import r3_events as audit
from tools.inventory.rom import BUS, Image, Invalid


class EventTrace(unittest.TestCase):
    def test_both_exits_after_flag(self):
        image = Image(bytes([0, 7, 2, 19, 19, 3, 0, 2, 17, 0, 4, 17]))
        row = audit._script(image, 0, 1)
        self.assertEqual(row["next"], [2, 4])
        self.assertEqual(row["calls"], [{"native": 19, "at": 2, "operands": [(7,)]}])

    def test_jump_does_not_steal_operand(self):
        image = Image(bytes([0, 1, 19, 4, 0, 2, 18, 2, 0, 4, 2, 82, 17]))
        row = audit._script(image, 0, 3)
        self.assertEqual(row["next"], [3])
        self.assertEqual(row["calls"][0]["operands"], [(2,), (4,)])

    def test_random_index_range_and_runtime_unknown(self):
        idx = Image(bytes([0, 1, 0, 2, 0, 3, 2, 17, 9, 7, 17]))
        self.assertEqual(audit._script(idx, 0, 2)["next"], [1, 3, 5])
        row = audit._script(Image(bytes([2, 11, 17])), 0, 2)
        self.assertEqual(row["next"], [])
        self.assertTrue(row["dynamic"])

    def test_return_count_and_numbered_slot(self):
        # Two remaining values preserve the header's next index.
        row = audit._script(Image(bytes([29, 2, 4, 8, 17])), 0, 7)
        self.assertEqual(row["next"], [7])
        # A valid jump over a zero slot must not cause a linear over-read.
        data = bytearray(64)
        struct.pack_into("<5I", data, 0, BUS + 32, 0, BUS + 40, 0, 0xFFFFFFFF)
        data[32:38] = bytes([1, 0, 0, 0, 2, 17])
        data[40:46] = bytes([3, 0, 1, 0, 65, 0])
        seq, pauses = audit._trace(Image(data), 0)
        self.assertEqual(set(seq), {0, 2})
        self.assertEqual(pauses, {3: 0})
        self.assertNotIn("text", seq[2])

    def test_pause_resumes_and_redirect_changes_list(self):
        data = bytearray(64)
        struct.pack_into("<3I", data, 0, BUS + 24, 2, BUS + 32)
        data[24:28] = bytes([1, 0, 0, 17])
        struct.pack_into("<HBBI", data, 32, 3, 5, 0, BUS + 48)
        # The redirect points into the validated data segment.
        with self.assertRaises(Invalid):
            audit._trace(Image(data), 0)
        data.extend(bytes(0x30000))
        struct.pack_into("<I", data, 36, BUS + 0x30000)
        seq, pauses = audit._trace(Image(data), 0)
        self.assertEqual(pauses, {1: 2})
        self.assertEqual(seq[2]["redirect"], 0x30000)
        self.assertNotIn("next", seq[2])

    def test_conditions_and_bounds(self):
        im = Image(struct.pack("<6I", 0, 1, 0x10007, 0x20007, 0x30007, BUS + 8))
        self.assertEqual([audit._condition(im, n * 4) for n in range(6)],
                         [{"constant": True}, {"constant": False}, {"set": 7}, {"clear": 7},
                          {"consume": 7}, {"script": 8}])
        for data in ([2, 82, 17], [2, 255, 17], [0, 1, 19, 1, 0, 1, 17], [1, 128]):
            with self.subTest(data=data), self.assertRaises(Invalid):
                audit._script(Image(bytes(data)), 0)

    def test_noop_callback_is_not_a_script(self):
        data = bytearray(0x10000)
        struct.pack_into("<I", data, 16, BUS + 0xFFC1)
        with self.assertRaises(Invalid):
            audit._object(Image(data), 28, 0)
        struct.pack_into("<H", data, 0xFFC0, 0x4770)
        row = audit._object(Image(data), 28, 0)
        self.assertNotIn("event_pointer", row)

    def test_reject_mismatched_actor(self):
        data = bytearray(32)
        # Image.pointer also bounds the function address.
        data.extend(bytes(0xB720))
        struct.pack_into("<5I", data, 0, BUS + 0xB711, 0, 0x90002, 0, 4)
        actor = dict(kind="npc", at=[2, 9], sprite=4)
        self.assertEqual(audit._actor(Image(data), 0, actor, False)["sprite"], 4)
        with self.assertRaises(Invalid):
            audit._actor(Image(data), 0, {**actor, "at": [9, 2]}, False)

    def test_thumb_branch_sign_and_bounds(self):
        data = bytearray(24)
        struct.pack_into("<HH", data, 4, 0xF000, 0xF802)
        struct.pack_into("<HH", data, 12, 0xF7FF, 0xFFFA)
        self.assertEqual(audit._branch(Image(data), 4), 12)
        self.assertEqual(audit._branch(Image(data), 12), 4)
        with self.assertRaises(Invalid):
            audit._branch(Image(data), 16)
        with self.assertRaises(Invalid):
            audit._branch(Image(data[:10]), 4)
