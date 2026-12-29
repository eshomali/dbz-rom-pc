"""Replay both earned Gero routes in fresh profiles and save at the lab."""
import argparse
from datetime import datetime
import os
from pathlib import Path

from campaign import ROOT, SAVE, check
from legacy_one import read
from r4_replay import private
from replay_trace import Trace, test_binary

SLOT = Path("saves/legacy-one/slot1.sav")


def xp(row):
    return [row["party"][i][4] for i in (0, 1, 4, 9, 10)]


def run(earned, binary, output):
    os.environ.pop("WF_MUSEUM_PILOT", None)
    os.environ.pop("WF_R4_PIXELS", None)
    earned = private(earned)
    trails = {key: (earned / f"gero-ii.{key}.txt").read_text(encoding="ascii").strip()
              for key in ("cliff", "trail")}
    prefix, button, _ = trails["trail"].partition(",Al2,")
    check(button and trails["cliff"].startswith(prefix + ",A2,"), "Expected matching North Pass inputs")
    result = None
    for key, sequence in trails.items():
        folder = output / key
        with Trace(folder, earned / SLOT, binary) as t:
            win = t.play(prefix)
            check(win["area"] == [99, 73, 1] and win["current"] == 10, "Expected Piccolo at North Pass")
            t.send("picture")
            (folder / "frame.png").rename(folder / "choice.png")
            final = t.play(sequence[len(prefix) + 1:])
            check(final["area"] == [99, 77, 1] and final["current"] == 10, "Wrong lab arrival")
            fights = []
            for row in t.rows():
                for _, ty, *rest in row["enemies"]:
                    if ty in (607, 608, 609) and (not fights or ty != fights[-1]):
                        check(row["current"] == 10, "A different hero entered the chase")
                        fights.append(ty)
            check(fights == ([607, 608, 609] if key == "cliff" else [607, 609, 608]), fights)
            check([v - u for u, v in zip(xp(win), xp(final))] == [390] * 4 + [644], "Incorrect XP")
            check(result is None or xp(final) == result, "Reward changed with route")
            result = xp(final)
            t.play("N60," + SAVE + ",N120")
        saved = read(folder / SLOT, "ii.area.254")
        quests = saved["progress"]["quests"]
        check(all(quests.get(k) == "complete" for k in ("ii.track", "ii.cliff", "ii.trail"))
              and quests.get("ii.wake") == "active", "Unexpected chase progress")
        with Trace(output / (key + "-continue"), folder / SLOT, binary) as t:
            loaded = t.play("N180")
            check(loaded["area"] == final["area"] and xp(loaded) == result
                  and loaded["current"] == 10 and not loaded["enemies"], "Changed on Continue")
        print(key, "PASS", fights, final["frame"], "frames to lab, XP", result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("earned", type=Path, help="checks/legacy-run-* from WF_R5_GERO=1")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    destination = ROOT / "checks" / "r5" / ("gero-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    print(destination, flush=True)
    run(args.earned, args.exe or test_binary(), destination)
