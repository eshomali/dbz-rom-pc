"""Synthetic guards for native match and invisible-state evidence."""
import unittest

from tests.r4_branches import commands
from tests.r4_matches import check_corner, plans
from tools.audit.r4_transparency import check_track, sequence, DIRECTIONS
from tools.inventory.rom import Invalid


class Encounters(unittest.TestCase):
    def test_matches_use_buttons(self):
        rows = list(plans())
        self.assertEqual(len(rows), len({r[0] for r in rows}))
        self.assertEqual(19, len({r[3] for r in rows if r[3]}))
        for name, config, controls, pair in rows:
            self.assertTrue(list(commands(controls)))
            self.assertEqual(set(config), {"arena", "launcher", "fighter", "form", "level", "enemy", "seed"})
            self.assertEqual(name.startswith("corner"), pair is None)

    def test_stalled_corner_fails(self):
        def trace(*states):
            return [dict(sheet=64, ty=18, kind="enemy", state=k) for k in states]
        check_corner(trace(122, 123, 124))
        for states in ((123, 123), (124, 123), (124,)):
            with self.assertRaises(RuntimeError):
                check_corner(trace(*states))

    def test_all_four_directions_required(self):
        table = {k: [{"frame": 0}] for k in DIRECTIONS}
        check_track(dict(directions=table), 0)
        for change in ([], [{"frame": 0}, {"frame": 1}]):
            with self.assertRaises(Invalid):
                check_track(dict(directions={**table, "up": change}), 0)

    def test_negative_controls_must_surround_real_attack(self):
        def blank(raw, tick):
            return dict(id=1, zero=dict(sheet=142, raw=raw, label="ambush", frame=0, pixels=0,
                                        ty=57, controller=raw, tick=tick))
        arm = dict(id=1, sheet=142, raw=19, label="ambush", tick=5)
        draws = [dict(arm, pixels=1)]
        for label, sheet, actions in [("portal", 141, (19, 20)), ("ninja", 192, (1, 2, 20))]:
            draws += [dict(label=label, sheet=sheet, raw=k, pixels=5) for k in actions]
        cases = [blank(1, 2), arm, blank(2, 9)]
        self.assertEqual({1, 2}, set(sequence(cases, draws)))
        for bad in (cases[:-1], [*cases, dict(sheet=141, raw=1)],
                    [*cases, dict(sheet=192, raw=19)], [blank(1, 6), *cases[1:]]):
            with self.assertRaises(Invalid):
                sequence(bad, draws)
        with self.assertRaises(Invalid):
            sequence(cases, draws[1:])
