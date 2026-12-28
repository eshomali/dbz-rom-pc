"""Synthetic camera, overlay and tile checks. No cartridge or installed packs required."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools.audit import r2_layers as fields
from tools.audit.readiness_layers import ORDER
from tools.inventory.rom import BUS, Image, Invalid


def properties(**values):
    return [dict(name=k, value=v) for k, v in values.items()]


def grid(tile=1, rate=1):
    layer = dict(type="tilelayer", width=31, height=20, data=[tile] * 620,
                 properties=properties(priority=3, bg=0, scroll_rate_x=rate))
    return dict(tilewidth=8, tileheight=8, width=31, height=20, layers=[layer],
                properties=properties(world_w_px=248, world_h_px=160, camera_max_x=8, camera_max_y=0))


class FieldLayers(unittest.TestCase):
    def test_new_edge_cells_and_missing_chunks(self):
        data = bytearray(2560)
        struct.pack_into("<I", data, 24, BUS + 64)
        struct.pack_into("<BB", data, 84, 3, 1)
        struct.pack_into("<I", data, 92, BUS + 128)
        struct.pack_into("<II", data, 128, 0, 2048)
        struct.pack_into("<HH", data, 136, 0xc01, 900)
        cells = [0, 0xc0000002, 0] + [1]*30 + [0]
        def verify():
            fields.check_grid(Image(bytes(data)), 0, 0, dict(cells=cells), 34, 1, 31, 0, 2)
        verify()
        cells[-1] = 1
        with self.assertRaises(Invalid):
            verify()

    def test_special_screen_is_independent_of_world_width(self):
        data = bytearray(0x5000)
        struct.pack_into("<I", data, 24, BUS + 64)
        struct.pack_into("<I6iI", data, 64, BUS + 0x4fcd, 512, 512, -2048, 9216, -128, 256, BUS + 128)
        struct.pack_into("<II", data, 128, 0, 2048)
        struct.pack_into("<H", data, 136 + 2 * 1023, 0xc01)
        expected = fields.wrap_layer(Image(bytes(data)), 0, 0, 2)
        self.assertEqual(expected["cells"][-1], 0xc0000002)
        out = grid()
        layer = out["layers"][0]
        layer.update(width=32, height=32, data=[1]*1023 + [0xc0000002],
                     properties=properties(priority=3, bg=0, kind="wrap",
                                           scroll_rate_x=0.5, scroll_rate_y=0.5,
                                           scroll_offset_x_px=-2, scroll_offset_y_px=9,
                                           velocity_x_px_per_frame=-0.125, velocity_y_px_per_frame=0.25))
        self.assertEqual(fields.describe(out, (248, 160))[0][0], expected)
        layer["width"] = 31
        with self.assertRaises(Invalid):
            fields.describe(out, (248, 160))
        with self.assertRaises(Invalid):
            fields.wrap_layer(Image(bytes(data)), 0, 0, 1)
        for k in (64, 72, 92, 132):
            bad = data.copy()
            bad[k] ^= 1
            with self.assertRaises(Invalid):
                fields.wrap_layer(Image(bytes(bad)), 0, 0, 2)

    def test_wfz_literal_repeat_and_malformed_back_reference(self):
        def packed(bits):
            bits += "0" * (-len(bits) % 32)
            return Image(struct.pack("<II", 1, 2048) + b"".join(
                struct.pack("<I", int(bits[i:i+32], 2)) for i in range(0, len(bits), 32)))
        def gamma(n):
            digits = bin(n)[3:]
            return "".join(bit + ("1" if i+1 < len(digits) else "0") for i, bit in enumerate(digits))
        run = "01" + gamma(2) + gamma(2047)
        stop = "0" * 12
        self.assertEqual(fields.screen(packed("11" + run + stop), 0), bytes([1])*2048)
        for bad in (run + stop, "11" + stop, "1111" + run + stop):
            with self.assertRaises(Invalid):
                fields.screen(packed(bad), 0)

    def test_audit_requires_all_screens_and_original_atlas(self):
        row = dict(area=6, special=[0, 1, 2, 3], mounted_bgs=[0, 1, 2, 3], map_matches=True, edited=False)
        report = dict(fields=[row], alternates=[], totals=dict(mounted_screens=45, alternates=9, alternate_screens=1))
        with self.assertRaises(Invalid):
            fields.require_wrap(report)
        report["totals"]["mounted_screens"] = 46
        row["edited"] = True
        with self.assertRaises(Invalid):
            fields.require_wrap(report)
        row["edited"] = False
        fields.require_wrap(report)
        report["totals"]["alternate_screens"] = 0
        with self.assertRaises(Invalid):
            fields.require_wrap(report)

    @patch.object(fields, "AREAS", 4096)
    @patch.object(fields, "tiles", return_value={})
    def test_complete_wrap_overlay_checks_cells_blend_and_override(self, tiles):
        data = bytearray(0x5800)
        struct.pack_into("<I", data, 4096 + 6 * 56 + 44, BUS + 64)
        struct.pack_into("<I", data, 64, BUS + 84)
        struct.pack_into("<HBB", data, 84, 0x241, 10, 6)
        struct.pack_into("<HH", data, 92, 9, 1)
        for bg in range(4):
            layer = 256 + 64 * bg
            struct.pack_into("<I", data, 104 + 4 * bg, BUS + layer)
            struct.pack_into("<I6iI", data, layer, BUS + 0x4fcd, 0, 0, 0, 0, -128, 256, BUS + 512)
        struct.pack_into("<II", data, 512, 0, 2048)
        image = Image(bytes(data))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            loc = "maps/l2_006/"
            def write(pack, name, value):
                path = root / pack / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))
            for name in ORDER:
                write(name, "pack.json", dict(id=name, revision=1, inputs=["mock"]))
            write("legacy-two", loc+"tiles.tsj", dict(tilecount=1))
            write("legacy-two", loc+"tiles.png", {})
            write("legacy-two", loc+"collision.json", dict(width=31, height=20))
            base = grid()
            base["layers"] = []
            write("legacy-two", loc+"map.json", base)
            row = fields.room(fields.Layers(root), image, 6)
            self.assertEqual((row["decoded_bgs"], row["mounted_bgs"]), ([0, 1, 2, 3], []))
            trial = grid()
            trial["properties"] += properties(bldcnt=0x241, blend_eva=10, blend_evb=6)
            trial["layers"] = [dict(type="tilelayer", width=32, height=32, data=[1]*1024,
                properties=properties(bg=bg, priority=3, kind="wrap", scroll_rate_x=0, scroll_rate_y=0,
                                      velocity_x_px_per_frame=-0.125, velocity_y_px_per_frame=0.25))
                for bg in reversed(range(4))]
            write("legacy-travel", loc+"map.json", trial)
            self.assertEqual(fields.room(fields.Layers(root), image, 6)["mounted_bgs"], [0, 1, 2, 3])
            write("legacy-two-overrides", loc+"map.json", base)
            self.assertEqual(fields.room(fields.Layers(root), image, 6)["mounted_bgs"], [])
            trial["layers"][1]["data"][64] = 0
            write("legacy-travel", loc+"map.json", trial)
            with self.assertRaises(Invalid):
                fields.room(fields.Layers(root), image, 6)
            trial["layers"].pop(1)
            write("legacy-travel", loc+"map.json", trial)
            with self.assertRaises(Invalid):
                fields.room(fields.Layers(root), image, 6)

    @patch.object(fields, "AREAS", 0)
    def test_only_chunk_layers_participate_in_alpha(self):
        data = bytearray(0x5700)
        def ptr(offset, dest):
            struct.pack_into("<I", data, offset, BUS + dest)

        ptr(44, 64)
        ptr(64, 84)
        struct.pack_into("<HBB", data, 84, 0x241, 10, 6)
        struct.pack_into("<HH", data, 92, 9, 1)
        for bg in range(4):
            layer = 256 + bg * 64
            ptr(104 + 4 * bg, layer)
            ptr(layer, 0x56a1 if bg < 2 else 0x4fcd)
            struct.pack_into("<IIII", data, layer + 4, 512, 1024, 10240, 0)
            data[layer + 20:layer + 22] = b"\x01\x01"
            ptr(layer + 24, 1024)
        size, scroll, effects, blend = fields.header(Image(bytes(data)), 0)
        self.assertEqual((size, effects, blend), ((248, 160), [2, 3], (0x241, 10, 6)))
        self.assertEqual(sorted(scroll), [0, 1])
        struct.pack_into("<H", data, 84, 0x441)  # Only a special effect is targeted underneath.
        self.assertEqual(fields.header(Image(bytes(data)), 0)[3], fields.OPAQUE)

    def test_whole_tile_shift_and_fractional_scroll(self):
        raw, _ = fields.describe(grid(), (248, 160))
        converted, _ = fields.describe(grid(rate=0.5), (248, 160))
        raw[0]["cells"][1] = converted[0]["cells"][0] = 0x80000001
        converted[0]["scroll"] = (512, 1024, 2048, 0)
        source = {0: (512, 1024, 10240, 0)}
        self.assertEqual(fields.compare(raw, converted, source, 31, 20), 600)
        converted[0]["cells"][0] = 1
        with self.assertRaises(Invalid):
            fields.compare(raw, converted, source, 31, 20)

    def test_camera_edge_and_duplicate_properties(self):
        for invalid in (grid(rate=2), grid(rate=-1), grid(rate=0.1)):
            with self.assertRaises(Invalid):
                fields.describe(invalid, (248, 160))
        duplicate = grid()
        duplicate["properties"] += properties(camera_max_x=8)
        with self.assertRaises(Invalid):
            fields.describe(duplicate, (248, 160))

    @patch.object(fields, "header", return_value=((248, 160), {0: (512, 1024, 0, 0)}, [], fields.OPAQUE))
    @patch.object(fields, "tiles", return_value={})
    def test_training_alias_and_effective_preview(self, tiles, header):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = "maps/legacy_training/"
            def write(pack, file, data):
                target = root / pack / file
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(data))

            for name in ORDER:
                write(name, "pack.json", dict(id=name, revision=1, inputs=["mock"]))
            write("legacy-one", path + "map.json", grid())
            write("legacy-one", path + "collision.json", dict(width=31, height=20))
            for file in ("tiles.png", "tiles.tsj"):
                write("legacy-one", path + file, {})
            write("legacy-two", "maps/l2_000/map.json", grid())
            corrected = grid(rate=0.5)
            write("legacy-travel", "maps/l2_000/map.json", corrected)
            self.assertTrue(fields.room(fields.Layers(root), None, 0)["reimport"])
            write("legacy-travel", path + "map.json", corrected)
            self.assertTrue(fields.room(fields.Layers(root), None, 0)["map_matches"])
            write("legacy-one-overrides", path + "map.json", grid(2))
            self.assertTrue(fields.room(fields.Layers(root), None, 0)["reimport"])
            write("legacy-travel-overrides", path + "map.json", grid(3))
            write("legacy-two-overrides", path + "map.json", grid(4))
            row = fields.room(fields.Layers(root), None, 0, root)
            self.assertFalse(row["map_matches"])
            self.assertEqual(row["owners"]["map.json"], "legacy-two-overrides")
            page = (root / "000.html").read_text(encoding="utf8")
            self.assertIn('"cells":[4,4,4,4', page)
