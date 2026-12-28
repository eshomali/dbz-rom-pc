"""Synthetic checks for interpreting II conditions and Windows traces."""
import unittest

from tools.audit import r2_levels as levels
from tools.inventory.rom import Invalid


def step(index, goal, leader, xp):
    return {"Step": index, "Objective": "ii." + goal, "Available": leader,
            "Goku XP before": xp, "Future Trunks XP before": xp, "Piccolo XP before": xp}


class RosterWindows(unittest.TestCase):
    def test_zero_conditions_are_bounded_to_known_doors(self):
        self.assertEqual(levels.zero_binding(103, 102), "same as direct exit")
        self.assertEqual(levels.zero_binding(64, 94), "after ii.city")
        self.assertEqual(levels.zero_binding(68, 86), "after ii.city")
        for pair in ((94, 64), (103, 104), (1, 19)):
            with self.assertRaises(Invalid):
                levels.zero_binding(*pair)

    def test_only_completed_milestones_and_selectable_fighters_count(self):
        gate = dict(area=28, kind="level", after="ii.return", fighter="Goku", minimum=35)
        rows = [step(1, "return", "Goku", 5950), step(2, "home", "Goku", 4960),
                step(3, "dream", "Gohan", 5950), step(4, "dende", "Goku,Gohan", 5950)]
        report = levels.window(gate, rows)
        self.assertEqual(report["first"]["shortfall"], 990)
        self.assertEqual(report["first"]["level"], 32)
        self.assertEqual(report["qualified"]["level"], 35)
        self.assertEqual(report["steps_to_qualify"], 2)
        with self.assertRaises(Invalid):
            levels.window(gate, [rows[0], step(2, "home", "Goku", -1)])

    def test_solo_and_group_trunks_labels(self):
        gate = dict(area=98, kind="level", after="ii.cargo", fighter="Future Trunks", minimum=50)
        rows = [step(1, "cargo", "Gohan", 0), step(2, "evacuate", "Kid Trunks", 12250),
                step(3, "training", "Future Trunks", 12249), step(4, "cliff", "Gohan,Trunks", 12250)]
        report = levels.window(gate, rows)
        self.assertEqual(report["first"]["shortfall"], 1)
        self.assertEqual(report["qualified"]["step"], 4)

    def test_variant_expires_on_flag_and_shares_opening(self):
        gate = dict(area=268, kind="level", after="ii.union", fighter="Piccolo", minimum=25, clear=136)
        rows = [step(1, "union", "Piccolo", 2999), step(2, "shell", "Piccolo", 2999),
                step(3, "imperfect", "Piccolo", 2999), step(4, "cure", "Piccolo", 3000)]
        self.assertEqual(levels.window(gate, rows)["status"], "practice needed")
        gate.update(area=272, fighter="Gohan", minimum=50, clear=None, after="ii.shell")
        self.assertEqual(levels.window(gate, rows)["status"], "shared opening available in 288")

    def test_missed_side_trip_guest_and_alternate_sign(self):
        gate = dict(area=173, kind="level", after="ii.ship", fighter="Piccolo", minimum=50)
        self.assertEqual(levels.window(gate, [])["status"], "deferred to postgame")
        gate.update(area=67, after="ii.report", fighter="Hercule")
        result = levels.window(gate, [])
        self.assertEqual(result["initial"] + result["drills"] * result["gain"], 50)
        gate.update(kind="alternate", paired="250.000")
        self.assertEqual(levels.window(gate, [])["paired"], "250.000")

    def test_unique_ground_edit_and_literal_flag(self):
        call = [(0, 16), (0, 8), (0, 56), (0, 32), (2, 71)]
        self.assertEqual(levels.opening(call + [(0, 5), (2, 27)], [16, 8]), ([16, 8, 56, 32], 5))
        for bad in [[], call * 2, [(2, 8)] + call[1:], call + [(2, 27)]]:
            with self.assertRaises(Invalid):
                levels.opening(bad, [16, 8])
        with self.assertRaises(Invalid):
            levels.opening(call, [56, 8])
