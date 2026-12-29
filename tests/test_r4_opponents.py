"""Source logic and synthetic controls. No installed images or profiles needed."""
import unittest

from tools.inventory.rom import Invalid
if __package__:
    from . import r4_opponents as review
else:
    import r4_opponents as review


def sheet(index, tracks):
    return dict(sheet=index, animations={
        str(raw): dict(raw_index=raw, directions={
            facing: [dict(frame=x, flip=facing == "right") for x in frames]
            for facing in ("down", "up", "left", "right")
        }) for raw, frames in tracks.items()
    })


class OpponentActions(unittest.TestCase):
    def test_rounds_and_handoff_preserve_type_order(self):
        enemies = review.opponents()
        self.assertEqual(len(enemies), 64)
        self.assertEqual(enemies[581]["goal"], "i.detour.wing")
        self.assertEqual(enemies[584]["goal"], "ii.spar")
        self.assertEqual(enemies[562]["style"], "Frieza")
        self.assertEqual(enemies[644]["style"], "Final")
        self.assertEqual([enemies[640+200*i]["style"] for i in range(4)],
                         ["Duel", "Rush", "Skirmish", "Heavy"])
        self.assertEqual(enemies[734]["installed"], 1104)
        self.assertEqual(enemies[601]["fallback"], 157)

    def test_charge_does_not_substitute_for_block(self):
        tracks = {1, 2, 5, 8, 10, 23, 24, 25}
        self.assertEqual(review.selected("Skirmish", 1200, tracks), tracks - {8})
        self.assertEqual(review.selected("Duel", 1200, tracks), tracks)
        self.assertEqual(review.selected("Frieza", 1200, tracks), tracks)
        self.assertEqual(review.selected("Counter", 1200, tracks), tracks - {24, 25})
        self.assertEqual(review.selected("Skirmish", 700, tracks), {1, 2, 5, 8, 10})
        self.assertEqual(review.selected("Heavy", 270, tracks | {6, 7}), {1, 2, 5, 10})
        with self.assertRaises(Invalid):
            review.selected("Unknown", 1200, tracks)

    def test_visible_action_requires_controller_and_matching_cel(self):
        atlas = sheet(1234, {24: [9, 10], 8: [9]})
        row = dict(kind="enemy", frame=9, tick=1, dir=2, flip=False, raw=24,
                   bounds=[5, 5, 12, 18], pixels=55, controller=8)
        self.assertEqual(review.match(row, atlas), (True, 55))
        for field, value in (("controller", 5), ("frame", 7), ("flip", True), ("dir", 4), ("pixels", 0)):
            with self.assertRaises(Invalid):
                review.match(dict(row, **{field: value}), atlas)

    def test_sparring_uses_the_real_reaction_without_installing_hurt(self):
        tracks = {1: [0], 5: [1, 2], 13: [8, 9]}
        self.assertEqual(review.alias_tracks(sheet(158, tracks)), {})
        actor = sheet(157, tracks)
        self.assertEqual(review.alias_tracks(actor), {})
        self.assertEqual(review.selected("Spar", 157, set(tracks)), {1, 5, 13})
        self.assertEqual(review.selected("Spar", 157, set(tracks) | {10}), {1, 5, 10})
        row = dict(kind="enemy", frame=8, tick=1, dir=2, flip=False, raw=13,
                   bounds=[5, 5, 12, 18], pixels=55, controller=1)
        self.assertEqual(review.match(row, actor), (True, 55))
        with self.assertRaises(Invalid):
            review.match(dict(row, controller=10), actor)

    def test_generated_strike_uses_contact_and_returns_to_rest(self):
        actor = sheet(168, {1: [0], 2: [2, 3], 10: [8], 20: [0, 4, 6, 7]})
        extra = review.alias_tracks(actor)
        self.assertEqual(set(extra), {5, 8})
        self.assertEqual([s["frame"] for s in extra[5]["up"]], [4, 6, 7, 0])
        self.assertTrue(extra[8]["right"][0]["flip"])


if __name__ == "__main__":
    unittest.main()
