"""Reject misleading retries without loading game data."""
import unittest

from r5_retries import FOLLOW, ROUTES, TRAINING, finished, victories
from r5_retry import ROOT, guide, opponents


def party(goku=0, gohan=0):
    return [[0, 1, 2, 65, goku], [1, 1, 10, 55, gohan]]


def fight():
    pad = dict(frame=1, party=party(), player=[10, 10, 12], area=[1, 10, 1],
               menu=None, running=False, busy=False, arrival=False, fade="Normal",
               current=0, years=False, story_flags=[], enemies=[], last=None)
    foe = dict(pad, frame=2, area=[1, 15, 1], enemies=[[0, 85, 20, 10, 8192]])
    paid = dict(foe, frame=3, party=party(400), enemies=[], last=[3, "s003"])
    exit_row = dict(paid, frame=4, last=[4, "s090"])
    cases = {"0": dict(opening=foe, loss={"restored": pad},
                       callback=paid["last"], follow=exit_row["last"])}
    return cases, [pad, foe, paid, exit_row, dict(exit_row, frame=5)]


class RetryTests(unittest.TestCase):
    def test_guided_fight_patterns_match_controllers(self):
        path = ROOT / "docs/R5_GUIDED.md"
        documented = guide(path)
        expected = {(r["goal"], r["stage"]): (ty, r["style"]) for ty, r in opponents().items()}
        self.assertEqual({key: row[:2] for key, row in documented.items()}, expected)

        # Every assigned pattern also needs its own timing row.
        text = path.read_text(encoding="utf8")
        for style in {style for _, style in expected.values()}:
            self.assertIn(f"\n| {style} |", text)

    def test_partition(self):
        grouped = [i for ids in ROUTES for i in ids]
        self.assertEqual((len(ROUTES), len(grouped)), (16, 47))
        self.assertEqual(set(FOLLOW), set(TRAINING))
        self.assertEqual(sorted(grouped + list(TRAINING) + [32, 38, 39, 40, 43, 44]), list(range(56)))

    def test_reward_and_callback(self):
        cases, rows = fight()
        self.assertEqual(victories(rows, [0], cases)["wins"][0]["xp"], {0: 400})
        for idx, change in [(0, dict(years=True)), (1, dict(enemies=[])),
                            (1, dict(current=1)), (1, dict(area=[1, 16, 1])),
                            (2, dict(player=[1, 1, 0])), (4, dict(party=party(800))),
                            (4, dict(busy=True)), (4, dict(menu="Title"))]:
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                bad = list(rows)
                bad[idx] = dict(rows[idx], **change)
                victories(bad, [0], cases)
        for change in (dict(last=[1, "s090"]), dict(last=[4, "s003"]),
                       dict(party=party(0, 400)), dict(party=party(401))):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                victories(rows[:3] + [dict(r, **change) for r in rows[3:]], [0], cases)

    def test_survival_is_not_a_kill(self):
        row = dict(enemies=[[0, 61]], story_flags=[277], nodes=[])
        self.assertTrue(finished(52, row, None))
        self.assertFalse(finished(52, dict(row, enemies=[[0, 60]]), None))
        for i, event, flag in ((53, 462, 277), (55, 463, 278)):
            transit = dict(row, enemies=[], story_flags=[], nodes=[[event, 1]])
            self.assertTrue(finished(i, transit, None))
            self.assertFalse(finished(i, dict(transit, story_flags=[flag]), None))
            self.assertFalse(finished(i, dict(transit, nodes=[]), None))
