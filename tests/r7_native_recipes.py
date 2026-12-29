"""Replay six earned post-credit trips and verify every Capsule Corp. conversion."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
import tempfile

from campaign import ROOT, check
from r4_replay import digest, private
from r5_native import SLOT
from replay_trace import Trace, test_binary

sys.path.insert(0, str(ROOT))
from tools.audit.r4_natural import stream

ORIGIN = "234abd430fbb515bc9b66338aef38c16b824e751cad97331a6a518f3644ff3de"
# Source map, pickups in collection order, hand-ins in order, private input recording.
TRIPS = {
    "81wash": ((10, 31), (81,), (1, 81),
               "30ea8a822fc171fa1ff8ca55ec402a5da35924ca958c5e8768e37f628fc4a177"),
    "104tech": ((10, 4), (114, 80, 47, 4), (4, 47, 80),
                "96ec593abb12f626e99852b07445ccd59806882f7ad453293f10e0834aa3de0e"),
    "14tech": ((14, 2), (47, 114, 3), (3, 1, 114, 47),
               "0af19256243453a89fd11c9215456e1e9d12fa52f104a2ee31b4542542ef4e1d"),
    "18wash": ((18, 3), (46, 79), (1, 46, 79),
               "cf8436ed4af3ad9286e44c43745d29cc72f448e2ef7bca16519e75ce4ee7d57c"),
    "9wash": ((9, 2), (45, 113, 78), (1, 45, 78, 113),
              "70d472ca6ae2d9feb08fe3466e3a73ef46dc50a88ffda31174cc7dce6a7a6018"),
    "2wash": ((18, 6), (2,), (2, 1),
              "c210262a217eabe2e2f2d539f2bdd90616b09e758331bf9a98423e10c44de4aa"),
}
# The ordered flags identify the deposited item until collection.
LAUNDRY = {3: 30, 2: 17, 1: 9, 46: 64, 45: 54, 81: 108, 79: 98, 78: 87, 113: 134, 114: 159}
PROTOTYPES = {4: 33, 47: 70, 80: 105}
RECIPES = LAUNDRY | PROTOTYPES
ITEMS = set(RECIPES) | set(RECIPES.values())


def changes(folder):
    """Check every held mask. Yield only recipe state or gear changes."""
    previous = previous_flags = None
    flags = []
    for row in stream(folder):
        bag = row["equipment"]
        if row["story_flags"] != previous_flags:
            previous_flags = row["story_flags"]
            now = [n for n in previous_flags if 371 <= n <= 387]
        else:
            now = flags
        if previous is None:
            check(not now and [n for n in bag if n in ITEMS] == [1], "Unexpected initial gear or order")
        elif bag != previous or now != flags:
            gain = list((Counter(bag) - Counter(previous)).elements())
            cost = list((Counter(previous) - Counter(bag)).elements())
            # Bandanas and an incidental drop on the way are unrelated to these recipes.
            if now != flags or ITEMS.intersection(gain + cost) or row["area"][:1] == [4]:
                yield row, now, gain, cost
        flags, previous = now, bag
    check(not flags, "Unclaimed order at end of trip")
    return row["frame"]


def verify(folder):
    area, drops, orders, stamp = TRIPS[folder.name]
    check(digest(private(folder / "start.sav")) == ORIGIN, "Wrong start")
    check(digest(private(folder / "buttons.txt")) == stamp, "Wrong controls")
    events = changes(folder)
    result = dict(pickups={}, trades={})

    def expect(room, flags, gain=None, cost=None, script=None):
        event = next(events, None)
        check(event, f"Missing change in {room}, expected flags {flags}")
        row, observed, added, removed = event
        frame = row["frame"]
        check(tuple(row["area"][:2]) == room and observed == flags
              and added == ([] if gain is None else [gain])
              and removed == ([] if cost is None else [cost]),
              f"Unexpected change at {frame} in {row['area']}, flags {observed}, +{added} -{removed}")
        if script:
            check(any(n == script for n, _ in row["nodes"]), f"Missing event {script} at {frame}")
            if script == 199:
                check(153 in row["story_flags"], "Prototype trade before the Scouter upgrade")
        return frame

    for item in drops:
        result["pickups"][item] = expect(area, [], gain=item)
    for item in orders:
        if item in LAUNDRY:
            room, script, pending, tag = (4, 20), 185, 371, 373 + list(LAUNDRY).index(item)
        else:
            room, script, pending, tag = (4, 31), 199, 383, 385 + list(PROTOTYPES).index(item)
        ready = [pending, pending + 1]
        paid = expect(room, [pending, tag], cost=item, script=script)
        away = expect((4, 21), ready + [tag])
        received = expect(room, ready + [tag], gain=RECIPES[item], script=script)
        expect(room, ready, script=script)
        cleared = expect(room, [])
        result["trades"][item] = dict(output=RECIPES[item], paid=paid, away=away,
                                      received=received, cleared=cleared)
    try:
        extra = next(events)
    except StopIteration as end:
        result["frames"] = end.value
    else:
        raise RuntimeError(f"Unexpected further change at {extra[0]['frame']}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("credited", type=Path, help="Private r7_native_credits.py output folder")
    parser.add_argument("controls", type=Path, help="Private directory with six .txt controller recordings")
    command = parser.add_mutually_exclusive_group()
    command.add_argument("--exe", type=Path, help="Windows observer for a fresh replay")
    command.add_argument("--review", type=Path, help="Check existing full traces without playing")
    args = parser.parse_args()
    seed = private(args.credited / "return" / SLOT)
    check(digest(seed) == ORIGIN, "Expected the earned Epilogue return slot")
    controls = private(args.controls)
    runs = {}
    report = dict(origin=ORIGIN, runs=runs)
    if args.review:
        out = private(args.review)
    else:
        for key in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT", "WF_R6_DIALOG"):
            os.environ.pop(key, None)
        os.environ["WF_MUSEUM"] = "1"
        binary = args.exe or test_binary()
        report["observer"] = digest(binary)
        out = Path(tempfile.mkdtemp(dir=controls))
    print("Private traces", out, flush=True)
    for name, (_, _, _, stamp) in TRIPS.items():
        recording = private(controls / (name + ".txt"))
        check(digest(recording) == stamp, f"Wrong {name} controls")
        folder = private(out / name)
        if not args.review:
            with Trace(folder, seed, binary) as t:
                t.play(recording.read_text("ascii"))
        runs[name] = verify(folder)
        runs[name]["trace"] = digest(private(folder / "trace.jsonl"))
        print("PASS", name, runs[name]["frames"], runs[name]["trades"], flush=True)
    check({n for run in runs.values() for n in run["trades"]} == RECIPES.keys(), "Missing recipes")
    check(digest(seed) == ORIGIN, "Original slot changed")
    if not args.review:
        (out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print("PASS 10 laundry and 3 prototype conversions,", sum(x["frames"] for x in runs.values()), "frames")


if __name__ == "__main__":
    main()
