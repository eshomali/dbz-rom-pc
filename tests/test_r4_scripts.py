"""Synthetic III dispatcher and selector evidence, independent of installed assets."""

import json
import unittest
from unittest.mock import patch

from tools.audit import r4_scripts as scripts
from tools.inventory.rom import Invalid
from tests.r4_script_variants import prefix


def row(event, args, gfx, *, p=(0, 0, 0, 0), g=(0, 0, 0, 0), leader=2, op=53, **kw):
    return dict(dict(event=event, frame=1, area=[1, 2, 1], probe=False, op=op, args=args,
                     target=70, gfx=gfx, params=list(p), globals=list(g), leader=leader,
                     forms=list(range(8))), **kw)


class DynamicReferences(unittest.TestCase):
    def setUp(self):
        self.forms = {i: dict(character=i, gfx=gfx) for i, gfx in
                      enumerate([120, 110, 123, 269, 280, 126, 284, 102])}

    def test_all_sites_are_distinct_including_same_frame_pairs(self):
        examples = [
            row(13, [115, 1, 2], 115, p=(4, 0, 0, 0), g=(0, 0, 115, 0), leader=4),
            row(435, [269, 232, 424], 269, p=(269, 0, 0, 0)),
            row(437, [123, 112, 184], 123, p=(123, 0, 0, 0), leader=3),
            row(439, [4, 112, 184], 269, p=(4, 0, 0, 0)),
            row(467, [110, 58, 473], 110, g=(110, 269, 0, 0)),
            row(467, [269, 72, 473], 269, g=(110, 269, 0, 0)),
            row(501, [269, 1, 2], 269, p=(126, 32, 2, 2), g=(0, 0, 269, 0), probe=True),
            row(501, [5, 126], 126, op=157, p=(5, 126, 126, 0), g=(127, 128, 2, 1)),
            row(502, [269, 1, 2], 269, p=(123, 269, 126, 32), probe=True),
            row(502, [3, 126], 126, op=78, p=(3, 4, 126, 32), g=(127, 128, 1, 248)),
            row(502, [3, 127], 127, op=78, p=(3, 4, 127, 32), g=(127, 128, 0, 248)),
            row(502, [3, 128], 128, op=78, p=(3, 4, 128, 32), g=(127, 128, 0, 248)),
            row(503, [4, 1, 2], 269, p=(3, 4, 126, 32)),
            row(504, [3, 1, 2], 123, p=(3, 4, 127, 32)),
            row(504, [4, 1, 2], 269, p=(3, 4, 127, 32)),
            row(512, [8, 1, 2], 102, g=(8, 0, 0, 0)),
            row(514, [280, 1, 2], 280, leader=4, g=(280, 1, 2, 0)),
        ]
        self.assertEqual([scripts.selected(r, self.forms) for r in examples], list(scripts.rules()))

    def test_wrong_target_or_missing_partner_is_not_success(self):
        for r in (row(439, [4, 1, 2], 123, p=(4, 0, 0, 0)),
                  row(467, [110, 72, 473], 110, g=(110, 110, 0, 0)),
                  row(501, [7, 126], 126, op=157, p=(7, 126, 126, 0), g=(0, 0, 0, 1)),
                  row(502, [3, 126], 126, op=78, p=(3, 4, 126, 32), g=(127, 128, 1, 248), target=-1),
                  row(502, [3, 128], 128, op=78, p=(3, 4, 128, 32), g=(127, 128, 1, 248)),
                  row(503, [4, 1, 2], 269, p=(4, 4, 126, 32)),
                  row(512, [1, 1, 2], 120, leader=0, g=(1, 0, 0, 0)),
                  row(514, [123, 1, 2], 123, leader=3, g=(123, 0, 0, 0))):
            with self.subTest(r=r), self.assertRaises(Invalid):
                scripts.selected(r, self.forms)

    def test_routes_and_probes_never_substitute_for_each_other(self):
        link = dict(script="s439", action="spawn_actor", file_line=31, sheets=[260], routes=[], probes=[])
        native = dict(forms=self.forms, unresolved=[{}])
        example = row(439, [4, 112, 184], 269, p=(4, 0, 0, 0), probe=True)
        with patch.object(scripts, "resolve", return_value={(439, 24): link}):
            result = scripts.audit(None, native, ["noise", "R4 script " + json.dumps(example)])
        self.assertEqual(result["routes"], 0)
        self.assertEqual(result["probes"], 1)
        self.assertEqual(native["unresolved"], [])
        self.assertEqual(link["probes"], [example])

    def test_wrong_form_id_fails_before_clearing_pending(self):
        link = dict(script="s501", action="set_char_form", file_line=149, sheets=[117], routes=[], probes=[],
                    destinations=[dict(character=5, gfx=126, form=31)])
        native = dict(forms=self.forms, unresolved=[{"line": 149}])
        example = row(501, [5, 126], 126, op=157, p=(5, 126, 126, 0), g=(127, 128, 2, 1), target=36)
        with patch.object(scripts, "resolve", return_value={(501, 149): link}), self.assertRaises(Invalid):
            scripts.audit(None, native, ["R4 script " + json.dumps(example)])
        self.assertTrue(native["unresolved"])

    def test_replay_cut_is_exact(self):
        self.assertEqual(prefix("A2,N8,R4", 9), "A2,N7")
        self.assertEqual(prefix("A2,N8,R4", 10), "A2,N8")
        with self.assertRaises(ValueError):
            prefix("A2,N8,R4", 15)


if __name__ == "__main__":
    unittest.main()
