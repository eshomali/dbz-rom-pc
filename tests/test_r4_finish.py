"""Synthetic tests for the last R4 decisions and the powered KO corrections."""
import unittest

from tools.audit import r4_finish as audit
from tools.audit.r4_followup import fighter
from tools.inventory.rom import Invalid


class Finish(unittest.TestCase):
    def test_powered_reactions_need_a_draw(self):
        for pair in audit.KOS:
            self.assertEqual(fighter(*pair)[0], "open")
        self.assertEqual(len(audit.KOS), 6)

    def test_knockdown_needs_same_actor_and_exact_reversion_frame(self):
        pair = (261, 18)
        before = dict(id=1, sheet=261, tick=99, hp1024=256, ty=22, label="base")
        after = dict(before, raw=18, tick=101, hp1024=0, ty=21, frame=4)
        shot = dict(kind="player", ty=21, tick=101, frame=4, label="base")

        def matches(a=before, b=after, s=shot):
            return audit.combatant(pair, {"form": 22}, s, [a, b])

        self.assertTrue(matches())
        for change in (dict(id=2), dict(sheet=260), dict(ty=20), dict(hp1024=1),
                       dict(tick=100), dict(raw=2), dict(frame=3), dict(label="other")):
            self.assertFalse(matches(b=dict(after, **change)), change)
        self.assertFalse(matches(a=dict(before, hp1024=0)))
        self.assertFalse(matches(s=dict(shot, kind="enemy")))

    def test_separate_battle_and_inventory_from_ordinary_campaign(self):
        k = (93, 17)
        rows = {k: dict(status="open", reason="pending")}
        config = dict(arena="forest", fighter="demo", form=3, enemy="t1", level=25)
        shot = dict(label="route", area=[0, 50])
        self.assertEqual(audit.decide(k, rows, {}, {}, {})[0], "open")
        self.assertEqual(audit.decide(k, rows, {}, {}, {k: shot})[0], "fixture")
        for launcher, expected in ((True, "launcher"), (False, "command")):
            battle = {k: (dict(config, launcher=launcher), shot)}
            self.assertEqual(audit.decide(k, rows, {}, battle, {})[0], expected)
            self.assertEqual(audit.decide(k, rows, {k: shot}, battle, {})[0], "story")
        rows[k]["status"] = "excluded"
        with self.assertRaises(Invalid):
            audit.decide(k, rows, {k: shot}, {}, {})

    def test_reconciliation_rejects_gaps_and_overlaps(self):
        rows = [dict(sheet=i, raw=1, status="unused") for i in range(1052)]
        base = dict(rows=rows, inventory="v", summary=dict(unbound_sheets=[]))
        report = dict(rows=rows[:82], observer="a", inventory="v", previous="p")
        extra = dict(rows=rows[82:88], observer="a", inventory="v")
        merged = audit.combined(base, report, extra)
        self.assertEqual(merged["summary"]["status"]["unused"], 1052)
        with self.assertRaises(Invalid):
            audit.combined(base, report, dict(extra, rows=rows[81:87]))
        with self.assertRaises(Invalid):
            audit.combined(base, report, dict(extra, observer="b"))
        for state in ("open", "transparent"):
            rows[-1]["status"] = state
            with self.assertRaises(Invalid):
                audit.combined(base, report, extra)

    def test_dojo_is_independent_of_story_and_ai(self):
        dash, win = (264, 3), (264, 14)
        rows = {k: dict(status="excluded", reason="Ending actor") for k in (dash, win)}
        observed = {dash: dict(ty=45, raw=3)}
        self.assertEqual(audit.decide(dash, rows, {}, {}, {}, observed)[0], "dojo")
        self.assertEqual(audit.decide(win, rows, {}, {}, {}, observed)[0], "excluded")
        self.assertEqual(sum(n for _, _, n in audit.r4_dojo.pads()), 1977)

    def test_glide_prefix_stops_inside_held_button(self):
        prefix = audit.r4_retakes.prefix
        self.assertEqual(list(prefix([[0, 8], [16, 9]], 10)), [(0, 8), (16, 2)])
        self.assertEqual(list(prefix([[1, 5]], 0)), [])


if __name__ == "__main__":
    unittest.main()
