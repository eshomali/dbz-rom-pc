"""Synthetic pack checks for the Phase 8A Buu inventory."""
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.audit import third
from tools.inventory.rom import Invalid


class BuuAuditTests(unittest.TestCase):
    def test_field_graphics_use_the_engine_offset_and_dynamic_fighters(self):
        self.assertEqual(third.graphic(306, {297}), ("sprite=297", True))
        self.assertEqual(third.graphic(1, {1}), ("dynamic character=0", True))
        self.assertFalse(third.graphic(40, {40})[1])

    def test_area_variants_do_not_multiply_shared_placements(self):
        area = dict(key="2-1", maps=["a", "b"], objects=1)
        first = dict(key="2-1", variant=1, objects=[{"id": 1}])
        other = dict(first, key="2-2", objects=[])
        second = dict(first, variant=2)
        with patch.object(third, "read", return_value={"areas": [other, first, second]}):
            self.assertEqual(third.objects(None, area, {"a", "b"}), first["objects"])
            second["objects"] = [{"id": 2}]
            with self.assertRaisesRegex(Invalid, "differs"):
                third.objects(None, area, {"a", "b"})

    def test_gate_keeps_location_and_condition_distinct_from_its_handler(self):
        obj = dict(type="script_trigger", activation={"mode": "button"},
                   rect=dict(x=1, y=2, w=8, h=16), condition={"script": "test"})
        match = third.GATE.search("run_event(518, 3, 100, 1)")
        sites = {"door": [("2-1.0.1", obj)]}
        code = {"test": "get_flag(10) && not_flag(9)"}
        row = third.gate_row("door", match, sites, code)
        self.assertEqual(row[:3], ("gate", "2-1.0.1", "linked"))
        self.assertIn("Kid Trunks level=100 rect=1,2,8,16", row[3])
        self.assertIn("reads=9,10", row[3])
        self.assertEqual(row[4], "door s518")
        for locations in ({}, {"door": sites["door"] * 2}):
            with self.assertRaisesRegex(Invalid, "one object"):
                third.gate_row("door", match, locations, code)

    def test_display_does_not_prove_collectible_acquisition(self):
        source = {("exhibit", 61): {("519", "case")}, ("equipment", 61): {("shop", "vendor")}}
        with patch.object(third, "catalog", return_value=[(61, {"slot": "body", "required_level": 70})]):
            display, supply, gear = third.items(None, source)
        self.assertEqual(display[:3], ("collectible", "61", "review"))
        self.assertEqual(supply[2], "installed")
        self.assertEqual(gear[2], "linked")
        self.assertEqual(gear[4], "vendor")

    def test_comments_and_dialogue_cannot_create_gates(self):
        entry = dict(id="s001", purpose="dialog", file="scripts/events/s001.rhai")
        code = '// run_event(517, 1, 10)\n#{say: "run_event(518, 1, 11)"}\nrun_event(517, 0, 12)'
        with patch.object(third, "read", return_value={"events": [entry], "inline": []}):
            with patch.object(Path, "read_text", return_value=code):
                (_, _, filtered), = third.scripts(Path("."))
        self.assertEqual(third.GATE.findall(filtered), [("517", "0", "12")])


if __name__ == "__main__":
    unittest.main()
