"""Small synthetic guard checks for the private R3 evidence join."""
import json
import unittest

from tools.audit import r3
from tools.inventory.rom import Invalid


class StoryChecks(unittest.TestCase):
    def test_handoff_versions_do_not_change_replay_root(self):
        original = r3.r3_native.DIRECT
        self.assertTrue(r3.handoffs(original, original)["identical"])
        self.assertEqual(r3.handoffs(r3.PACK_DIRECT, original),
                         dict(windows=r3.PACK_DIRECT, replay=original, identical=False))
        for windows, replay in [("0" * 64, original), (original, r3.PACK_DIRECT),
                                (r3.PACK_DIRECT, r3.PACK_DIRECT), (r3.PACK_DIRECT, "0" * 64)]:
            with self.subTest(windows=windows, replay=replay), self.assertRaises(Invalid):
                r3.handoffs(windows, replay)

    def test_optional_actor_set_must_be_consistent(self):
        for key, icon, cameo in [("i.battle.road", 157, 1000), ("i.detour.nest", 0, 1082),
                                 ("i.spirit.guide", 0, 1004)]:
            r3.check_marker(key, icon, icon, False)
            r3.check_marker(key, icon, cameo, True)
            for sheet, installed in [(icon, True), (cameo, False), (cameo + 1, True)]:
                with self.subTest(key=key, sheet=sheet, installed=installed), self.assertRaises(Invalid):
                    r3.check_marker(key, icon, sheet, installed)
        for icon, sheet in [(0, 1004), (0, -1), (446, 0)]:
            with self.subTest(icon=icon, sheet=sheet), self.assertRaises(Invalid):
                r3.check_marker("other", icon, sheet, True)

    def setUp(self):
        self.goal = dict(id="i.ginyu", after="prior", room=30, icon=446)
        self.a = dict(completed=["prior"], active=["i.ginyu"], rewards=["once"], events=[],
                      leader=0, loadout=[7, 15], skills=[7, 15])
        self.b = {**self.a, "completed": ["i.ginyu", "prior"], "active": ["i.swap"], "skills": [7]}
        self.row = dict(id="i.ginyu", before=self.a, after=self.b, room=30, icon=446, leader=0)

    def test_restriction(self):
        r3.transition(self.row, self.goal, {"prior"})
        for bad in (dict(skills=[7, 15]), dict(loadout=[7]), dict(leader=1)):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                r3.transition({**self.row, "after": {**self.b, **bad}}, self.goal, {"prior"})

    def test_double_credit(self):
        for bad in (dict(rewards=[]), dict(completed=["i.ginyu", "prior", "prior"]),
                    dict(active=["i.ginyu"]), dict(completed=["prior"])):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                r3.transition({**self.row, "after": {**self.b, **bad}}, self.goal, {"prior"})

    def test_wrong_arrival(self):
        for change in (dict(room=29), dict(leader=9), dict(icon=0)):
            with self.subTest(change=change), self.assertRaises(Invalid):
                r3.transition({**self.row, **change}, self.goal, {"prior"})

    def test_classic_pairing(self):
        state = dict(party=[0], leader=0, flags=[13, 149])
        def observation(n, adjusted=None):
            return "R3 classic " + json.dumps(dict(scene=n, classic=state, guided=adjusted or state))
        log = [observation(n) for n in r3.CLASSIC]
        log += ["Event 190 in 420 ticks, leader 0, area title, credits 65, title true"] * 2
        self.assertEqual(len(r3.comparison(log)), 30)
        for bad in (log[1:], log[:-1], log[:2] + log[3:],
                    [observation(38, {**state, "party": [0, 9]})] + log[1:],
                    [observation(38, {**state, "flags": [13]})] + log[1:]):
            with self.assertRaises(Invalid):
                r3.comparison(bad)

    def test_between_objectives(self):
        saved = dict(events=["start"], rewards=["once"], completed=["ii.training"], goku_known=[20],
                     loadout=[7], goku_xp=4505, gohan_points=4, future_xp=4350, future_level=30)
        prior = dict(id="ii.training", after=saved)
        arrival = dict(saved, events=["start", "ii.journey", "ii.timeline"])
        r3.continuity(prior, dict(id="ii.spar", before=arrival))
        for bad in ({"events": ["start"]}, {"gohan_points": 0}, {"future_xp": 0},
                    {"rewards": []}, {"loadout": []}, {"goku_known": []}):
            with self.subTest(bad=bad), self.assertRaises(Invalid):
                r3.continuity(prior, dict(id="ii.spar", before={**arrival, **bad}))

    def test_no_partial_route(self):
        with self.assertRaises(Invalid):
            r3.timeline(["R3 step " + json.dumps({**self.row, "route": "direct"})])


if __name__ == "__main__":
    unittest.main()
