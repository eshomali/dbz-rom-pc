"""Verify early and deferred Journal runs, then replay the earned path to III."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re

from campaign import ROOT, SAVE, check
from journal import receipts
from legacy_one import read
from r4_replay import private
from replay_trace import Trace, test_binary

SLOT = Path("saves/legacy-one/slot1.sav")
TEAM = (0, 1, 4, 9, 10)
PAGES = {
    "ii.yamcha": (212, 213, 214),
    "ii.absorb18": (206, 33, 134, 56, *range(218, 243), 1),
    "ii.ship": (211, *range(291, 299)),
    "ii.depart": (302, 303, 305, 306, *range(400, 405), 196),
}
EXPECTED = {f"optional.{n}" for page in PAGES.values() for n in page}
PAY = {1: 250, 298: 250, 196: 500}


def ordinary(lv):
    return min(60, lv) // 3 + 3 * max(0, lv - 60)


def verify(log, deferred):
    check("panicked at" not in log and "test result: FAILED" not in log, "Rust observer failed")
    if deferred:
        check("Revisited 10 paths, 6 field fights, 166 total tasks" in log, "Incomplete postgame")
    prefix = "R6 journal "
    rows = [json.loads(line.removeprefix(prefix)) for line in log.splitlines() if line.startswith(prefix)]
    check(len(rows) == (54 if deferred else 57), "Incomplete Journal trace")
    last = "returned" if deferred else "crossing"
    check(rows[-1]["step"] == last and not rows[-1]["id"], "Missing crossing")
    expected = ({"deferred": (*PAGES["ii.absorb18"], *PAGES["ii.ship"], *PAGES["ii.yamcha"],
                              *PAGES["ii.depart"])} if deferred else PAGES)
    order = [(step, n) for step, ids in expected.items() for n in (0, *ids)]
    check([(r["step"], r["id"]) for r in rows] == [*order, (last, 0)], "Wrong Journal order")
    count = 0
    frames = {}
    for index, row in enumerate(rows):
        step, n = row["step"], row["id"]
        if index:
            check(row["frame"] > rows[index - 1]["frame"], "Reordered controls")
        if n or step == last:
            before = rows[index - 1]
            count += int(n != 0)
            payment = PAY.get(n, 100 if step == "crossing" else 0)
            check(row["z"] == before["z"] + payment, f"Cash changed at {step}/{n}")
            spar = n in PAGES["ii.yamcha"]
            for i in range(len(TEAM)):
                check(row["xp"][i] == before["xp"][i] + (500 if spar else 0), f"XP {step}/{n}")
                normal = ordinary(row["levels"][i]) - ordinary(before["levels"][i])
                check(row["points"][i] - before["points"][i] == normal + (3 if spar and i == 1 else 0),
                      f"Wrong point award at {step}/{n} for {TEAM[i]}")
        check(row["receipts"] == count, f"Duplicate or missing receipt at {step}/{n}")
        frames[step, n] = row["frame"]
    check(count == len(EXPECTED) == 52, "Incomplete payout")
    print(last, count, "claims", rows[-1], flush=True)
    return rows[-1], frames


def compare(regular, early):
    """Require unchanged encounters and account for every XP and Z delta in II."""
    def observations(log, kind):
        return [row.split(maxsplit=5 if kind == "Progress" else -1)
                for row in log.splitlines() if row.startswith(kind + " ii.")]

    total_xp, bonus = 0, 0
    base, paid = observations(regular, "Progress"), observations(early, "Progress")
    # The I departure already includes the first II training objective.
    check(len(base) == len(paid) == 2 * 83, "Expected two complete Legacy II routes")
    for old, new in zip(base, paid):
        check(old[:4] == new[:4], f"Objective or leader changed at {old[1]}")
        if old[2] == "in" and old[1] in PAGES:
            total_xp += 1500 if old[1] == "ii.yamcha" else 0
            bonus += sum(PAY.get(n, 0) for n in PAGES[old[1]])
        check(int(new[4]) == int(old[4]) + bonus, f"Wallet drift at {old[1]}")
        check(json.loads(new[5]) == [n + total_xp for n in json.loads(old[5])], f"XP drift at {old[1]}")
    base, paid = observations(regular, "Combat"), observations(early, "Combat")
    check(len(base) == len(paid) == 41 and all(a[:8] == b[:8] for a, b in zip(base, paid)),
          "Wrong sequence of fights, rounds, leaders or enemy types")
    start = next(i for i, row in enumerate(base) if row[1] == "ii.yamcha")
    for name, rows in [("Regular", base[start:]), ("Early", paid[start:])]:
        totals = {rows[0][i - 1]: sum(int(row[i]) for row in rows) for i in (9, 13, 15, 19)}
        print(name, len(rows), "rounds after sparring unlocked", totals, flush=True)


def cut(controls, frame):
    """Keep the exact run length at a neutral frame even if two waits coalesced."""
    tokens = controls.split(",")
    for i, word in enumerate(tokens):
        keys, duration = re.fullmatch(r"([A-Za-z]+)(\d+)", word).groups()
        if frame <= int(duration):
            return ",".join([*tokens[:i], keys + str(frame)])
        frame -= int(duration)
    raise ValueError("Truncated button stream")


def replay(log, binary, out):
    summary, frames = verify(log, False)
    source = re.search(r"Legacy II: 82 goals, 34 fights, 60 maps, (\d+) inputs.*(legacy-run-\d+)", log)
    check(source and int(source[1]) == summary["frame"], "Missing full Legacy II run")
    earned = private(ROOT / "checks" / source[2])
    buttons = (earned / "second.txt").read_text(encoding="ascii").strip()
    start = earned / SLOT
    old = start.read_bytes()
    with Trace(out / "cross", start, binary) as t:
        end = t.play(buttons)
        check(end["area"][:2] == [1, 1] and end["frame"] == summary["frame"], "No Snake Way arrival")
    checkpoint = out / "cross" / SLOT.with_suffix(".sav.checkpoint")
    crossed = read(checkpoint, "iii.snake_way")
    check(receipts(crossed) == EXPECTED and crossed["story"]["zenie"] == summary["z"], "Lost crossing bonus")
    for name in ("xp", "points"):
        check([crossed["story"]["chars"][i]["rec"][name] for i in TEAM] == summary[name], name)
    with Trace(out / "continue", checkpoint, binary) as t:
        end = t.play("N200")
        check(end["area"][:2] == [1, 1] and [end["party"][i][4] for i in TEAM] == summary["xp"],
              "Changed on Continue")
    print("Verified earned Snake Way checkpoint", checkpoint, flush=True)
    # Disposable copy before any trophy. The original route above is uninterrupted.
    with Trace(out / "departure", start, binary) as t:
        t.play(cut(buttons, frames["ii.depart", 0]) + ",N60," + SAVE + ",N145")
    departure = out / "departure" / SLOT
    doc = read(departure, "ii.area.263")
    check(receipts(doc) == EXPECTED - {f"optional.{i}" for i in PAGES["ii.depart"]}, "Missing early claims")
    with Trace(out / "finale", start, binary) as t:
        t.play(cut(buttons, frames["ii.depart", 404]) + ",N60," + SAVE + ",N145")
    doc = read(out / "finale" / SLOT, "ii.area.263")
    check(receipts(doc) == EXPECTED - {"optional.196"}, "Missing pre-finale receipts")
    check(start.read_bytes() == old, "Modified input")
    return departure


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("early", type=Path, help="WF_R6_JOURNAL=1 stderr for play_legacy_two")
    parser.add_argument("deferred", type=Path, help="WF_R6_JOURNAL=1 stderr for play_third")
    parser.add_argument("--baseline", type=Path, help="play_legacy_two log without Journal rewards")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS"):
        os.environ.pop(flag, None)
    folder = ROOT / "checks/r6/journal" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    print(folder, flush=True)
    verify(private(args.deferred).read_text(encoding="utf-8"), True)
    early = private(args.early).read_text(encoding="utf-8")
    if args.baseline:
        compare(private(args.baseline).read_text(encoding="utf-8"), early)
    slot = replay(early, args.exe or test_binary(), folder)
    print("PASS Journal +1500 XP x 5, +9 Gohan points, +1000 Z on both routes", slot)
