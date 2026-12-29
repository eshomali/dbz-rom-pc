"""Measure pursuit during a 30-tick sidestep, then neutral, from each guided opening."""
import argparse
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_guided import active, commands, opponents, play_frames, Trace
from r5_native import SLOT, check, digest, private


def branch(t, ty, origin, key, frames):
    check(t.send("back movement") == origin, "inconsistent opening")
    initial = origin["player"][2]
    hits = []
    loss = 0
    for tick in range(1, frames + 1):
        row = t.play((key if tick <= 30 else "N") + "1")
        check(row["current"] == origin["current"] and active(row, ty), "interrupted opening")
        hp = row["player"][2]
        if hp < initial - loss:
            hits.append(tick)
        loss = initial - hp
        if tick == 30:
            position = row["player"][:2]
    return dict(key=key, first=hits[0] if hits else None, damage=loss, position=position,
                last=row["player"][:2], enemy=row["enemies"][0][2:4])


def opening(t, ty, spec):
    # Some openings still have a previous punch, stun or dialogue recovery.
    # Require a real displacement difference from the neutral branch.
    origin = t.send("mark origin")
    for delay in range(0, 181, 6):
        t.send("back origin")
        if delay:
            t.play("N" + str(delay))
        first = t.send("mark movement")
        x, y = first["player"][:2]
        u, v = first["enemies"][0][2:4]
        keys = "NLR" if abs(v-y) >= abs(u-x) else "NUD"
        coords = []
        for key in keys:
            t.send("back movement")
            coords.append(t.play(key + "30")["player"][:2])
        if coords[1] != coords[0] or coords[2] != coords[0]:
            break
    else:
        raise AssertionError(f"No observed lateral movement at {ty}")
    probes = [branch(t, ty, first, key, 168 if spec["goal"].startswith("i.") else 180)
              for key in keys]
    check(first == t.send("back movement") and origin == t.send("back origin"), "movement leaked")
    return dict(phase=spec["stage"], goal=spec["goal"], style=spec["style"],
                fighter=first["current"], frame=first["frame"], room=first["area"],
                xy=[x, y], at=[u, v], probes=probes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "out", "exe"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    out, run = private(args.out), private(args.run)
    out.mkdir(parents=True)
    os.environ["WF_MUSEUM_PILOT"] = "1"
    roster, rows = opponents(), {}
    files = {}
    for controls in ("buttons.txt", "second.txt"):
        primary = controls == "buttons.txt"
        folder = out / ("first" if primary else "second")
        files[controls] = digest(run / controls)
        masks = commands((run / controls).read_text(encoding="ascii").strip())
        frames = [mask for mask, n in masks for _ in range(n)]
        with Trace(folder, None if primary else run / SLOT, args.exe, new_campaign=primary) as t:
            for offset in range(0, len(frames), 24):
                row = play_frames(t, frames[offset:offset+24])
                if not row["enemies"] or row["arrival"] or row["busy"] or row["fade"] != "Normal":
                    continue
                kind = row["enemies"][0][1]
                if kind in roster and kind not in rows and active(row, kind):
                    rows[kind] = opening(t, kind, roster[kind])
                    print(kind, *(q["damage"] for q in rows[kind]["probes"]), flush=True)
            check(t.state["frame"] == len(frames), "changed control stream")
    check(rows.keys() == roster.keys(), "missing windows")
    data = dict(observer=digest(args.exe), controls=files, slot=digest(run / SLOT), results=rows)
    (out / "motion.json").write_text(json.dumps(data, indent=2), encoding="ascii")


if __name__ == "__main__":
    main()
