"""Capture surviving hits on ledge patrols and wildlife, then replay earned field branches."""
import argparse
import json
import os
from pathlib import Path
import re

from campaign import check
from earth import walk
from r4_replay import private
from r5_patrol_poses import BRANCHES
from r5_patrols import SLOT, prefix
from replay_trace import Trace, test_binary
from tournament import chase


def approach(path, opening, binary, sheet, enemy):
    with Trace(path, binary=binary, new_campaign=True) as trace:
        trace.play(opening + ",N20")
        check(trace.state["area"] == [99, 6, 1], "Missing boat detour")
        if sheet == 1080:
            trace.play("E2,N5," + "D2,N5," * 3 + "R2,N5," * 3 + "A2,N180")
            check(trace.state["area"] == [99, 5, 1], "Unexpected Flight destination")
            walk(trace, 1104, 248, limit=5200, tolerance=1, live=True, quiet=True)
            target = (1072, 64)
        else:
            walk(trace, 1183, 368, tolerance=2, live=True, quiet=True)
            target = (96, 720)
        trace.play("N4,Ar2,N180")
        check(trace.state["area"] == [99, 5, 1], "Unexpected landing")
        walk(trace, *target, tolerance=1, live=True, quiet=True)
        trace.play("R,N3")
        foes = trace.state["enemies"]
        check(len(foes) == 1 and foes[0][1] == enemy, f"Expected patrol {enemy}")
        health = foes[0][4]
        for _ in range(95):
            if not trace.state["enemies"]:
                break
            trace.play(chase(trace.state))
        trace.play("N60")
    verify_hurt(trace, sheet, enemy, health)


def wildlife(path, opening, binary, sheet, enemy, target):
    # After revival the first-level beam can deal fractional damage. Shoot
    # horizontally and release after the first pulse to leave the target alive.
    with Trace(path, binary=binary, new_campaign=True) as trace:
        trace.play(opening + ",N18")
        check(trace.state["area"] == [99, 17, 1] and trace.state["current"] == 0,
              "Expected Goku on the snowy pass")
        trace.play("E2,N5," + "D2,N5," * 3 + "R2,N5," * 2 + "A2,N180")
        check(trace.state["area"] == [99, 3, 1], "Missing return to the landing")
        walk(trace, *target, limit=1050, tolerance=1, live=True, quiet=True)
        trace.play("R,N3")
        foes = trace.state["enemies"]
        check(len(foes) == 1 and foes[0][1] == enemy and foes[0][4] == 1024,
              f"Expected one-HP wildlife {enemy}")
        trace.play("l2,N5,B25,N80")
        foes = trace.state["enemies"]
        check(len(foes) == 1 and foes[0][1] == enemy and 0 < foes[0][4] < 1024,
              f"Expected nonlethal beam damage on {enemy}")
    verify_hurt(trace, sheet, enemy, 1024, {54, 55, 56})


def verify_hurt(trace, sheet, enemy, health, frames=None):
    path = trace.directory
    surviving = {row["frame"] for row in trace.rows()
                 if any(n[1] == enemy and 0 < n[4] < health for n in row["enemies"])}
    with (path / "pixels.jsonl").open("rb") as source:
        hits = [r for r in map(json.loads, source)
                if r["tick"] in surviving and r["sheet"] == sheet and r["kind"] == "enemy"
                and r["raw"] == 10 and r["pixels"] > 0 and (not frames or r["frame"] in frames)]
    check(hits and (not frames or {r["frame"] for r in hits} == frames), f"Missing hurt on {sheet}")
    check(all((path / "pixels" / f"{hit['tick']}.png").is_file() for hit in hits), "Missing capture")
    print(sheet, "hurt at", hits[0]["tick"], "changed pixels", hits[0]["pixels"], flush=True)


def replay_branches(run, proofs, out, binary):
    os.environ["WF_R4_PIXELS"] = "1"
    for name in BRANCHES:
        paths = [private(p / name) for p in proofs if (p / name / "start.sav").is_file()]
        check(len(paths) == 1, f"Expected one earned branch for {name}")
        controls = private(paths[0] / "buttons.txt").read_text(encoding="ascii").strip()
        with Trace(out / name, private(paths[0] / "start.sav"), binary) as trace:
            trace.play(controls)
            print(name, trace.state["frame"], flush=True)
    with Trace(out / "island", private(run / SLOT), binary) as trace:
        trace.play(prefix(private(run / "second.txt"), 36500))
        print("island", trace.state["frame"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--proof", type=Path, nargs="+", help="Also replay the R5 field proof directories")
    args = parser.parse_args()
    log = private(args.log).read_text(encoding="utf-8-sig")
    step = re.search(r"step \d+ i\.detour\.boat room 5 frame (\d+)", log)
    check(step, "Missing boat detour in Legacy II route")
    buttons = prefix(private(args.run / "buttons.txt"), int(step[1]))
    os.environ.pop("WF_MUSEUM_PILOT", None)
    os.environ.pop("WF_MUSEUM", None)
    observer = (args.exe or test_binary()).resolve(strict=True)
    for sheet, enemy in ((1101, 1758), (1080, 1757)):
        approach(private(args.out / f"early-{sheet}"), buttons, observer, sheet, enemy)
    step = re.search(r"step \d+ i\.snow\.child room 16 frame (\d+)", log)
    check(step, "Missing return to Earth in Legacy II route")
    buttons = prefix(private(args.run / "buttons.txt"), int(step[1]))
    for sheet, enemy, target in ((1090, 1656, (664, 592)), (1097, 1629, (496, 432))):
        wildlife(private(args.out / f"wildlife-{sheet}"), buttons, observer, sheet, enemy, target)
    if args.proof:
        replay_branches(private(args.run), [private(p) for p in args.proof], private(args.out), observer)
