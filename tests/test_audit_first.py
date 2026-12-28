"""Synthetic records for the Legacy I structural audit, without game inputs."""
import struct
import unittest

from tools.audit.first import _anchor_row, _arguments, _operations, _validate_anchors, _zone
from tools.inventory.rom import BUS, Image, Invalid


class LegacyOneAuditTests(unittest.TestCase):
    def test_task_needs_matching_position_in_this_area(self):
        areas = [{"actors": [{}]}, {"actors": []}]
        task = {"area": 0, "args": {"at": [1, 2]}}
        quests = [{"tasks": [task]}]
        goal = dict(id="example", anchor="Task", args=(0, 0), room=0)
        _validate_anchors(areas, quests, [goal])
        for bad in [dict(goal, room=1), dict(goal, args=(-1, 0)),
                    dict(goal, anchor="Actor", args=(1,))]:
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                _validate_anchors(areas, quests, [bad])
        task["args"] = {"quest": 1}
        with self.assertRaises(Invalid):
            _validate_anchors(areas, quests, [goal])

    def test_position_binding_is_many_to_one(self):
        args = ("npc", "a01.actor000", "position only")
        self.assertEqual(_anchor_row(*args, [dict(id="start"), dict(id="end")])[2:],
                         ("linked", "position only", "start end"))
        self.assertEqual(_anchor_row(*args, [])[2:], ("installed", "position only", ""))

    def test_reject_changed_task_location_in_pack(self):
        data = bytearray(0x167000)
        struct.pack_into("<III", data, 4, 1, BUS + 16, 0)
        struct.pack_into("<I", data, 16, BUS + 24)
        struct.pack_into("<I4BHH", data, 24, BUS + 0x166AD0, 3, 5, 6, 0, 7, 8)
        task = {"kind": "item", "id": 3, "area": 5, "args": {"item": 6, "at": [7, 8]}}
        rom = Image(bytes(data))
        self.assertEqual(next(_operations(rom, 0, {"tasks": [task]}, True))[1], "spawn_item")
        task["args"]["at"][0] += 1
        with self.assertRaisesRegex(Invalid, "parameters"):
            list(_operations(rom, 0, {"tasks": [task]}, True))

    def test_static_warp_and_quest_exit_have_distinct_layouts(self):
        data = bytearray(0x3600)
        struct.pack_into("<I4hBB3H", data, 0, BUS + 0x356D, -6, -5, 3, 4, 2, 0, 7, 8, 9)
        data[36] = 1
        data[40:60] = data[:20]
        rom = Image(bytes(data))
        kind, zone = _zone(rom, 0)
        self.assertEqual(kind, "warp")
        self.assertEqual(zone, {"rect": [-6, -5, 3, 4], "mode": 2, "to": [7, 8, 9]})
        self.assertEqual(_arguments(rom, 32, "add_warp"), dict(zone, area=1, item=0))
        with self.assertRaises(Invalid):
            _zone(Image(bytes(20)), 0)


if __name__ == "__main__":
    unittest.main()
