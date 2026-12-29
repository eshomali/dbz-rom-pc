"""Repeat story encounters with every blank action and its neighboring attacks under observation."""
import argparse
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, run

BLANK = {(141, 1): 0, (142, 1): 0, (142, 2): 0, (192, 19): 55}
ROUTES = {
    13: [(64, "ambush", 990), (302504, "portal", 1600)],
    32: [(16652, "ninja", 1800)],
}


def recipe(index):
    return [dict(at=t, label=label, steps=[[0, n]]) for t, label, n in ROUTES[index]]


def fixture(i):
    return ROOT/f"checks/r4close/stable/run{i:03}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    for index in (32, 13):
        plan = recipe(index)
        run(fixture(index), plan, args.output/f"run{index:03}", binary=args.exe, each=True,
            everything=True, frames=True, stop=plan[-1]["at"], watch=[141, 142, 192], blank=BLANK)
