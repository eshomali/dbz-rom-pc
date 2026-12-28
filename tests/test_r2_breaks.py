"""A prop must break via its actual damage mask and reload under its own condition."""
import unittest

from tools.audit.r2_breaks import check_pair, observations, source
from tools.inventory.rom import Invalid


class Props(unittest.TestCase):
    def setUp(self):
        self.obj = dict(condition=dict(flag_clear=76), prop=2, param_a=3, hits=32,
                        on_break=dict(script="fixture"))
        self.lines = [f"R2 propIII sample@1 {i} 2 3 32 fixture 1 76 1 0 1 1 0 0 1 {80-i} {80-i} 0"
                      for i in (0, 1)]
        self.pair = list(observations(self.lines).values())

    def test_durability_is_independent_from_attack_mask(self):
        self.assertEqual(source(self.obj)["durability"], 3)
        self.assertEqual(check_pair("row", self.obj, self.pair), [])
        for mismatch in (dict(hits=3), dict(param_a=32), dict(condition=dict(always=True))):
            with self.assertRaises(Invalid):
                check_pair("row", dict(self.obj, **mismatch), self.pair)

    def test_missing_or_changed_outcomes_remain_open(self):
        for change in (dict(set=0), dict(open=0), dict(calls=2), dict(reloaded=1),
                       dict(after=74), dict(removed=0), dict(busy=1)):
            self.assertTrue(check_pair("row", self.obj, [self.pair[0], dict(self.pair[1], **change)]))
        self.assertTrue(check_pair("row", self.obj, [{}, self.pair[1]]))

    def test_no_callback_requires_reload(self):
        obj = dict(self.obj, condition=dict(always=True), on_break=None)
        pair = [dict(p, flag=0, set=0, calls=0, callback="-", reloaded=1) for p in self.pair]
        self.assertEqual(check_pair("row", obj, pair), [])
        pair[-1]["reloaded"] = 0
        self.assertTrue(check_pair("row", obj, pair))

    def test_boundaries_and_switches_need_their_own_result(self):
        obj = dict(self.obj, condition=dict(flag_clear=140), on_break=dict(script="inline_0x0808DB74"))
        pair = [dict(p, flag=140, callback="inline_0x0808DB74", open=0) for p in self.pair]
        self.assertEqual(check_pair("boundary", obj, pair), [])
        pair[1]["open"] = 1
        self.assertIn("removal or walk collision", check_pair("boundary", obj, pair))
        obj = dict(self.obj, condition=dict(always=True), on_break=dict(event="s413"))
        pair = [dict(p, flag=0, callback="s413", set=0, switch=2, reloaded=1) for p in self.pair]
        self.assertEqual(check_pair("switch", obj, pair), [])
        pair[1]["switch"] = 1
        self.assertIn("switch state", check_pair("switch", obj, pair))

    def test_conditional_prop_depends_on_inventory_after_callback(self):
        obj = dict(self.obj, condition=dict(script="inline_0x080829F8"))
        pair = [dict(p, flag=243, set=0, item69=1, reloaded=0) for p in self.pair]
        self.assertEqual(check_pair("denied", obj, pair), [])
        pair[0]["item69"] = 0
        self.assertIn("unexpected reload", check_pair("denied", obj, pair))

    def test_reject_bad_log_lines(self):
        for logs in (self.lines * 2, [self.lines[0][:-2]], [self.lines[0].replace("32", "x")]):
            with self.assertRaises(Invalid):
                observations(logs)
