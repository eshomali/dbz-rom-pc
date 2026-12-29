"""Synthetic contract tests for the Legacy II Journal. No private files."""
import json
import unittest

from tools.audit import r3_journal as journal, route, story_second
from tools.inventory.rom import Invalid


def transition(key="ii.dende"):
    step = dict(id=key, room=263, icon=0, after="ii.mastery", path="main")
    before = dict(leader=0, form=0, active=[key], completed=["ii.mastery"], events=[], rewards=[])
    after = dict(leader=0, form=0, active=[], completed=["ii.mastery", key], events=["ii.radar"], rewards=[])
    return step, dict(id=key, room=263, icon=0, leader=0, route="full", before=before, after=after)


class JournalTests(unittest.TestCase):
    def test_topic_coverage_and_no_overlapping_ids(self):
        old, added = journal._tables()
        self.assertEqual((len(old), len(added), len(old.keys() | added.keys())), (52, 32, 84))
        self.assertFalse({116, 93} & added.keys())
        self.assertEqual(len(journal.LINKS), len(story_second.TOPICS))
        unmatched = {i for i, (_, keys) in enumerate(story_second.TOPICS) if not keys}
        self.assertEqual(journal.UNMATCHED, unmatched)
        self.assertEqual(len(unmatched), 13)
        goals = {s["id"] for s in route.read_routes()["legacy2"]}
        seen = set()
        for i, (labels, receipts, explanation) in enumerate(journal.LINKS):
            self.assertTrue(explanation)
            self.assertTrue(labels and all("ii." + k in goals for k in labels.split()))
            self.assertTrue(set(receipts) <= old.keys() | added.keys())
            if i in unmatched:
                self.assertTrue(receipts, i)
            seen.update(receipts)
        self.assertTrue(added.keys() <= seen)

    def test_finished_has_priority_and_item_zero_is_absent(self):
        radar = dict(condition_a={"item_count": 45}, condition_b={"flag": 158})
        self.assertEqual(journal.state(radar, set(), {45: 0}), "hidden")
        self.assertEqual(journal.state(radar, {158}, {45: 0}), "active")
        self.assertEqual(journal.state(radar, {158}, {45: 1}), "finished")
        self.assertEqual(journal.state(radar, set(), {45: 1}), "finished")
        dende = dict(condition_a={"constant": 0}, condition_b={"flag": 195})
        self.assertEqual(journal.state(dende, {158}, {}), "hidden")
        self.assertEqual(journal.state(dende, {195}, {}), "active")
        self.assertEqual(journal._states(dict(dende, index=0)), {"hidden": 1, "active": 1})

    def test_boolean_conditions_keep_flags_and_items_distinct(self):
        condition = {"all": [{"flag": 22}, {"any": [{"item_count": 22}, {"flag": 23}]}]}
        row = dict(condition_a=condition, condition_b={"constant": 0})
        self.assertEqual(list(journal._terms(condition)), [("flag", 22), ("item", 22), ("flag", 23)])
        self.assertEqual(journal.state(row, {22}, {}), "hidden")
        self.assertEqual(journal.state(row, {22}, {22: 1}), "finished")
        self.assertEqual(journal.state(row, {22, 23}, {}), "finished")
        with self.assertRaises(Invalid):
            list(journal._terms({"constant": 1}))

    def test_all_seven_are_individually_required(self):
        flags = {162, 163, 164, 185, 186, 187, 188}
        row = dict(condition_a={"all": [{"flag": n} for n in flags]}, condition_b={"flag": 158})
        for missing in flags:
            self.assertEqual(journal.state(row, (flags - {missing}) | {158}, {}), "active")
        self.assertEqual(journal.state(row, flags | {158}, {}), "finished")
        self.assertEqual(journal._states(dict(row, index=3)), {"hidden": 127, "active": 127, "finished": 2})

    def test_controller_must_reach_right_anchor_and_finish_active_goal(self):
        step, row = transition()
        self.assertEqual(journal._check_step(row, step)["events"], ["ii.radar"])
        for change in (dict(icon=1), dict(room=0), dict(leader=1),
                       dict(before=dict(row["before"], active=[])),
                       dict(before=dict(row["before"], completed=[])),
                       dict(after=dict(row["after"], completed=["ii.mastery"])),
                       dict(after=dict(row["after"], events=[])),
                       dict(after=dict(row["after"], rewards=["optional.45"]))):
            with self.assertRaises(Invalid):
                journal._check_step(dict(row, **change), step)

    def test_wishes_require_earned_balls_and_preserve_history(self):
        step, row = transition("ii.wishes")
        step["after"] = "ii.ball.7"
        for side in ("before", "after"):
            row[side]["completed"].append("ii.ball.7")
            row[side]["events"] = ["ii.radar"]
            row[side]["rewards"] = [f"collect.ii.ball.{i}" for i in range(1, 8)]
        row["after"]["events"].append("ii.balls.returned")
        self.assertEqual(journal._check_step(row, step)["events"], ["ii.balls.returned"])
        row["after"]["rewards"].pop()
        with self.assertRaises(Invalid):
            journal._check_step(row, step)
        row["before"]["rewards"].pop()
        with self.assertRaises(Invalid):
            journal._check_step(row, step)

    def test_spy_unlock_belongs_to_vegeta(self):
        step, row = transition("ii.gravity")
        row["leader"] = 4
        row["before"].update(leader=4, form=26, skills=[7, 2])
        row["after"].update(leader=4, form=28, skills=[7, 2, 20], events=["ii.gravity"])
        self.assertEqual(journal._check_step(row, step)["leader"], 4)
        row["after"]["skills"].pop()
        with self.assertRaises(Invalid):
            journal._check_step(row, step)

    def test_deferred_must_be_side_and_cannot_duplicate(self):
        step, row = transition()
        row["route"] = "deferred"
        line = "R3 step " + json.dumps(row)
        with self.assertRaises(Invalid):
            journal._routes([line], [step])
        step["path"] = "side"
        self.assertIn("ii.dende", journal._routes([line], [step])["direct"])
        with self.assertRaises(Invalid):
            journal._routes([line, line], [step])

    def test_relay_requires_fitted_parts_but_generators_are_independent(self):
        old, added = journal._tables()
        def lines(order):
            return [f"R3 visit {i} map {added[i]['area']} postgame true slot 0 saved once" for i in order]
        for order in ((91, 97, 112, 114, 117, 115, 118, 1116, 119, 123),
                      (91, 1116, 119, 114, 117, 115, 118, 123, 112, 97)):
            self.assertEqual(list(journal._visits(lines(order), old, added)["direct"]), list(order))
        for order in ((91, 123), (91, 117), (91, 114, 118), (91, 114, 115), (91, 114, 117, 123),
                      (91, 115, 118, 1116, 119, 123), (112,), (91, 97, 97), (58, 62), (154, 45)):
            with self.assertRaises(Invalid):
                journal._visits(lines(order), old, added)

    def test_charged_hits_need_right_fighter_and_real_damage_on_each_route(self):
        lines = [f"R3 lesson {path} {key} ii.{goal} slot {slot} saved charged damage 4"
                 for path in ("full", "direct")
                 for key, goal, slot in ((215, "virus", 1), (216, "gero", 10), (217, "nineteen", 4))]
        actual = journal._lessons(lines)
        self.assertEqual(set(actual["full"]), {215, 216, 217})
        self.assertEqual(set(actual["direct"]), {215, 216, 217})
        self.assertFalse(journal._lessons(["R3 visit 215 map 294 postgame false slot 1 saved once"])["full"])
        for change in ("damage 4", "slot 1", "ii.virus", "full"):
            with self.assertRaises(Invalid):
                journal._lessons([lines[0].replace(change, "damage 0" if change == "damage 4" else "other")])
        with self.assertRaises(Invalid):
            journal._lessons(lines + lines[:1])

    def test_leader_credit_and_payout_are_bound_to_visit(self):
        old, added = journal._tables()
        slot = "R3 visit 216 map 294 postgame false slot 10 saved once"
        paid = "R3 outing 206 map 149 postgame false paid 0 once"
        self.assertEqual(len(journal._visits([slot, paid], old, added)["full"]), 2)
        for bad in (slot.replace("slot 10", "slot 1"), slot.replace("294", "293"),
                    paid.replace("paid 0", "paid 250"), paid.replace("206", "1")):
            with self.assertRaises(Invalid):
                journal._visits([bad], old, added)


if __name__ == "__main__":
    unittest.main()
