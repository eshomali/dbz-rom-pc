"""Cross-check Phase 8H completion receipts and trades from ordinary gameplay."""
from collections import Counter
import re

from campaign import check
from r7_native_recipes import LAUNDRY, PROTOTYPES, RECIPES


FIXED = {
    82: 49, 83: 83, 99: 5, 115: 8, 208: 63, 315: 141, 316: 15, 370: 20,
    371: 18, 423: 21, 425: 142, 426: 146, 432: 147, 433: 61, 440: 141,
    441: 93, 442: 143, 490: 41,
}
MEET = {"i.tien", "i.chiaotzu", "i.yamcha", "i.puar", "i.river.warning", "i.solar"}
TRAINING = {"gear.training.gloves", "gear.training.tabi", "gear.lab.outfit"}
FIELDS = {f"ii.field.{n}" for n in (8, 38, 39, 40, 47, 48, 67, 97, 138, 148,
                                   153, 154, 156, 205, 211, 217, 230, 272, 322)}
PATROLS = {f"ii.patrol.{room}.{n}" for room, size in ((38, 4), (39, 4), (40, 4), (49, 3),
                                                     (109, 1), (186, 7), (322, 1))
           for n in range(size)} | {"ii.patrol.49.clear"}


def permanent(progress):
    rewards = set(progress["rewards"])
    events = set(progress["events"])
    check(MEET | TRAINING <= rewards, "Missing early conversation or gear receipt")
    check(sum(x.startswith("i.break.") for x in events) == 112, "Missing obstacle")
    check(FIELDS | PATROLS <= events, "Missing field or patrol receipt")
    check({f"i.pack.{tag}{n}" for tag, size in (("h", 6), ("b", 3))
           for n in range(size)} <= events, "Missing satchel refills")
    check({f"ii.catch.{n}" for n in range(3)} <= events, "Missing fishing receipts")


def native_flags(scripts, flags):
    """Only literal script writes. This does not count discovery or dynamic flag expressions."""
    written, cleared = set(), set()
    for source in scripts:
        for action, key in re.findall(r"\b(set|clear)_flag\(\s*([0-9]+)\s*\)", source):
            (written if action == "set" else cleared).add(int(key))
    expected = written - cleared
    observed = {8 * index + bit for index, byte in enumerate(flags)
                for bit in range(8) if byte & (1 << bit)}
    check(expected <= observed, f"Unresolved native script flags {sorted(expected - observed)}")
    return len(expected)


def recipe(item):
    if item in LAUNDRY:
        return [4, 20], 185, 371, 373 + list(LAUNDRY).index(item)
    return [4, 31], 199, 383, 385 + list(PROTOTYPES).index(item)


def exchanges(rows):
    fixed = set()
    complete = set()
    pending = {}
    for leg in rows:
        previous = None
        for frame, area, nodes, scouter, flags, bag in leg["trades"]:
            inventory = Counter(bag)
            if previous is None:
                previous = inventory
                continue
            gained, spent = inventory - previous, previous - inventory
            previous = inventory
            for node in nodes:
                if node in FIXED and gained[FIXED[node]]:
                    fixed.add(node)
            for item in RECIPES:
                room, event, base, tag = recipe(item)
                ready = [base, base + 1, tag]
                if area[:2] == room and event in nodes:
                    check(event != 199 or scouter, "Prototype before Scouter upgrade")
                    if flags == [base, tag] and spent[item]:
                        pending[item] = "paid"
                    if flags == ready and gained[RECIPES[item]]:
                        check(pending.get(item) == "ready", f"Missing hand-in for {item} at {frame}")
                        complete.add(item)
                        del pending[item]
                # Readiness is set outside the desk room. Both the adjacent
                # hall and the longer trip to another Capsule Corp. room work.
                if area[:2] != room and flags == ready and pending.get(item) == "paid":
                    pending[item] = "ready"
    check(fixed == set(FIXED), f"Missing gear events {sorted(set(FIXED) - fixed)}")
    check(complete == set(RECIPES) and not pending, f"Missing trades {sorted(set(RECIPES) - complete)}")
    return dict(fixed_events=len(fixed), distinct_trades=len(complete))
