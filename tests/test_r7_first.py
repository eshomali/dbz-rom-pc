"""Synthetic regression cases for the Legacy I item census and route joins."""

import unittest

from tools.audit import r7_first as audit
from tools.inventory.rom import Invalid


def fields():
    # Synthetic coordinates and order, preserving only the aggregate invariants.
    counts = dict(audit.FIELD)
    rows = []

    def add(room, item, pos, covered=False):
        counts[item] -= 1
        rows.append(dict(room=room, index=len(rows), item=item, at=(pos, 0),
                         cover=len(rows) if covered else None))

    add(30, 19, 0)
    add(30, 32, 0)
    add(31, 12, 1)
    add(31, 33, 1)
    add(14, 12, 2, True)
    for item, count in counts.items():
        for _ in range(count):
            add(40 if len(rows) < 28 else len(rows) % 19,
                item, len(rows), len(rows) < 28)
    return rows


def receipts():
    steps, plays = [], {"Full": {}, "Main": {}}
    for name, count in audit.SIDE_PATHS.items():
        town = name in {"Toy boat", "Flowers for Sue", "Missing cat"}
        for n in range(count):
            key = f"{name}-{n}"
            steps.append({"path": name, "id": key})
            for run, values in plays.items():
                values[key] = dict(order=n, xp=5 if key == "Nest rescue-1" else 0,
                                   route=run if town or run == "Full" else "Postgame",
                                   cash=125 if n == count - 1 else 0)
    for values in plays.values():
        values["i.crater"] = {"order": 50}
    return steps, plays


class FirstItems(unittest.TestCase):
    def setUp(self):
        self.rows = fields()
        self.spawns = {i: str(i) for i in audit.FAMILY if i not in audit.FIELD and i != 21}
        self.grants = dict(audit.GRANTS)

    def census(self):
        return audit.inventory(self.rows, self.spawns, self.grants)

    def test_roles(self):
        summary = self.census()
        self.assertEqual((summary["sites"], summary["items"], summary["quest_spawns"]),
                         (232, 29, 21))

    def test_stacked_position_is_two_distinct_rewards(self):
        self.rows[1]["at"] = (800, 800)
        with self.assertRaises(Invalid):
            self.census()

    def test_overlap_requires_cover(self):
        self.rows[4]["cover"] = None
        with self.assertRaises(Invalid):
            self.census()

    def test_quest_reward_is_not_a_spawn(self):
        self.spawns[21] = "new"
        with self.assertRaises(Invalid):
            self.census()

    def test_duplicate_grant_id_still_has_a_distinct_witness(self):
        del self.grants[1]
        with self.assertRaises(Invalid):
            self.census()

    def test_payment_timing(self):
        steps, plays = receipts()
        audit.side_receipts(steps, plays)
        for key, field, value in [("Nest rescue-0", "xp", 5), ("Nest rescue-1", "route", "Main"),
                                  ("Missing cat-1", "order", 51), ("Toy boat-0", "cash", 125),
                                  ("Lost capsules-1", "cash", 0)]:
            steps, plays = receipts()
            plays["Main"][key][field] = value
            with self.subTest(key=key), self.assertRaises(Invalid):
                audit.side_receipts(steps, plays)


if __name__ == "__main__":
    unittest.main()
