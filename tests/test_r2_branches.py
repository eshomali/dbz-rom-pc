"""Synthetic native route receipts, independent of installed assets."""
import unittest

from tools.audit.r2_branches import verify, threshold
from tools.inventory.rom import Invalid


class NativeBranchTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(id=3, phase="early", source=[1, 1, 1], flags=[4, -8],
                         object=[0, 2], target=[1, 2, 0, 32, 48], facing="right")
        self.row = dict(case=self.case, activation=[12, 4, [12, 24]], status="cleared",
                        load=[1, 2, 0, 32, 48], arrival=[1, 2, 1, 48, 48, 3, 0, 0],
                        camera=[0, 0, 240, 160], last=[1, 2, 0, 32, 48])

    def test_must_match_every_source_and_state(self):
        self.assertEqual(verify([self.row], [self.case]), {3:self.row})
        for rows in [[], [self.row, self.row]]:
            with self.assertRaises(Invalid):
                verify(rows, [self.case])
        for change in [dict(object=[0,1]),dict(flags=[4]),dict(phase="return")]:
            with self.assertRaises(Invalid):
                verify([self.row], [dict(self.case, **change)])

    def test_only_actual_travel_can_clear(self):
        for change in [dict(activation=None), dict(load=None), dict(load=[1,2,0,32,47]),
                       dict(load=[2,2,0,32,48]), dict(arrival=[1,2,1,48,48,1,0,0]),
                       dict(camera=[65,0,305,160]),dict(status="unrecognized")]:
            with self.assertRaises(Invalid):
                verify([dict(self.row, **change)], [self.case])
        partial = dict(self.row, status="script active")
        self.assertNotEqual(verify([partial],[self.case])[3]["status"], "cleared")

    def test_relative_landing_does_not_relax_room_identity(self):
        self.case["relative"] = True
        verify([dict(self.row, load=[1,2,0,12,34])], [self.case])
        with self.assertRaises(Invalid):
            verify([dict(self.row, load=[1,3,0,12,34])], [self.case])

    def test_script_can_turn_only_after_first_verified_arrival(self):
        later = dict(self.row, delayed=True, before_scene=self.row["arrival"],
                     before_camera=self.row["camera"], arrival=[1,2,1,40,72,0,0,0])
        verify([later], [self.case])
        with self.assertRaises(Invalid):
            verify([dict(later, before_scene=later["arrival"])], [self.case])

    def test_script_waypoint_also_requires_final_stop(self):
        self.case["end"] = [2,3,1,60,60]
        final = dict(self.row, arrival=[2,3,1,72,84,3,0,0], last=self.case["end"])
        verify([final], [self.case])
        with self.assertRaises(Invalid):
            verify([dict(final,last=self.row["last"])], [self.case])

    def test_story_gate_requires_denials_and_upper_boundary(self):
        rows = []
        for who,level in [(0,139),(1,140),(0,141)]:
            row = dict(self.row, case=dict(self.case,leader=who,level=level),
                       actor=[who,level,False])
            if level < 141:
                row.update(status="trigger only", load=None,last=None,trace=[])
            rows.append(row)
        threshold(rows, self.case)
        for bad in [rows[:2], rows[::-1], [dict(rows[0],last=[1,2,1,0,0]),*rows[1:]]]:
            with self.assertRaises(Invalid):
                threshold(bad, self.case)
