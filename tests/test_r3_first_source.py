"""No game image or emulator required for the Legacy I evidence checks."""
from copy import deepcopy
import struct
import unittest
from unittest.mock import Mock

from tests import source_one as source
from tools.audit import r3_first_dispatch as dispatch
from tools.inventory.rom import BUS, Image, Invalid


class CartridgeEvidence(unittest.TestCase):
    def test_controller_streams(self):
        self.assertEqual({name: sum(n for _, n in source.buttons(commands))
                          for name, commands in source.ROUTES.items()},
                         {"north-first": 19653, "east-first": 11760, "reminder": 5213, "river": 16488})
        self.assertEqual(list(source.buttons(["X2"])), [("A", 2), ("", 6)] * 2)
        for bad in ("A0", "", "X-3", "LUU4", "UD2", "N10000", "AR4,"):
            with self.assertRaises(Invalid):
                list(source.buttons([bad]))

    def test_rewards_follow_the_selected_original_order(self):
        a = source.receipts([0, 1, 2])
        b = source.receipts([1, 0, 2])
        self.assertEqual([s[1] for s in a[:4]], [0, 0, 1, 1])
        self.assertEqual([s[1] for s in b[:4]], [0, 0, 2, 2])
        self.assertEqual(a[6:], b[6:])
        self.assertEqual(a[-3:], [(255, 7, 0), (511, 15, 0), (511, 15, 350)])

    def test_pointer_alone_cannot_select_an_alternate_reply(self):
        # Identical text address for two distinct selectors.
        groups = [[dict(speaker=4, next=1), dict(speaker=255, next=0), dict(speaker=4, next=3)]]
        data = bytearray(0x15BF28 + 4)
        struct.pack_into("<I", data, 0x15BF28, BUS+32)
        for i in (36, 52):
            struct.pack_into("<I", data, i, BUS+64)
        data[64:66] = b"AB"
        stack = bytearray(4096)
        struct.pack_into("<IIII", stack, 12, 0, BUS+32, 0, 0x03000076)
        mock = Mock(frame=11)
        mock.read.return_value = bytes(stack)
        mock.u32.return_value = BUS + 65
        mock.u8.return_value = 1
        mock.u16.return_value = 24
        rom = Image(bytes(data))
        self.assertEqual(source.active_line(mock, rom, groups), (0, 0, 0, 4))
        mock.u16.return_value = 2
        with self.assertRaises(Invalid):
            source.active_line(mock, rom, groups)
        mock.u16.return_value = 24
        mock.u8.return_value = 2
        with self.assertRaises(Invalid):
            source.active_line(mock, rom, groups)
        stack[40:56] = stack[12:28]
        mock.read.return_value = bytes(stack)
        mock.u8.return_value = 1
        with self.assertRaises(Invalid):
            source.active_line(mock, rom, groups)

    def test_selector_speaker_room_and_duration_are_checked(self):
        groups = [[dict(speaker=4, next=1, pages=[1]), dict(speaker=5, next=2, pages=[1]),
                   dict(speaker=255, next=0, pages=[])]]
        messages = [dict(room=0, group=0, start=0, entry=i, speaker=4+i, frame=i+1, until=i+2)
                    for i in range(2)]
        source.verify_lines(groups, messages, [(0, 0, 0)])
        for key, value in (("room", 1), ("entry", 0), ("speaker", 6), ("start", 1), ("frame", 1), ("until", 2)):
            with self.subTest(key=key), self.assertRaises(Invalid):
                source.verify_lines(groups, [messages[0], {**messages[1], key: value}], [(0, 0, 0)])
        with self.assertRaises(Invalid):
            source.verify_lines(groups, messages[:1], [(0, 0, 0)])

    def test_entire_image_literal_search(self):
        value = (BUS + 4).to_bytes(4, "little")
        self.assertEqual(dispatch.refs(Image(b"abc" + value + b"z" + value), 4), {3, 8})

    def test_temporary_speaker_must_be_dismissed_in_same_scene(self):
        sets = [dict(untraced=[]) for _ in range(49)]
        sets[48] = dict(untraced=list(range(10)), starts=[10],
                        review=dict(possible_if_global_zero=list(range(8)), scene_candidates=["scene20.op02"]))
        scenes = [dict(id=f"scene{i:02}", quests=[] if i in (1, 13) else [1]) for i in range(21)]
        for source_id, target_id, indices in ((1, 0, [3]), (13, 12, [50, 51, 53, 54, 55])):
            scenes[target_id]["events"] = [dict(index=i, cue=i) for i in range(56)]
            scenes[source_id]["events"] = [dict(index=i, cue=r) for i, r in enumerate(indices)]
        changed = deepcopy(scenes)
        changed[13]["events"][0]["cue"] += 1
        with self.assertRaises(Invalid):
            dispatch.equivalent_commands(changed)
        ops = [dict(kind="other") for _ in range(11)]
        ops[2] = dict(kind="spawn-and-focus", sprite=63, group=48)
        ops[10] = dict(kind="actor-dismissal", sprite=63, handler="cc03", index=10)
        scenes[20]["events"] = ops
        report = dispatch.classify(deepcopy(sets), scenes)
        self.assertEqual(report["excluded_by_dispatch"], {"actor-dismissed": 8, "no-selector": 2})
        for change in ({1: dict(kind="dialogue", group=48)}, {10: dict(sprite=64)}, {10: dict(handler="changed")}):
            altered = deepcopy(scenes)
            for i, updates in change.items():
                altered[20]["events"][i].update(updates)
            with self.assertRaises(Invalid):
                dispatch.classify(sets, altered)


if __name__ == "__main__":
    unittest.main()
