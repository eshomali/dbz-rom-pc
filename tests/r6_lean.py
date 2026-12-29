"""Replay the two optional training skips from a local earned checkpoint through credits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import ROOT, check, digest, private
from replay_trace import Trace, commands, test_binary

TAIL = ROOT / "tests/inputs/r6-lean.txt"
BRANCH = 46_320
FRAMES = 175_014
# Digest of controller masks only, two little-endian bytes per tick.
CONTROL_DIGEST = "906d82e45b84a8608ea9e04af228dc2b1f2044ddf1d72000806d0a43d954fed8"


def buttons(prefix):
    """Take exactly BRANCH input frames, then expand a counted sequence per line."""
    remaining, parts = BRANCH, []
    for token in prefix.read_text(encoding="ascii").strip().split(","):
        (_, duration), = commands(token)
        length = min(remaining, duration)
        parts.append(token.rstrip("0123456789") + str(length))
        remaining -= length
        if not remaining:
            break
    check(not remaining, "Incomplete run017 input prefix")
    for line in TAIL.read_text(encoding="ascii").splitlines():
        count, group = line.split()
        repeat = int(count)
        check(0 < repeat <= FRAMES, "Invalid controller repeat")
        parts.extend([group] * repeat)
    controls = ",".join(parts)
    checksum = sha256()
    total = 0
    for mask, length in commands(controls):
        checksum.update(mask.to_bytes(2, "little") * length)
        total += length
    check(total == FRAMES and checksum.hexdigest() == CONTROL_DIGEST, "Unexpected controller stream")
    return controls


def review(rows):
    milestones, flags, events, menus = {}, {}, {}, {}
    # (room, active fighter, enemy) verifies the combat encounter as well as its story outcome.
    encounters = {((20, 5), 1, 118), ((20, 7), 0, 119), ((20, 7), 6, 120),
                  ((21, 26), 0, 121), ((19, 3), 0, 60), ((19, 3), 4, 60)}
    hp = {}
    previous = None
    deaths = []
    count = 0
    for count, row in enumerate(rows, 1):
        check(row["frame"] == count, "Missing frame")
        room = tuple(row["area"][:2])
        leader = row["current"]
        goku, gohan = (fighter[3] for fighter in row["party"][:2])
        player = row["player"]
        if row["state"] == "Dying" and previous != "Dying":
            deaths.append(count)
        previous = row["state"]
        if count == 1:
            check(room == (8, 1) and leader == 1 and (goku, gohan) == (151, 126), "Wrong starting checkpoint")
        if count < BRANCH:
            continue
        if count == BRANCH:
            check(room == (20, 5) and leader == 1 and goku == 151 and 185 in row["story_flags"]
                  and 136 not in row["story_flags"], "Missing Gohan 140 crossing")
        check(gohan == 140 and 151 <= goku <= 154, "Unexpected training after branch")
        for flag in row["story_flags"]:
            if 136 <= flag <= 149:
                flags.setdefault(flag, count)
        for event, _ in row["nodes"]:
            if 458 <= event <= 463 or 474 <= event <= 477:
                events.setdefault(event, count)
        if row["menu"] in ("Credits", "Title"):
            menus.setdefault(row["menu"], count)
        if player:
            for enemy in row["enemies"]:
                encounter = room, leader, enemy[1]
                if encounter in encounters and enemy[4] > 0:
                    label = f"{room[0]}-{room[1]}/{leader}/{enemy[1]}"
                    hp[label] = min(hp.get(label, player[2]), player[2])
        if count in (62_318, 65_029, 98_146, 108_627, 151_978):
            milestones[count] = (room, leader, goku)
    check(count == FRAMES and row["menu"] == "Title", "Incomplete endgame")
    check(deaths == [15_865], "Expected only the original prefix retry")
    check(list(flags) == list(range(136, 150)), "Missing or reordered rescue and ending flags")
    check(list(events) == [474, 475, 476, 477, 458, 459, 460, 461, 462, 463], "Missing boss transition")
    check(len(hp) == len(encounters) and min(hp.values()) > 0, "Missing fight or knockout")
    check(milestones == {
        62_318: ((20, 5), 0, 151), 65_029: ((20, 7), 0, 152),
        98_146: ((21, 25), 0, 153), 108_627: ((0, 50), 0, 153), 151_978: ((0, 50), 0, 154),
    }, "Wrong handoff, boss level or postgame")
    check(flags[149] < menus["Credits"] < menus["Title"], "Missing credits or title")
    return dict(frames=count, branch=BRANCH, flags=flags, events=events, menus=menus,
                checkpoints=milestones, minimum_hp=hp, deaths=deaths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slot", type=Path, required=True, help="Earned run017 starting slot")
    parser.add_argument("--prefix", type=Path, required=True, help="Original run017 controller file")
    parser.add_argument("--out", type=Path, required=True, help="New directory inside checks")
    parser.add_argument("--exe", type=Path, help="Release native test executable")
    args = parser.parse_args()
    slot, dest = private(args.slot), private(args.out)
    controls = buttons(private(args.prefix))
    binary = (args.exe or test_binary()).resolve(strict=True)
    original = digest(slot)
    with Trace(dest, slot, binary) as replay:
        replay.play(controls)
    check(original == digest(slot) == digest(dest / "start.sav"), "Starting checkpoint changed")
    result = review(replay.rows())
    result.update(observer=digest(binary), trace=digest(dest / "trace.jsonl"), source=original,
                  buttons=CONTROL_DIGEST, save=digest(dest / "saves/legacy-one/slot1.sav"))
    (dest / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print("PASS", dest / "result.json")


if __name__ == "__main__":
    main()
