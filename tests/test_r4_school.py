"""Content-free tests for the school race evidence."""
import unittest

from tests import r4_school as race


def flags(n, first):
    return [first + i for i in range(n.bit_length()) if n & 1 << i]


def trace(ticks, awarded):
    for frame in range(1, ticks + 404):
        elapsed = min(ticks, max(0, frame - 3))
        finished = elapsed == ticks
        items = [0] * 62
        items[61] = int(awarded and finished)
        course = flags(min(3, elapsed), 284)
        if finished:
            course.extend(flags(ticks, 293))
        event = {1: 162, 2: 163, ticks + 3: 164}.get(frame)
        yield dict(frame=frame, held=0, area=[3, 13, 1], menu=None, running=bool(event),
                   story_flags=course, nodes=[[event, 0]] if event else [], supplies=items,
                   stopwatch=[frame >= 3 and not finished, elapsed])


class School(unittest.TestCase):
    def test_only_one_idle_tick_separates_boundary_inputs(self):
        trials = list(race.cases("A,N5", "A,N5,R2", "A,N5,U3"))
        self.assertEqual(trials[2:], [("1027", "A,N5,N86,R2,N400", 1027),
                                      ("1028", "A,N5,N87,R2,N400", 1028)])
        with self.assertRaises(RuntimeError):
            list(race.cases("A", "A2,R", "A,U"))

    def test_cutoff_is_inclusive(self):
        for ticks, earned in ((1027, True), (1028, False)):
            with self.subTest(ticks=ticks):
                steps = [(0, ticks + 403)]
                result = race.verify(trace(ticks, earned), steps, ticks)
                self.assertEqual(result["finish"] - result["start"], ticks)
                self.assertEqual(result["award"] is not None, earned)
                with self.assertRaises(RuntimeError):
                    race.verify(trace(ticks, not earned), steps, ticks)

    def test_reject_trace_drift(self):
        for index, changes in [
            (0, dict(nodes=[])), (1, dict(nodes=[])), (5, dict(stopwatch=[True, 1])),
            (3, dict(story_flags=[284, 285])), (7, dict(nodes=[])), (2, dict(area=[3, 11, 1])),
            (2, dict(held=16)), (2, dict(supplies=[0] * 61 + [1])),
            (7, dict(supplies=[0] * 61 + [2])), (-1, dict(story_flags=[])),
            (-1, dict(stopwatch=[False, 6])),
        ]:
            with self.subTest(index=index, changes=changes):
                rows = list(trace(5, True))
                rows[index].update(changes)
                with self.assertRaises(RuntimeError):
                    race.verify(rows, [(0, len(rows))], 5)

    def test_reject_mismatched_controls(self):
        for n in (407, 409):
            with self.assertRaises(RuntimeError):
                race.verify(trace(5, True), [(0, n)], 5)


if __name__ == "__main__":
    unittest.main()
