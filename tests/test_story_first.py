"""Synthetic records for the Legacy I offline story comparison."""
import struct
import unittest

from tools.audit import story_first as story
from tools.inventory.rom import BUS, Image, Invalid


def sample():
    # A repeatable exchange, then a separate one that can be started directly.
    data = bytearray(64)
    for i, (actor, nxt, text) in enumerate([(4, 1, BUS + 32), (255, 0, 0),
                                             (5, 3, BUS + 40), (255, 3, 0)]):
        struct.pack_into("<BBHI", data, i * 8, actor, nxt, 0, text)
    data[32:36] = b"one\0"
    data[40:44] = b"two\0"
    return data


class LegacyStoryTests(unittest.TestCase):
    def test_ends_and_replay_loops_are_bounded(self):
        rows = story._conversation(Image(bytes(sample())), 0)
        self.assertEqual(story._trace(rows, [0]), {0, 1})
        self.assertEqual(story._trace(rows, [2, 3]), {2, 3})
        self.assertEqual(story._trace(rows, []), set())
        with self.assertRaises(Invalid):
            story._trace(rows, [4])

    def test_damaged_records_are_rejected(self):
        for index, value in [(1, 4), (4, 31), (8, 109), (12, 1), (17, 2)]:
            with self.subTest(index=index):
                data = sample()
                data[index] = value
                with self.assertRaises(Invalid):
                    story._conversation(Image(bytes(data)), 0)

    def test_actor_match_is_separate_from_story_relationship(self):
        step = dict(id="i.city.north", anchor="Actor", args=(2,), room=1, path="main", after="")
        wrong = story._compare(step, {(1, 2): (17, 17)}, [])
        self.assertEqual(wrong["classification"], "actor-mismatch")
        right = story._compare(step, {(1, 2): (86, None)}, [])
        self.assertEqual(right["links"], ["a01.actor002", "q45"])
        self.assertEqual(right["classification"], "adapted-quest")
        with self.assertRaises(Invalid):
            story._compare(step, {}, [])

    def test_task_requires_matching_room(self):
        step = dict(id="i.sample", anchor="Task", args=(0, 0), room=1, path="main", after="")
        quests = [dict(tasks=[dict(id="q00.task00", room=1)])]
        self.assertEqual(story._compare(step, {}, quests)["links"], ["q00.task00", "q00"])
        with self.assertRaises(Invalid):
            story._compare(dict(step, room=2), {}, quests)

    def test_predecessor_chain_excludes_unselected_side_trip(self):
        steps = [dict(id="a", after=""), dict(id="b", after="a"), dict(id="c", after="a")]
        quests = [dict(id=key, steps=[target], prerequisites=[])
                  for key, target in zip("1234", "abcc")]
        quests[-1]["prerequisites"] = ["1", "2", "3"]
        refs = list(story._dependencies(quests, steps))
        self.assertEqual([r["classification"] for r in refs],
                         ["earlier-anchor", "outside-predecessor-chain", "same-confirmation"])
        with self.assertRaises(Invalid):
            list(story._dependencies(quests, steps[1:]))


if __name__ == "__main__":
    unittest.main()
