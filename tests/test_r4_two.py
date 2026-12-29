"""Generated ALFE-format fixtures. No cartridge, PNG or emulator required."""

import struct
import unittest

from tools.audit import r2_layers, r4_two
from tools.inventory.rom import BUS, Image, Invalid


def fixture():
    data = bytearray(176)
    struct.pack_into("<bbBBHHI", data, 0, -2, -7, 8, 8, 0x2000, 0, BUS+32)
    struct.pack_into("<bbBBHHI", data, 12, -1, -5, 8, 8, 0x2000, 0x1000, BUS+32)
    struct.pack_into("<II", data, 32, 0, 64)
    data[40:104] = bytes(range(64))
    return Image(bytes(data))


class References(unittest.TestCase):
    def test_shared_block_dimensions_stay_bounded(self):
        image = fixture()
        self.assertEqual(r2_layers.wfz(image, 32, 64), bytes(range(64)))
        for length in (32, 2048, 4097):
            with self.assertRaises(Invalid):
                r2_layers.wfz(image, 32, length)
        with self.assertRaises(Invalid):
            r2_layers.screen(image, 32)

    def test_tile_order_and_both_mirrors(self):
        raw = bytes([1]*64 + [2]*64 + [3]*64 + [4]*64)
        for flags, corners in ((0, [1, 2, 3, 4]), (16, [2, 1, 4, 3]),
                               (32, [3, 4, 1, 2]), (48, [4, 3, 2, 1])):
            pixels = r4_two.untile(raw, 16, 16, flags)
            self.assertEqual([pixels[i] for i in (0, 15, 240, 255)], corners)
        with self.assertRaises(Invalid):
            r4_two.untile(raw, 16, 8, 0)

    def test_partial_or_unknown_record_is_not_a_frame(self):
        image = fixture()
        self.assertTrue(r4_two.frame_header(image, 0))
        self.assertTrue(r4_two.frame_header(image, 12))
        self.assertFalse(r4_two.frame_header(image, 24))

    def test_contact_sheet_retains_source_anchor_and_repeats(self):
        def decode(p):
            return r4_two.Image.new("RGBA", (8, 8), "red"), dict(record=p, origin=[p//12-2, -7], size=[8, 8])
        atlas, data = r4_two.contact({0: {"down": 0, "up": 0}}, decode)
        self.assertEqual(atlas.size, (22, 20))
        self.assertEqual(data["anchor"], [3, 8])
        self.assertEqual(data["rows"][0]["frames"][1]["at"], [13, 1])
        self.assertEqual(data["rows"][1]["frames"][0]["at"], [1, 11])

    def test_role_accounts_for_nonplacements_and_mixed_cast(self):
        self.assertEqual(r4_two.role([], [], True), ["shared direction", "no direct placement"])
        self.assertEqual(r4_two.role([], [11], False), ["fighter form", "no direct placement"])
        self.assertEqual(r4_two.role([dict(kind="npc"), dict(kind="enemy")], [], False), ["enemy", "fixed NPC"])
        with self.assertRaises(Invalid):
            r4_two.role([dict(kind="door")], [], False)

    def test_source_reference_cannot_escape_html(self):
        html = r4_two.page(dict(actors={}, substituted_cues=[
            dict(goal="<bad>", installed=1, proxy="we <test>")]))
        self.assertNotIn("<bad>", html)
        self.assertIn("we &lt;test&gt;", html)


if __name__ == "__main__":
    unittest.main()
