"""Synthetic checks plus an opt-in audit of the owner's installed Legacy II data."""
import base64
from collections import Counter
import os
from pathlib import Path
import unittest

from tools.audit import r7_second as audit, r7_second_items as items
from tools.inventory.rom import Invalid, read_image


class SecondAudit(unittest.TestCase):
    def test_variable_width(self):
        encoded = base64.b64encode(bytes([0, 128 | 32, 1]))
        self.assertEqual(audit.walk(encoded, 16, 10), bytes([1]) * 160)
        for runs in ([128], [15], [17], [128, 128, 128, 0]):
            with self.subTest(runs=runs), self.assertRaises(Invalid):
                audit.walk(base64.b64encode(bytes(runs)), 4, 4)

    def test_walkable_approach(self):
        grid = bytearray([1]) * (16 * 6)
        self.assertEqual(audit.approach(grid, 16, 6, [80, 16]),
                         dict(target=[80, 16], landing=[8, 16], stride=72))
        # A single blocked tile anywhere in the three-row strip forces a move.
        grid[1*16+9] = 0
        self.assertEqual(audit.approach(grid, 16, 6, [80, 16])["target"], [80, 24])
        self.assertEqual(audit.approach(bytes([1])*11*4, 11, 4, [40, 16])["stride"], 56)
        with self.assertRaises(Invalid):
            audit.approach(bytes(16*6), 16, 6, [80, 16])

    def test_indexed_drops_are_local(self):
        rows = [dict(slot=0, item=17), dict(slot=1, item=8), dict(slot=2, item=43)]
        self.assertEqual(items.link_drop(rows, 0)["item"], 17)
        self.assertEqual(items.link_drop(rows, 2)["item"], 43)
        self.assertIsNone(items.link_drop([], 0))
        with self.assertRaises(Invalid):
            items.link_drop(rows[::-1], 0)
        with self.assertRaises(Invalid):
            items.link_drop(rows, -1)

    def test_restore_all_join_paths(self):
        ordinary = [(79, (5,)), (98, (5, 40)), (80, (5,))]
        exception = ordinary[::2]
        for item in (46, 47, 48, 49, None):
            good, wrong = (exception, ordinary) if item == 48 else (ordinary, exception)
            self.assertEqual(audit.join_calls(item, good), good)
            for calls in (wrong, good[::-1], good[1:]):
                with self.subTest(item=item, calls=calls), self.assertRaises(Invalid):
                    audit.join_calls(item, calls)

    def test_definition_families(self):
        self.assertEqual(len(items.ROLES), 50)
        self.assertEqual([items.ROLES[n] for n in (6, 3, 9)], ["PWR +3", "STR +3", "END +3"])
        self.assertFalse(audit.inside([401, 969, 464, 1008], [432, 1016]))
        self.assertTrue(audit.inside([401, 1001, 464, 1024], [432, 1016]))

    @unittest.skipUnless(os.getenv("WF_R7_ALFE"), "requires private Legacy II image and installed packs")
    def test_supported_image(self):
        title, _, image = read_image(Path(os.environ["WF_R7_ALFE"]))
        self.assertEqual(title, "legacy2")
        report = audit.audit(image)
        data = report["inventory"]
        self.assertEqual(len(data["definitions"]), 50)
        self.assertEqual(len(data["pickups"]), 81)
        self.assertEqual(len({(r["area"], r["slot"]) for r in data["pickups"]}), 81)
        self.assertEqual(Counter(r["item"] for r in data["indexed_drops"]),
                         {43: 111, 17: 1, None: 3, 7: 1, 4: 1})
        self.assertEqual([r["flag"] for r in data["stat_locations"]], list(range(244, 272)))
        self.assertEqual([r["item"] for r in data["stat_locations"] if r["kind"] == "trigger"], [9, 2])
        self.assertEqual(report["summary"]["roles"], dict(npc=17, capsule=22, trophy=4, ring=3,
                                                         ending=1, **{"guest practice": 5}))
        self.assertEqual(report["summary"]["shifted"], 40)
        stops = {r["receipt"]: r for r in report["journal"]}
        self.assertEqual(len(stops), 52)
        self.assertEqual(stops[196]["target"], [432, 1016])
        self.assertEqual(stops[196]["landing"], [360, 1016])
        self.assertEqual(stops[221]["source"]["placements"][0]["tests"], [(20, 221), (20, 196)])
        self.assertEqual([stops[k]["source"]["actor"] for k in (212, 213, 214)], [156, 76, 121])


if __name__ == "__main__":
    unittest.main()
