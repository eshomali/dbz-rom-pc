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
