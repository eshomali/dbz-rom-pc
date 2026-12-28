"""Postgame regression for the pyramid flight followed by Goten's final Pilaf wall."""
import argparse
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth_children import flight, step, switch
from replay_trace import Trace, test_binary
from tournament import event, free, until


def visit(t, level):
    until(t, "pyramid pad", free, 400)
    r = t.play("N50")
    check(r["area"] == [14, 1, 1] and {149, 166, 167, 177} <= set(r["story_flags"])
          and not {168, 408}.intersection(r["story_flags"]), "Expected a fresh postgame departure")
    if r["current"] == 4:
        switch(t, 96, 232, "L3,N20,L", 2)
    check(t.state["current"] == 2 and t.state["player"][6] == level, "Expected Goten at the tested level")
    flight(t, 9)  # The first Pilaf wall and the last share a landing site.
    check(408 not in t.state["story_flags"], "Previous visit suppressed the new wall")
    step(t, 256, 92)
    r = t.play("U24,N4")
    check(72 <= r["player"][1] <= 73 and 168 not in r["story_flags"], "Open approach before A")
    event(t, 517, "A,N4")
    until(t, "Pilaf wall", free, 1200, "A,N4")
    r = t.play("U21")
    if level < 145:
        check(168 not in r["story_flags"] and 72 <= r["player"][1] <= 73,
              "Underlevel Goten bypassed Pilaf")
    else:
        check(168 in r["story_flags"] and r["player"][1] <= 56, "No crossing after opening")
        until(t, "enter 10-2", lambda s: s["area"][:2] == [10, 2] and free(s), 400, "U3")
        t.play("N24")
        until(t, "return through 10-1", lambda s: s["area"][:2] == [10, 1] and free(s), 400, "D3")
        r = t.play("D49")
        check(168 in r["story_flags"] and r["player"][1] > 80, "Pilaf return blocked")
    print(t.directory.name, level, t.state["player"][7], t.state["frame"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("under", type=Path, help="14-1 pad after Vegeta's wall, level 126 Goten")
    parser.add_argument("qualified", type=Path, help="14-1 pad with level 145 Goten")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="pyramid-flight-"))
    print(root, flush=True)
    for name, slot, level in [("blocked", args.under, 126), ("opened", args.qualified, 145)]:
        with Trace(root / name, slot, args.exe or test_binary()) as t:
            visit(t, level)


if __name__ == "__main__":
    main()
