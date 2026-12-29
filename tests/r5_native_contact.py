"""Delay native attacks to the observed first enemy hit on the earned route."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import islice, repeat
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_contact import exchanges, play_frames
from r5_native import CASES, CHAIN, SLOT, Trace, check, commands, digest, load, private


class ChangedTarget(Exception):
    pass


class SingleTarget:
    """Exclude scene changes and split or summoned opponents from exchange evidence."""

    def __init__(self, trace):
        self.trace = trace
        self.send = trace.send
        self.area = self.state["area"]
        self.entity = self.state["enemies"][0][:2]

    @property
    def state(self):
        return self.trace.state

    def play(self, buttons):
        row = self.trace.play(buttons)
        if (row["running"] or row["area"] != self.area or len(row["enemies"]) != 1
                or row["enemies"][0][:2] != self.entity):
            raise ChangedTarget
        return row


def sweep(root, out, binary, reference, run, indexes):
    src = root / "verified" / f"run{run:03}"
    inputs = (src / "buttons.txt").read_text(encoding="ascii").strip()
    stream = (key for key, n in commands(inputs) for key in repeat(key, n))
    results = {}
    with Trace(out, src / "start.sav", binary) as t:
        for index in indexes:
            _, ty, start, *_ = CASES[index]
            first = play_frames(t, islice(stream, start - t.state["frame"]))
            marker = reference["cases"][str(index)]
            check(first["frame"] == start and first["enemies"] == marker["enemies"]
                  and all(first[k] == marker["opening"][k]
                          for k in ("area", "player", "current", "party", "story_flags")),
                  f"Different opening at {index}")
            saved = digest(out / SLOT)
            try:
                row = exchanges(SingleTarget(t), ty)
                if "contact" in row:
                    p, e = row["before"], row["foe"]
                    gap = max(abs(e[2] - p[0]), abs(e[3] - p[1]))
                    if gap > 120:
                        row = {"status": "outside 120 px", "gap": gap}
            except ChangedTarget:
                row = {"status": "target or scene changed"}
            check(t.send("back opening") == first, "Opening not restored")
            check(digest(out / SLOT) == saved, "Exchange changed the pad")
            results[index] = row
            print(index, ty, row["status"], row.get("attempts"), flush=True)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--exe", type=Path, required=True)
    args = p.parse_args()
    root, out = private(args.root), private(args.out)
    binary = args.exe.resolve(strict=True)
    reference = load(root / "native.json")
    check(reference["chain"] == CHAIN and reference["observer"] == digest(binary),
          "Use the route observer")
    os.environ["WF_MUSEUM_PILOT"] = "1"
    out.mkdir(parents=True)
    groups = {}
    for i, (run, ty, *_) in enumerate(CASES):
        enemies = reference["cases"][str(i)]["enemies"]
        if (i not in (43, 52, 53, 55) and len(enemies) == 1
                and enemies[0][1] == ty and enemies[0][4] > 0):
            groups.setdefault(run, []).append(i)

    def worker(run):
        return sweep(root, out / f"run{run:03}", binary, reference, run, groups[run])

    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for report in pool.map(worker, groups):
            results.update(report)
    check(len(results) == sum(map(len, groups.values())), "Missing exchange")
    (out / "exchanges.json").write_text(json.dumps(results, indent=2), encoding="ascii")
    print(Counter(v["status"] for v in results.values()))
    guardian = results[27]
    check(guardian["status"] == "trade" and guardian["pair"][1][0] == 67969,
          "Missing simultaneous Guardian exchange")


if __name__ == "__main__":
    main()
