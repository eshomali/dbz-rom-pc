"""Exercise the museum verifier without any game data."""
import unittest

from tools.audit import r4_natural as audit
from tools.inventory.rom import Invalid


def trip():
    bag, flags = [0] * 83, []
    rows = []

    def step(area, event=None, elapsed=0):
        rows.append(dict(frame=len(rows) + 1, area=area, supplies=bag.copy(),
                         nodes=[event] if event else [], stopwatch=[False, elapsed],
                         story_flags=flags.copy()))

    step([14, 1])
    for item, location in enumerate(audit.MAPS, 43):
        bag[item] = 1
        step(list(map(int, location.split("-"))), [164, 7] if item == 61 else None, 941)
    for item in range(43, 83):
        bag[item] = 0
        flags.append(item + (173 if item <= 67 else 174))
        if item in (67, 82):
            flags.append(flags[-1] + 1)
        if item <= 67:
            step([3, 20], [170, 6])
        else:
            step([4, 23], [189, 6])
    step([4, 1], [11, 7])
    return rows


class MuseumTests(unittest.TestCase):
    def test_all_40(self):
        report = audit.collection(trip())
        self.assertEqual(set(report["pickups"]), set(range(43, 83)))
        self.assertEqual(report["complete"], 41)
        self.assertEqual(report["donations"][82], 81)

    def test_reject_changed_play(self):
        for i, field, value in [
            (0, "supplies", trip()[1]["supplies"]),
            (3, "supplies", trip()[2]["supplies"]),
            (7, "area", [9, 9]),
            (19, "stopwatch", [False, 1]),
            (41, "nodes", [[189, 6]]),
            (65, "story_flags", list(range(216, 241))),
            (81, "nodes", []),
        ]:
            with self.subTest(step=i, field=field), self.assertRaises(Invalid):
                rows = trip()
                rows[i][field] = value
                audit.collection(rows)

    def test_require_both_display_pages(self):
        def visit(node):
            return dict(nodes=[[520, node]], story_flags=audit.DISPLAYS, supplies=[0] * 83)
        audit.visits([visit(3), visit(4)], 520, 1)
        with self.assertRaises(Invalid):
            audit.visits([visit(3), visit(3)], 520, 1)

    def test_after_reload(self):
        def sample(frame, ground):
            return dict(frame=frame, area=[4, 1] if ground else [0, 50], current=7,
                        story_flags=audit.DISPLAYS, supplies=[0] * 83, menu=None,
                        nodes=[[515, 1]] if ground else [], player=[0, 0, 0, 0, 41], flight={"raw": 17})

        rows = [dict(sample(1, True), menu="Minigame", current=4, nodes=[[13, 1]], player=None)]
        shots = {}
        for cel in [125, 127, *range(153, 169)]:
            ground = cel < 153
            frame = len(rows) + 1
            rows.append(sample(frame, ground))
            shots[frame] = [dict(raw=15 if ground else 17, frame=cel,
                                 dir=0 if ground else (cel - 153) // 4, area=rows[-1]["area"])]
        self.assertEqual(len(audit.flight(rows, 4, shots)), 18)
        with self.assertRaises(Invalid):
            audit.flight(rows, 0, shots)
        with self.assertRaises(Invalid):
            audit.flight(rows, 4, {k: v for k, v in shots.items() if k != 3})
        with self.assertRaises(Invalid):
            audit.flight(rows, 4, {k: v for k, v in shots.items() if k != len(rows)})
        rows[1]["story_flags"] = []
        with self.assertRaises(Invalid):
            audit.flight(rows, 4, shots)
