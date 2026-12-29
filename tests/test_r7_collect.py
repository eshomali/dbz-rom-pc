"""Match the runtime stat tables to the private source audit when available."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

from tools.audit import optional, route, r7_second


class StatTables(unittest.TestCase):
    def setUp(self):
        text = (route.SOURCE / "collect.rs").read_text(encoding="utf8")
        self.stops = optional._stops(text)
        dispatch = text.split("fn item(", 1)[1].split("_ => return None", 1)[0]
        self.items = {}
        for flags, item in re.findall(r"([0-9 |]+) => (\d+),", dispatch):
            for flag in flags.split("|"):
                self.assertNotIn(int(flag), self.items)
                self.items[int(flag)] = int(item)

    def test_legacy_pages_and_counts(self):
        legacy = optional._stops((route.SOURCE / "optional.rs").read_text(encoding="utf8"))
        self.assertEqual(len(legacy), 52)
        self.assertFalse(legacy.keys() & self.stops.keys())
        self.assertEqual(list(self.stops), [*range(244, 272), 1190, 190])
        self.assertEqual(self.items.keys(), self.stops.keys())
        self.assertEqual(Counter((self.items[i] - 2) // 3 for i in range(244, 272)), {0: 12, 1: 7, 2: 9})
        self.assertEqual([self.items[i] for i in (263, 265, 1190, 190)], [9, 2, 7, 4])

    @unittest.skipUnless(os.getenv("WF_R7_SECOND_REPORT"), "requires private r7_second audit report and maps")
    def test_source_positions_and_installed_collision(self):
        data = json.loads(Path(os.environ["WF_R7_SECOND_REPORT"]).read_bytes())["inventory"]
        for row in data["stat_locations"]:
            flag = row["flag"]
            self.assertEqual(self.stops[flag], {"area": row["area"], "xy": row["xy"]})
            self.assertEqual(self.items[flag], row["item"])
        self.assertEqual([r["flag"] for r in data["stat_locations"]], list(range(244, 272)))
        for flag, room in ((1190, 172), (190, 322)):
            drop, = [d for d in data["indexed_drops"] if d["area"] == room]
            source = r7_second.CONTENT / f"legacy-two/maps/l2_{room:03}/source.json"
            actor = json.loads(source.read_bytes())["actors"][drop["enemy_slot"]]
            self.assertEqual((actor["kind"], actor["class"]), ("enemy", drop["enemy_class"]))
            self.assertEqual(self.stops[flag], {"area": room, "xy": actor["at"]})
            self.assertEqual(self.items[flag], drop["item"])
        for flag, stop in self.stops.items():
            name = f"l2_{stop['area']:03}"
            paths = [r7_second.CONTENT / f"legacy-two/maps/{name}/collision.json"]
            if stop["area"] in (15, 103):
                paths.append(r7_second.CONTENT / f"legacy-travel/maps/{name}_late/collision.json")
            for path in paths:
                data = json.loads(path.read_bytes())
                w, h = data["width"], data["height"]
                grid = r7_second.walk(data["walk"], w, h)
                if path == paths[0]:
                    landing = r7_second.approach(grid, w, h, stop["xy"])
                    self.assertGreater(landing["stride"], 28)
                # Physical field pickups use the actor coordinates. A 16x8
                # player footprint must fit within the interaction radius.
                sx, sy = stop["xy"]
                self.assertTrue(any(grid[y*w+x] and grid[y*w+x+1]
                                    for y in range(h) if abs(8*y-sy) <= 20
                                    for x in range(w-1) if abs(8*x-sx) <= 20), (flag, path))


if __name__ == "__main__":
    unittest.main()
