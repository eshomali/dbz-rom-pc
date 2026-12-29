import copy
import unittest

from tools.audit import r2_visits as visits
from tools.inventory.rom import Invalid


def home():
    pad, field, cave = map(visits.room, [50, 55, 56])
    return dict(goal="ii.home", id=16, actor="Goku", xp=5110, level=32, party=["Goku"],
                post=False, leader=0, row=3, pad=pad, start=[10, 10], path=[50, 55, 56],
                gate=1, actions=[
                    dict(room=pad, to=field, feet=[16, 24], at=[16, 24], start=[10, 10],
                         end=[60, 8], leader=0, hint="X  Go  Passage 055", wall=False, locked=False),
                    dict(room=field, to=cave, feet=[20, 32], at=[19, 32], start=[60, 8],
                         end=[20, 32], leader=0, hint="Passage 056 / Goku Lv 35",
                         wall=False, locked=True),
                ], **{"return": [10, 10]})


class FirstVisitTests(unittest.TestCase):
    def test_south_island_records_the_fight_between_entry_and_crossing(self):
        pad, arena, north = map(visits.room, [179, 186, 187])
        path = dict(row=3, pad=pad, start=[168, 336], path=[179, 180, 181, 186, 187],
                    actions=[], **{"return": [168, 336]})
        start, room = path["start"], pad
        for dest, target, end in [(180, [212, 140], [4, 139]), (181, [212, 280], [4, 279]),
                                  (186, [212, 140], [4, 139]), (186, [192, 104], [192, 72]),
                                  (187, [200, 4], [304, 376])]:
            if room == arena and dest == 186:
                path["actions"].append(dict(room=arena, start=start, end=[328, 166], patrol=186,
                                            leader=4, xp=210, defeats=7))
                start = [328, 166]
            path["actions"].append(dict(room=room, start=start, feet=target, at=target, leader=4,
                                        hint="Cross", to=visits.room(dest), end=end, locked=False))
            room, start = visits.room(dest), end
        self.assertEqual(visits.follow(path, len(path["actions"])), north)
        for edit in (dict(xp=180), dict(defeats=6), dict(leader=1), dict(end=[192, 72])):
            trial = copy.deepcopy(path)
            trial["actions"][3].update(edit)
            with self.assertRaises(Invalid):
                visits.follow(trial, len(trial["actions"]))

    def test_door_table_names_actual_leader_and_shared_openings(self):
        denial = home()
        self.assertIn("Goku 32 refused", visits.display(denial))
        denial.update(leader=9)
        self.assertIn("Trunks refused", visits.display(denial))
        self.assertNotIn("Goku 32", visits.display(denial))
        rows = {"Full": [denial], "Main": [denial]}
        self.assertEqual(visits.summary("II04", rows)["status"], "Shared opening at II05")
        self.assertIn("II14", visits.summary("Label2", {})["evidence"])
        self.assertIn("Both routes returned", visits.summary("II16", rows)["evidence"])

    def test_earned_denial_and_disconnected_paths(self):
        self.assertTrue(visits.validate(home(), (55, 56)))
        for mutation in [dict(start=[8, 8]), dict(feet=[1, 2]), dict(hint=""),
                         dict(to=visits.room(57)), dict(end=[30, 40]), dict(locked=False)]:
            with self.subTest(mutation=mutation), self.assertRaises(Invalid):
                trial = home()
                trial["actions"][1].update(mutation)
                visits.validate(trial, (55, 56))
        for change in [dict(pad=visits.room(55)), dict(row=1), {"return": [11, 10]},
                       dict(actor="Vegeta"), dict(path=[50, 56])]:
            with self.subTest(change=change), self.assertRaises(Invalid):
                visits.validate({**home(), **change}, (55, 56))

    def test_uses_chronological_xp_and_party(self):
        run = dict(party={"ii.home": ["Goku"]}, progress={"ii.home": {"Goku": 5110}})
        visits.validate_level(home(), run)
        for mutation in [dict(xp=5111), dict(level=35), dict(party=["Goku", "Vegeta"])]:
            with self.assertRaises(Invalid):
                visits.validate_level({**home(), **mutation}, run)

    def test_scout_reaches_the_short_flight_before_the_door(self):
        visit = {**home(), "goal": "ii.scout", "path": [50, 55, 55], "party": ["Trunks"], "leader": 9}
        for action in visit["actions"]:
            action["leader"] = 9
        flight = visit["actions"][1]
        flight.update(to=visits.room(55), hint="Passage 055 / Story locked")
        self.assertTrue(visits.validate(visit, (55, 56)))
        for mutation in [dict(to=visits.room(56)), dict(wall=True), dict(hint="Goku Lv 35")]:
            trial = copy.deepcopy(visit)
            trial["actions"][1].update(mutation)
            with self.assertRaises(Invalid):
                visits.validate(trial, (55, 56))

    def test_route_claims_need_all_guided_and_temporary_rooms(self):
        for count, reason in [(59, "guided room"), (60, "room arrivals")]:
            with self.assertRaisesRegex(Invalid, reason):
                visits.maps(dict(guided={n: {} for n in range(42, 42+count)}, branches=[]), True)

    def test_a_field_branch_cannot_move_to_a_later_checkpoint(self):
        with self.assertRaisesRegex(Invalid, "different objective"):
            visits.collect(["R2 storyII ii.spar 42 200 608", "Party ii.pepper Trunks"])

    def test_reject_displaced_party_change(self):
        trial = home()
        swap = dict(room=visits.room(55), start=[60, 8], end=[60, 8],
                    party="Goku", before=0, leader=0)
        trial["actions"].insert(1, swap)
        trial["gate"] = 2
        self.assertTrue(visits.validate(trial, (55, 56)))
        for mutation in [dict(party="Piccolo"), dict(leader=4), dict(end=[60, 16])]:
            other = copy.deepcopy(trial)
            other["actions"][1].update(mutation)
            with self.assertRaises(Invalid):
                visits.validate(other, (55, 56))

    def test_each_route_covers_all_signs_and_forced_refusal(self):
        for full, size in [(True, 40), (False, 35)]:
            it = visits.itinerary(full)
            self.assertEqual(len(it), size)
            self.assertEqual({v[0] for v in it}, set(range(1, 22)))
            self.assertEqual({n for n, _, locked in it if not locked}, set(range(1, 22)) - {4})
            self.assertIn((4, "ii.imperfect", True), it)
            self.assertIn((5, "ii.ball.1", False), it)
        self.assertEqual(visits.room(7), 109)
        with self.assertRaises(Invalid):
            visits.collect(["Party ii.pepper Trunks"])
