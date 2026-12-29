"""No-media tests for the guided outfit action rules."""
import unittest

if __package__:
    from . import r4_outfits as outfits
else:
    import r4_outfits as outfits


class OutfitCases(unittest.TestCase):
    def test_outfit_and_controller_pairing(self):
        row = dict(sheet=914, raw=12, kind="player", ty=56, controller=12)
        self.assertEqual(outfits.role(row), "player")
        for change in (dict(ty=55), dict(controller=11), dict(kind="actor")):
            with self.assertRaises(RuntimeError):
                outfits.role(row | change)

    def test_actor_remaps_and_enemy_cues(self):
        special = dict(sheet=1046, raw=5, kind="player", ty=0, controller=7)
        self.assertEqual(outfits.role(special), "player")
        self.assertEqual(outfits.role(special | dict(raw=1)), "player")
        self.assertEqual(outfits.role(special | dict(kind="enemy", ty=551, raw=23, controller=1)), "enemy")
        with self.assertRaises(RuntimeError):
            outfits.role(special | dict(raw=23, controller=1))
        with self.assertRaises(RuntimeError):
            outfits.role(special | dict(sheet=1053, kind="enemy", ty=551))
        self.assertTrue(outfits.exclusion(1053, 23))
        self.assertIsNone(outfits.exclusion(1046, 23))

    def test_powered_form_exception_and_unlocks(self):
        for sheet in (905, 914, 916, 917):
            self.assertTrue(outfits.exclusion(sheet, 18))
        self.assertIsNone(outfits.exclusion(904, 18))
        for sheet in (901, 902, 903, 918):
            self.assertTrue(outfits.exclusion(sheet, 11))
        for sheet in (900, 912, 913, 915):
            self.assertIsNone(outfits.exclusion(sheet, 11))
        for sheet in outfits.PLAYERS:
            self.assertIsNone(outfits.exclusion(sheet, 13))
            self.assertEqual(outfits.exclusion(sheet, 19) is None, sheet in (900, 904, 905))

    def test_only_controller_branches(self):
        from r4_branches import validate
        names = set()
        for branches in outfits.plans("N3").values():
            labels = validate(branches, 60000) - {"base"}
            self.assertTrue(labels.isdisjoint(names))
            names.update(labels)
        self.assertEqual(len(names), 47)
