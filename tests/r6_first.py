"""Check committed first attempts, then replay the same buttons from two clean launches."""
import argparse
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

from campaign import QUICK, ROOT, check, run
from legacy_one import ARGS, read
from r4_replay import digest, private
from replay_trace import Trace, commands, test_binary

SLOT = Path("saves/legacy-one/slot1.sav")
CHECKPOINT = SLOT.with_suffix(".sav.checkpoint")
TEAM = (0, 1, 4, 9, 10)
EXPECTED_XP = [17704, 15345, 13586, 15178, 13607]
LOSSES = ["i.burter", "i.ginyu", "i.restore", "ii.imperfect", "ii.future.cell"]


def generate(exe, out):
    log = out / "first.log"
    with log.open("wb") as file:
        subprocess.run([exe, "--ignored", "--exact", "legacy_test::first::first_attempt",
                        "--test-threads=1", "--nocapture"], cwd=ROOT, check=True, stdout=file,
                       stderr=subprocess.STDOUT, timeout=300)
    text = log.read_text(encoding="utf8")
    check("test result: ok. 1 passed" in text, "Missing first-attempt test")
    rows = [json.loads(line.removeprefix("R6 first ")) for line in text.splitlines()
            if line.startswith("R6 first ")]
    last = rows[-1]
    check(last["kind"] == "crossing" and last["xp"] == EXPECTED_XP, "Unexpected crossing")
    folder = private(ROOT / "checks" / last["run"])
    buttons = folder / "buttons.txt"
    check(sum(n for _, n in commands(buttons.read_text("ascii"))) == last["frame"], "Missing inputs")
    return rows, buttons


def verify_rounds(rows, frames):
    rounds, retries, tasks = [], [], []
    for index, row in enumerate(rows[:-1]):
        key = row["id"]
        if row["kind"] == "done":
            tasks.append(key)
            continue
        if row["kind"] == "continue":
            before, after = rows[index - 1], rows[index + 1]
            check(not before["won"] and row["death"] == before["end"] and
                  row["title"] == row["death"] + 913 and row["ready"] == row["death"] + 1207 and
                  frames[row["title"]]["menu"] == "Title", f"Wrong recovery at {key}")
            check(before["id"] == key == after["id"] and after["phase"] == 1 and
                  after["attempt"] == before["attempt"] + 1 and after["pad"] == row["ready"],
                  f"Missing rematch at {key}")
            pad, resumed = frames[before["pad"]], frames[row["ready"]]
            for field in ("area", "player", "current", "party", "story_flags", "enemies", "menu"):
                check(pad[field] == resumed[field], f"{field} changed after Continue at {key}")
            retries.append(key)
            continue
        check(row["kind"] == "round", f"Unknown event at {key}")
        rounds.append(row)
        start, end = frames[row["start"]], frames[row["end"]]
        check(start["current"] == row["leader"] and start["player"][2:4] == [row["hp"], row["ep"]]
              and start["player"][6:] == [row["level"], row["xp"]]
              and [e[1] for e in start["enemies"]] == [row["foe"]], f"Wrong opening at {key}")
        check(end["player"][2] == row["left"] and (row["left"] > 0) == row["won"]
              and bool(end["enemies"]) != row["won"], f"Wrong outcome at {key}")
        nxt = rows[index + 1]
        expected = "continue" if not row["won"] else "done" if row["phase"] == row["phases"] else "round"
        check(nxt["id"] == key and nxt["kind"] == expected, f"Lost sequence at {key}")
        if expected == "round":
            check(nxt["phase"] == row["phase"] + 1 and nxt["attempt"] == row["attempt"],
                  f"Wrong phase at {key}")
    phases = {(r["id"], r["phase"]) for r in rounds}
    wins = [(r["id"], r["phase"]) for r in rounds if r["won"]]
    check(len(wins) == len(phases) == 58 and set(wins) == phases, "Missing phase victory")
    encounters = {r["id"] for r in rounds}
    check(len(encounters) == 50 and len(tasks) == len(set(tasks)) == 141, "Missing objectives")
    # Count an encounter only if its final phase fell during the original attempt.
    first = Counter(r["id"].partition(".")[0] for r in rounds
                    if r["won"] and r["attempt"] == 1 and r["phase"] == r["phases"])
    check(first == {"i": 17, "ii": 28} and retries == LOSSES and len(rounds) == 63,
          f"Reassess first attempts and losses {first}, {retries}")
    print(f"First attempt {sum(first.values())}/50, {len(rounds)} rounds, KOs {retries}")
    return tasks


def verify_slots(out, script, tasks, reference):
    native = out / "native"
    for name in (SLOT, CHECKPOINT):
        check((native / name).read_bytes() == (out / "observer" / name).read_bytes(),
              f"Release replay changed {name}")
    manual = read(native / SLOT, "ii.area.007")
    check(manual["progress"]["quests"]["ii.future.cell"] == "active" and
          manual["story"]["zenie"] == 815, "Lost the pre-fight slot")
    cp = read(native / CHECKPOINT, "iii.snake_way")
    check(cp["history"] == ["era.i-to-ii", "era.ii-to-iii"] and
          cp["progress"]["quests"] == dict.fromkeys(tasks, "complete"), "Wrong completion history")
    check([cp["story"]["chars"][i]["rec"]["xp"] for i in TEAM] == EXPECTED_XP and
          cp["story"]["zenie"] == 915 and cp["story"]["equipment"] == [1], "Reward drift")
    observed = read(script.with_name("arrival.sav"), "iii.snake_way")
    # The observer holds neutral for a short time after the real checkpoint.
    check(observed["story"].pop("play_frames") - cp["story"].pop("play_frames") == 28
          and observed == cp, "Progress changed at Snake Way")
    if reference:
        baseline = read(private(reference), "iii.snake_way")
        baseline["story"].pop("play_frames")
        for doc in (cp, baseline):
            doc["story"].pop("lf_bias")
            for char in doc["story"]["chars"]:
                char["rec"].pop("hp")
                char["rec"].pop("ep")
        check(cp == baseline, "Persistent progress differs from direct route")
    print("QUICK checkpoint", native / CHECKPOINT, digest(native / CHECKPOINT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, help="Windows Rust test executable")
    parser.add_argument("--baseline", type=Path, help="Optional private play_third start.sav")
    args = parser.parse_args()
    exe = (args.exe or test_binary()).resolve(strict=True)
    out = private(ROOT / "checks" / "r6" / "first" / datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    print("First-pass run", out, flush=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    with patch.dict(os.environ, env, clear=True):
        rows, script = generate(exe, out)
        total = rows[-1]["frame"]
        print("Buttons", script, total, digest(script), flush=True)
        run(out / "native", *ARGS, "--launcher-keys", QUICK, "--input-file", script,
            "--frames", str(total), "--size", "480x320")
        # Request frame records without per-sprite sampling. No bookmarks or seeks.
        with patch.dict(os.environ, WF_R5_IMPACTS="1"):
            with Trace(out / "observer", binary=exe, new_campaign=True) as trace:
                end = trace.play(script.read_text("ascii"))
        check(end["frame"] == total and end["area"] == [1, 1, 1], "Incomplete cold replay")
        needed = {row[k] for row in rows for k in ("pad", "start", "end", "title", "ready") if k in row}
        frames = {r["frame"]: r for r in trace.rows() if r["frame"] in needed}
        tasks = verify_rounds(rows, frames)
        verify_slots(out, script, tasks, args.baseline)


if __name__ == "__main__":
    main()
