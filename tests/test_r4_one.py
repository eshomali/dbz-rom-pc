"""Synthetic controls for source actor decoding, alignment and marker playback."""
import json
import struct
import unittest

from tools.audit import r4_one as review, route
from tools.inventory.rom import BUS, Image, Invalid


class OriginalCast(unittest.TestCase):
    def test_decode_tile_order_flip_and_transparency(self):
        blob = bytearray(80)
        struct.pack_into("<hhHHHxxI", blob, 0, -8, -24, 16, 8, 0x802, BUS + 16)
        blob[16] = 0x21
        blob[48] = 0x32
        palette = [(n, 0, 0) for n in range(16)]
        frame, anchor = review.decode(Image(blob), 0, palette)
        self.assertEqual(anchor, (-8, -24))
        self.assertEqual([frame.getpixel((x, 0))[0] for x in (15, 14, 7, 6)], [1, 2, 2, 3])
        self.assertEqual(frame.getpixel((0, 0))[3], 0)
        blob[8] = 8
        with self.assertRaises(Invalid):
            review.decode(Image(blob), 0, palette)

    def test_route_markers_match_each_placement(self):
        markers = {
            "i.battle.road": 1000, "i.rescue.home": 1033, "i.city.home": 1065,
            "i.ship": 1051, "i.rage": 1063, "i.detour.nest": 1082,
            "i.detour.sail": 1007, "i.detour.sue": 1008, "i.detour.pet": 1106,
            "i.detour.lab": 1013, "i.detour.west": 1069, "i.detour.east": 1072,
            "i.detour.north": 1072, "i.spirit.guide": 1004,
        }
        routes = review.r4_sources.routes(True, cameos=True)
        actual = {r["goal"]: r["installed"] for r in routes if r["goal"] in markers}
        self.assertEqual(markers, actual)
        self.assertFalse(any(r["combat"] for r in routes if r["goal"] in markers))
        old = {r["goal"]: r["installed"] for r in review.r4_sources.routes(True)}
        self.assertEqual([old[k] for k in ("i.rescue.home", "i.detour.lab", "i.ship")], [196, 32, 157])

    def test_afterlife_checkpoint_uses_kami(self):
        anchors = {r["goal"]: r for r in review.r4_sources.routes(True, cameos=True)}
        self.assertEqual(anchors["i.yemma"]["installed"], 1057)
        self.assertIn("Kami", anchors["i.yemma"]["label"])
        self.assertEqual(anchors["i.revive"]["installed"], 1057)
        cast = (route.SOURCE / "encounters.rs").read_text(encoding="utf-8")
        self.assertIn('Some(57) => "Kami"', cast)
        self.assertIn('Some(59) => "King Yemma"', cast)

    def test_wrong_body_or_staged_draw_cannot_confirm_live_marker(self):
        rooms = {r["goal"]: r["room"] + 1 for r in review.r4_sources.routes(True, cameos=True)}
        rows = [dict(goal=goal, room=rooms[goal], role="marker", era=True, probe=False, stage=1, sheet=1000+i, frame=0)
                for goal, i in review.MARKERS.items()]
        def log():
            return "".join("R4 draw " + json.dumps(r) + "\n" for r in rows) + "test result: ok."
        self.assertEqual(len(review.runtime(log())), 13)
        target = next(r for r in rows if r["goal"] == "i.ship")
        for field, value in [("probe", True), ("sheet", 157), ("stage", 2), ("frame", 4), ("era", False), ("room", 0)]:
            old = target[field]
            target[field] = value
            with self.assertRaises(Invalid):
                review.runtime(log())
            target[field] = old
        with self.assertRaises(Invalid):
            review.runtime(log() + "FAILED")
