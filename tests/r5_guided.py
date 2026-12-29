"""Exercise guided encounters from earned controller streams in a private observer."""
import argparse
from collections import Counter
from itertools import groupby, repeat
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from replay_trace import ROOT, Trace, commands, check, test_binary
from r4_opponents import opponents
from r5_native_inputs import PLANS, controls


def play_frames(t, frames):
    return t.send(" ".join(f"{k},{len(list(v))}" for k, v in groupby(frames)))


def active(row, ty):
    return (row["player"] and row["player"][2] > 0 and row["enemies"]
            and row["enemies"][0][1] == ty and row["enemies"][0][4] > 0)


def measure(t, ty):
    first = t.send("mark fight")
    stats = set()
    evidence = {}
    for plan, moves in PLANS.items():
        energy = plan in ("shield", "pulse")
        if energy and "low" in stats:
            continue
        old = t.send("back fight")
        for step, token in enumerate(moves):
            keys = controls(plan, token, step, old)
            if energy and step >= 3 and old["energy"][1] <= 9:
                keys = "rB2" if step % 12 else "r1,rB3"
            now = t.play(keys)
            if not active(now, ty):
                break
            pl = now["player"]
            foe = now["enemies"][0]
            conditions = {
                "punch": plan == "melee" and now["state"] == "Punch",
                "skill": plan in ("skill", "holdskill") and now["state"] == "Skill",
                "guard": plan == "guard" and now["state"] == "Block",
                "low": energy and now["energy"][1] <= 1,
                "trade": now["frame"] == old["frame"] + 1 and pl[2] < old["player"][2]
                         and foe[4] < old["enemies"][0][4],
                "landed": plan.startswith("rush") and foe[4] < old["enemies"][0][4],
                "hurt": plan.startswith("rush") and pl[2] < old["player"][2],
                "off_axis": abs(pl[0] - foe[2]) > 10 and abs(pl[1] - foe[3]) > 10,
                "wall": plan in ("L", "R", "U", "D") and now["collision"]
                        and now["collision"][" URDL".index(plan)] == 0
                        and now["state"] in ("Idle", "Walk") and pl[:2] == old["player"][:2],
            }
            for key, found in conditions.items():
                if found and key not in stats:
                    stats.add(key)
                    evidence[key] = [plan, now["frame"] - first["frame"], pl, foe,
                                     now["collision"], now["energy"]]
            old = now
            if energy and "low" in stats:
                break
    check(first == t.send("back fight"), f"Changed state in {ty}")
    return {"type": ty, "start": first["frame"], "leader": first["current"],
            "player": first["player"], "area": first["area"], "samples": evidence}


def observe(out, run, exe, second):
    file = "second.txt" if second else "buttons.txt"
    path = out / ("second" if second else "first")
    slot = run / "saves/legacy-one/slot1.sav" if second else None
    controls = (run / file).read_text(encoding="ascii").strip()
    inputs = [mask for mask, n in commands(controls) for mask in repeat(mask, n)]
    results = {}
    with Trace(path, slot, exe, new_campaign=not second) as t:
        for offset in range(0, len(inputs), 24):
            row = play_frames(t, inputs[offset:offset+24])
            if not row["enemies"] or row["arrival"] or row["busy"] or row["fade"] != "Normal":
                continue
            ty = row["enemies"][0][1]
            if 500 <= ty < 1300 and ty not in results and active(row, ty):
                results[ty] = measure(t, ty)
                print(file, ty, sorted(results[ty]["samples"]), flush=True)
        check(t.state["frame"] == len(inputs), "Nonlinear route")
    (path / "controls.txt").write_text(controls, encoding="ascii")
    (path / "results.json").write_text(json.dumps(results, indent=2), encoding="ascii")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    for d in (args.run, args.out):
        check(d.resolve().is_relative_to((ROOT / "checks").resolve()), "Use checks only")
    os.environ["WF_MUSEUM_PILOT"] = "1"
    exe = args.exe or test_binary()
    results = observe(args.out, args.run, exe, False)
    results.update(observe(args.out, args.run, exe, True))
    counts = Counter(k for row in results.values() for k in row["samples"])
    print(len(results), "stages", counts)
    check(results.keys() == opponents().keys(), "Unexpected or missing encounter")
    check(all(counts[k] == 64 for k in ("punch", "skill", "guard", "off_axis", "wall", "low")),
          "Missing action or unverified condition")


if __name__ == "__main__":
    main()
