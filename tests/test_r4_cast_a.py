"""Data-free checks for the III cast selector and replay report."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import r4_cast_a as cast
else:
    import r4_cast_a as cast


class TestCast(unittest.TestCase):
    def test_boundaries(self):
        plans = cast.plans()
        for actions in plans.values():
            self.assertEqual(len(cast.branch.validate(actions, actions[-1]["at"])), len(actions) + 1)
        self.assertEqual(sum(len(actions) for actions in plans.values()), 14)

    def test_absence_never_creates_an_exclusion(self):
        rows = cast.classify({})
        self.assertEqual(len(rows), 19)
        self.assertEqual({(r["sheet"], r["raw"]) for r in rows if r["status"] == "excluded"},
                         {(77, 10), (134, 18), (143, 19)})
        self.assertTrue(all(r["status"] != "visible" for r in rows))

    def test_observation_overrides_rule(self):
        sample = dict(kind="enemy", pixels=1, sheet=77, raw=10, label="test", tick=7)
        out = cast.classify({(77, 10): sample})
        self.assertEqual(next(r["status"] for r in out if r["sheet"] == 77), "visible")
        for wrong in (dict(pixels=0), dict(sheet=163), dict(raw=2), dict(kind="flight")):
            with self.assertRaises((AssertionError, ValueError, RuntimeError)):
                cast.classify({(77, 10): sample | wrong})

    def test_selector_join_is_exact(self):
        sample = dict(sheet=163, raw=10, label="soldier", tick=120, kind="enemy", ty=23)
        event = sample | dict(state=2)
        self.assertTrue(cast.matches_event(sample, event))
        for change in (dict(label="base"), dict(sheet=77), dict(tick=121),
                       dict(raw=5), dict(ty=125), dict(state=None)):
            self.assertFalse(cast.matches_event(sample, event | change))

    def test_reactions_and_cycles(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "ai").mkdir()
            for state, key in enumerate(("tree", "aux", "reaction")):
                node = {"name": "SubState", "params": {"state": {"raw": (state + 1) % 3}}}
                row = {"state": state, key: {"name": "Sequence", "children": [node]}}
                (base / f"ai/state_{state:03x}.json").write_text(json.dumps(row))
            self.assertEqual(set(cast.behavior(base, 0)), {0, 1, 2})


if __name__ == "__main__":
    unittest.main()
