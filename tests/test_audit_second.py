"""Synthetic ALFE fixtures. These checks do not load local packs."""
from collections import Counter
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from tools.audit import second
from tools.inventory import events
from tools.inventory.rom import BUS, Image, Invalid


class SecondAuditTests(unittest.TestCase):
    def test_first_spawn_of_class_is_a_position_anchor(self):
        actors = [{"sprite": 1}, {"class": 26}, {"class": 26}]
        steps = [
            {"id": "a", "anchor": "Enemy", "args": (26,)},
            {"id": "b", "anchor": "Actor", "args": (0,)},
            {"id": "c", "anchor": "Approach", "args": ()},
        ]
        self.assertEqual(second._anchors(steps, actors), {0: ["b"], 1: ["a"]})
        with self.assertRaises(Invalid):
            second._anchors(steps, actors[:1])

    def test_same_position_can_have_two_conditional_labels(self):
        data = bytearray(72)
        data[7] = 2
        struct.pack_into("<I", data, 32, BUS + 56)
        struct.pack_into("<HHBBBB", data, 56, 72, 32, 0, 7, 30, 3)
        struct.pack_into("<HHBBBB", data, 64, 72, 32, 11, 2, 30, 255)
        rows = list(second._auxiliary(Image(data), 6, 0, {}, Counter(), Counter(), ["same.area"], set()))
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r[1] for r in rows}), 2)
        self.assertTrue(all(r[0] == "gate" and r[2] == "review" and r[4] == "same.area" for r in rows))
        self.assertIn("Trunks", rows[0][3])
        self.assertIn("alternate", rows[1][3])

    def test_gate_threshold_and_flag_match_the_same_fighter(self):
        for op, value in ((13, 11), (14, 12)):
            data = bytearray([2, 11, 0, 3, 11, 0, 3, 2, 22, 0, value, op, 4, 1, 0x82, 0, 2, 20, 4, 17])
            self.assertEqual(second._level_condition(Image(data), 0), (3, 12, 128))
            data[6] = 1
            with self.assertRaisesRegex(Invalid, "mismatched"):
                second._level_condition(Image(data), 0)

    def test_field_passage_requires_a_return_and_resolved_condition(self):
        with TemporaryDirectory() as folder:
            content = Path(folder)
            path = content / "legacy-travel/travel.json"
            path.parent.mkdir()
            self.assertFalse(second._doors(content))
            gate = dict(local=0, slot=4, level=35, matched=True, clear=None)
            route = {"from": 55, "to": 56, "condition": None, "review": False, "gate": gate}
            back = {**route, "from": 56, "to": 55, "gate": None}
            for pair in ([route], [route, {**back, "review": True}],
                         [{**route, "gate": {**gate, "clear": 5}}, back]):
                path.write_text(json.dumps(pair))
                self.assertFalse(second._doors(content))
            path.write_text(json.dumps([route, back]))
            self.assertEqual(second._doors(content), {(55, 0, 4, 35)})

    def test_direct_event_prefix_is_not_a_complete_list(self):
        start = events.LO
        data = bytearray(start + 16)
        struct.pack_into("<II", data, start, BUS + start + 8, 42)
        struct.pack_into("<HBB", data, start + 8, 1, 0, 0x11)
        refs = Counter({start: 2})
        row, = second._prefixes(Image(data), refs, set())
        self.assertEqual(row[:3], ("event_prefix", f"{start:06x}", "review"))
        self.assertIn("numbered prefix=1 zero terminator=False", row[3])
        self.assertEqual(list(second._prefixes(Image(data), refs, {start})), [])
