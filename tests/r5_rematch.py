"""Restart on preserved defeat slots which have a complete winning input suffix."""
import argparse
from itertools import repeat
import os
from pathlib import Path
from r5_native import CASES, SLOT, TRAINING, check, commands, digest, line_state, load, private, Trace
from r5_guided import play_frames


def verify(root, out, exe):
    os.environ["WF_MUSEUM_PILOT"] = "1"
    report = load(root / "native.json")
    complete = []
    for i, (run, _, start, end, _, _) in enumerate(CASES):
        if i in TRAINING:
            continue
        row = report["cases"][str(i)]
        route = root / "verified" / f"run{run:03}"
        retry = root / "retry" / f"{i:02}" / SLOT
        check(digest(retry) == row["loss"]["slot"], f"Wrong retry save {i}")
        if digest(route / "start.sav") != digest(retry):
            continue
        sequence = (route / "buttons.txt").read_text(encoding="ascii").strip()
        inputs = [k for k, n in commands(sequence) for k in repeat(k, n)]
        with Trace(out / f"{i:02}", retry, exe) as t:
            opener = play_frames(t, inputs[:start])
            check(line_state(opener) == row["opening"] and opener["enemies"] == row["enemies"],
                  f"Different opponent or party on retry {i}")
            victory = play_frames(t, inputs[start:end])
            check(line_state(victory) == row["last"], f"Different result {i}")
            after = play_frames(t, inputs[end:end + (250 if i == 39 else 3)])
            check(line_state(after) == row["exit"], f"Different reward or callback {i}")
            check(digest(t.directory / SLOT) == digest(retry), f"Changed checkpoint {i}")
            complete.append(i)
    check(complete == [32, 38, 39, 40, 43, 44], "Unexpected set of replayable saves")
    print("PASS fresh-process rematches", complete)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    verify(private(args.root), private(args.out), args.exe.resolve(strict=True))
