"""Find same-tick HP changes using delayed attacks from recorded guided openings."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from itertools import repeat
from r5_guided import ROOT, Trace, check, commands, play_frames, active


def exchanges(t, ty):
    t.send("mark opening")
    # Pick the first actual damaging tick, not an animation or predicted hit.
    previous = t.state
    # The opening spar takes several fractional hits per whole HP.
    for n in range(1, 3001 if ty == 505 else 481):
        next_row = t.play("N1")
        if not active(next_row, ty):
            return {"status": "left"}
        if next_row["player"][2] < previous["player"][2]:
            break
        previous = next_row
    else:
        return {"status": "no whole HP lost"}
    result = {"status": "interrupted or separate", "contact": n,
              "before": previous["player"], "after": next_row["player"],
              "foe": previous["enemies"][0], "attempts": 0}
    for lead in range(1, min(44, n) + 1):
        t.send("back opening")
        row = t.play(f"N{n - lead}") if n > lead else t.state
        p, e = row["player"], row["enemies"][0]
        dx, dy = e[2] - p[0], e[3] - p[1]
        direction = ("R" if dx > 0 else "L") if abs(dx) >= abs(dy) else ("D" if dy > 0 else "U")
        t.send("mark swing")
        for button in ("B", "A"):
            t.send("back swing")
            result["attempts"] += 1
            if lead > 1:
                keys = direction + button + "1" + (f",N{lead - 2}" if lead > 2 else "")
                left = t.play(keys)
                right = t.play("N1")
            else:
                left = t.state
                right = t.play(direction + button + "1")
            if not active(left, ty) or not active(right, ty):
                continue
            check(right["frame"] == left["frame"] + 1, "Nonconsecutive frames")
            if right["player"][2] < left["player"][2] and right["enemies"][0][4] < left["enemies"][0][4]:
                result.update(status="trade", attack=direction+button, lead=lead,
                              pair=[[r["frame"], r["player"], r["enemies"][0]] for r in (left, right)])
                return result
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--probes", type=Path, required=True)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for path in [args.run, args.probes, args.out]:
        check(path.resolve().is_relative_to((ROOT / "checks").resolve()), "Use a checks directory")
    args.out.mkdir(parents=True)
    os.environ["WF_MUSEUM_PILOT"] = "1"
    results = {}
    for era, file in [("first", "buttons.txt"), ("second", "second.txt")]:
        probe = args.probes / era
        controls = (args.run / file).read_text(encoding="ascii").strip()
        check(controls == (probe / "controls.txt").read_text(encoding="ascii"), "Different controller route")
        frames = [key for key, n in commands(controls) for key in repeat(key, n)]
        slot = args.run / "saves/legacy-one/slot1.sav" if era == "second" else None
        with Trace(args.out / era, slot, args.exe, new_campaign=slot is None) as t:
            for sample in json.loads((probe / "results.json").read_bytes()).values():
                ty = sample["type"]
                row = play_frames(t, frames[t.state["frame"]:sample["start"]])
                check(row["player"] == sample["player"] and active(row, ty), f"Stale route at {ty}")
                results[ty] = exchanges(t, ty)
                check(t.send("back opening") == row, "Branch changed route")
                print(ty, results[ty]["status"], flush=True)
    check(len(results) == 64, "Missing phase")
    (args.out / "exchanges.json").write_text(json.dumps(results, indent=2), encoding="ascii")
    print(Counter(v["status"] for v in results.values()))
    check(all(v.get("attempts", 0) > 0 for v in results.values()), "Unprobed contact")
    check(any(v["status"] == "trade" for v in results.values()), "No simultaneous damage observed")


if __name__ == "__main__":
    main()
