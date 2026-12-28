"""Synthetic journal and event checks. No retail input required."""
import struct
import unittest

from tools.audit.story_second import TOPICS, _calls, _flag_gate, _witness, predicate, reconcile
from tools.inventory.rom import BUS, Image


class JournalTest(unittest.TestCase):
    def test_nested_flags_and_item_count(self):
        rom = Image(bytes([0, 1, 2, 19, 1, 0x84, 0x54, 2, 19, 4, 0, 17, 2, 21, 5, 17]))
        self.assertEqual(predicate(rom, 0), {
            "any": [{"all": [{"flag": 1}, {"flag": 298}]}, {"item_count": 17}]
        })

    def test_rejects_corrupt_or_unrecognized_predicates(self):
        for data in ([4, 17], [17], [0, 1, 0, 2, 17], [0, 1, 2, 22, 17],
                     [1, 3, 2, 19, 17], [0, 5, 2, 19, 2, 19, 17], [1] + [128] * 5):
            with self.subTest(data=data), self.assertRaises(ValueError):
                predicate(Image(bytes(data)), 0)

    def test_topics(self):
        self.assertEqual(len(TOPICS), 43)
        self.assertEqual(TOPICS[3][1].split(), [f"ball.{i}" for i in range(1, 8)])
        self.assertEqual(TOPICS[2][1], "wishes")

    def test_rejects_duplicate_or_wrong_era_steps(self):
        for keys in (["i.start"], ["ii.games", "ii.games"]):
            with self.subTest(keys=keys), self.assertRaisesRegex(ValueError, "step IDs"):
                reconcile(b"", [{"id": k} for k in keys])


class WitnessTest(unittest.TestCase):
    def setUp(self):
        data = bytearray(20)
        struct.pack_into("<I", data, 12, BUS + 20)
        data.extend([4, 0, 0, 0, 5, 2, 79, 29, 2, 10, 80, 2, 98, 17])
        self.rom = Image(bytes(data))

    def test_indexed_callback_after_empty_slots(self):
        expected = [(79, (5,)), (98, (5, 40))]
        self.assertEqual(list(_calls(self.rom, 0, 4)), expected)
        self.assertEqual(_witness(self.rom, 0, 4, *expected), dict(event=0, step=4))

    def test_wrong_order_and_wrong_fighter_fail(self):
        for calls in ([(98, (5, 40)), (79, (5,))], [(79, (1,))], [(79, (5,))] * 2):
            with self.subTest(calls=calls), self.assertRaises(ValueError):
                _witness(self.rom, 0, 4, *calls)

    def test_gate_requires_conjunction_before_branch(self):
        data = self.rom.data[:23] + bytes([0, 1, 2, 19, 0, 2, 2, 19, 4, 19, 2, 0, 3, 17])
        self.assertEqual(_flag_gate(Image(data), 0, 4), [1, 2])
        with self.assertRaises(ValueError):
            _flag_gate(Image(data[:-6] + bytes([5]) + data[-5:]), 0, 4)

    def test_rejects_empty_slot_and_truncated_entry(self):
        with self.assertRaises(ValueError):
            list(_calls(self.rom, 0, 3))
        with self.assertRaises(ValueError):
            list(_calls(Image(self.rom.data[:-1]), 0, 4))
