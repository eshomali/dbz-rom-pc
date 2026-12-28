"""Synthetic dispatcher and provenance contracts independent of mounted files."""
import unittest

from tools.audit import r2_triggers as triggers
from tools.inventory.rom import Invalid


class TriggerAudit(unittest.TestCase):
    def setUp(self):
        self.obj = dict(type="script_trigger", list=dict(list=0, index=0),
                        script="inline_A", condition={"flag_clear": 6},
                        activation=dict(mode="button", button="A", facing="left"),
                        rect=dict(x=3, y=4, w=5, h=7))
        self.hit = dict(id="1-7.0.0", activated=True, present=True, absent=True,
                        rect=[3, 4, 8, 11], callback="inline_A", key=1, dir=2, altitude=0,
                        flags=[-6], negative_flags=[6], point=[7, 10], outside_rejected=True,
                        key_required=True, facing_required=True)

    def test_exact_object_button_and_flag(self):
        self.assertTrue(triggers.dispatch(self.obj, self.hit))
        for key, val in [("dir", 1), ("callback", "other"), ("key", 0), ("point", [8, 10]),
                         ("negative_flags", [-6]), ("flags", [6]), ("absent", False),
                         ("present", False), ("outside_rejected", False), ("key_required", False),
                         ("constructed", True), ("facing_required", False)]:
            with self.subTest(key=key), self.assertRaises(Invalid):
                triggers.dispatch(self.obj, dict(self.hit, **{key: val}))

    def test_loading_cannot_substitute_for_activation(self):
        self.assertFalse(triggers.dispatch(self.obj, dict(self.hit, activated=False)))

    def test_labels_and_exclusive_altitude(self):
        obj = dict(self.obj, type="message_trigger", message=dict(id=23, value=8),
                   activation=dict(mode="touch_altitude", z_min=0, z_max=12))
        hit = dict(self.hit, key=0, dir=0, altitude=6, bounds_rejected=True, callback="label:23:8")
        self.assertTrue(triggers.dispatch(obj, hit))
        for bad in [dict(hit, bounds_rejected=False), dict(hit, altitude=0), dict(hit, callback="label:23:9")]:
            with self.assertRaises(Invalid):
                triggers.dispatch(obj, bad)

    def test_only_identical_duplicate_before_the_target(self):
        copy = dict(self.obj, list=dict(list=0, index=15))
        self.assertTrue(triggers.same_activation(self.obj, copy))
        for other in (dict(copy, script="other"), dict(copy, condition={"always": True}),
                      dict(copy, activation={"mode": "touch"}), dict(copy, list=dict(list=1, index=15))):
            self.assertFalse(triggers.same_activation(self.obj, other))

    def test_trigger_constructor_is_not_an_actor_constructor_or_comment(self):
        code = ('// spawn_trigger_force(3);\nspawn_map_object_force(3);\n'
                'say: "spawn_trigger_force(4)"\nspawn_trigger_force(2);')
        self.assertEqual(triggers.constructors("1-7", [self.obj], lambda _: code), {2: ["inline_A"]})

    def test_event_ownership_does_not_execute_a_story(self):
        db = {"inline_A": 'run_event(8); // give_item(1)\n', "s008": 'show_boss_bar(1); give_equipment(1);'}
        effect = triggers.consequences(self.obj, db.__getitem__)
        self.assertEqual(effect["calls"], ["s008"])
        self.assertEqual(set(effect["follow_up"]), {"R3", "R5", "R6"})
        self.assertNotIn("give_item", effect["operations"])

    def test_unrecognized_activation_and_duplicate_receipts_fail(self):
        with self.assertRaises(Invalid):
            triggers.inputs({"mode": "unknown", "fn": "new"})
        line = 'probe {"id":"a","variant":1}'
        with self.assertRaises(Invalid):
            triggers.records([line, line], "probe ", ["id", "variant"])


if __name__ == "__main__":
    unittest.main()
