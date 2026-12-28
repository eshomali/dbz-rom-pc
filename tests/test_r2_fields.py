"""Native field evidence must distinguish aliases, variants and scene stops."""
import json
import unittest

from tools.audit.r2_fields import loaded_layouts, verdict
from tools.audit.readiness_cases import ADAPTED, ALT, PLAY, UNUSED
from tools.inventory.rom import Invalid


class FieldTests(unittest.TestCase):
    def test_aliases_and_variants(self):
        a = dict(owners=[["1-1",1],["1-2",1]], camera_max=[100,90], props=2)
        b = dict(a, owners=[["1-2",2]])
        layouts = {"a":a, "b":b}
        def line(room, variant, key, **changes):
            row = dict(area=room, variant=variant, map=key, camera=[100,90],
                       props=2, triggers=[1,2])
            row.update(changes)
            return "R2 layoutIII " + json.dumps(row)
        rows = [line("1-1",1,"a"), line("1-2",1,"a"), line("1-2",2,"b")]
        self.assertEqual(len(loaded_layouts(rows,layouts)),3)
        for tail in [[],rows[:1],[line("1-2",2,"a")],[line("1-2",2,"b",props=1)],
                     [line("1-2",2,"b",camera=[0,0])],[line("1-2",2,"b",triggers=[1,1])]]:
            with self.assertRaises(Invalid):
                loaded_layouts(rows[:2] + tail, layouts)

    def test_waypoints_and_blocked_records(self):
        b = dict(status="cleared", case={}, arrival=[1,3,1,80,40])
        self.assertEqual(verdict(dict(id=1, branch=b))[0], PLAY)
        self.assertEqual(verdict(dict(id=120, branch=b))[0], ADAPTED)
        b["case"]["end"] = [1,3,1,96,40]
        self.assertEqual(verdict(dict(id=1, branch=b))[0], ALT)
        self.assertEqual(verdict(dict(id=1, exception="disabled"))[0], UNUSED)
        with self.assertRaises(Invalid):
            verdict(dict(id=1, branch=dict(b,status="untriggered")))
        with self.assertRaises(Invalid):
            verdict(dict(id=1, observations=[dict(status="escape",phase="early")]))
