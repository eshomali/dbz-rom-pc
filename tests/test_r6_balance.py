"""A successful route alone cannot stand in for a completed stress test."""

import unittest

from tools.audit.r6_balance import BUILDS, TIMINGS, check_coverage, round_stats
from tools.inventory.rom import Invalid


def sample():
    stats = [[4, 3, 2, 3], [7, 3, 2, 0], [4, 6, 2, 0], [4, 3, 5, 0], [5, 4, 3, 0]]
    return [dict(build=build, delay=d, range=shots, guard=g, stats=s, level=8, hp=20,
                 ep=12, gear=[1], gap=[-42, 1], ticks=300, left=4 if g else 0, win=g,
                 damage=16 if g else 20, blocking=int(g), attack=12, near=10,
                 cost=3, stun=5, idle=35)
            for build, s in zip(BUILDS, stats) for d, shots in TIMINGS.items() for g in (False, True)]


class StressTests(unittest.TestCase):
    def test_one_timing_and_inactive_enemy_are_review_failures(self):
        trials = {("trial", 1): [dict(attack=0)]}
        counts = dict(wins=6, guarded=5)
        stats = {("trial", 1, "bank"): counts}
        with self.assertRaisesRegex(Invalid, "unguarded"):
            check_coverage(trials, stats)
        counts["wins"] = 7
        check_coverage(trials, stats)
        trials["trial", 1][0]["attack"] = None
        with self.assertRaisesRegex(Invalid, "no attack observed"):
            check_coverage(trials, stats)

    def test_keeps_losses_and_near_death_wins(self):
        rows = list(round_stats(sample()))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all((r["wins"], r["close"], r["guarded"]) == (5, 5, 5) for r in rows))

    def test_early_fights_never_borrow_points(self):
        rows = sample()[:10]
        for row in rows:
            row["stats"] = [4, 3, 2, 2]
        self.assertEqual([s["build"] for s in round_stats(rows)], ["bank"])

    def test_rejects_unmatched_openings_stale_results_and_missing_controls(self):
        for change in [dict(level=9), dict(hp=19), dict(gap=[-40, 1]), dict(gear=[]),
                       dict(stats=[8, 3, 2, -1]), dict(win=True), dict(guard=True), dict(ticks=7500)]:
            rows = sample()
            rows[10].update(change)
            with self.subTest(change=change), self.assertRaises(Invalid):
                list(round_stats(rows))
        with self.assertRaisesRegex(Invalid, "missing timing"):
            list(round_stats(sample()[:-1]))
