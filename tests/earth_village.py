"""Replay Goten's level-100 wall at Nataday after earning the six available Dragon Balls."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import fly, transition
from earth_children import SITES, step
from legacy_one import read
from replay_trace import Trace, test_binary
from tournament import event, fight, free, until
from tournament_verify import compare


BALLS = {112, 113, 114, 116, 117, 118}
VILLAGE = {107, 108, 109}
WALL = 178
SLOT = "saves/legacy-one/slot1.sav"


def clear(t):
    until(t, "finish scene", free, 3000, "A,N4")


def visit(t, opening):
    step(t, 272, 139)
    t.play("U17")
    r = t.state
    check(r["area"][:2] == [15, 1] and r["current"] == 2 and r["player"][1] in (128, 129)
          and r["player"][6] == (100 if opening else 93) and WALL not in r["story_flags"]
          and BALLS | VILLAGE <= set(r["story_flags"]), "Unexpected approach to III21")
    event(t, 517, "A,N4")
    clear(t)
    t.play("U31")
    check((WALL in t.state["story_flags"]) == opening, "Wrong III21 flag")
    check(t.state["player"][1] < 118 if opening else t.state["player"][1] >= 128,
          "Unexpected III21 collision")


def travel(t, pad, destination):
    step(t, *pad)
    t.play("U2,N2,A2,N12")
    until(t, "reach world map", lambda r: r["area"][:2] == [0, 50] and free(r), 2000, "A,N4")
    fly(t, *destination)


def cross(t):
    step(t, 268, 29)
    transition(t, 15, 2, "U")
    check(WALL in t.state["story_flags"] and t.state["player"][6:] == [100, 578500],
          "Lost the earned wall or level")


def route(t):
    clear(t)
    flags = set(t.state["story_flags"])
    check(t.state["area"][:2] == [9, 1] and t.state["current"] == 2
          and t.state["player"][6:] == [93, 336260] and BALLS <= flags
          and not (VILLAGE | {WALL, 115}) & flags, "Expected the six-ball Thieves Den pad")

    # The sixth ball changes the departure scene. Let it take Goten to the village.
    step(t, 48, 240)
    t.play("U2,N2,A2,N12")
    t.play(",".join(["A,N4"] * 400))
    check(t.state["area"][:2] == [15, 1] and free(t.state), "Missed the Nataday arrival")
    step(t, 156, 226)
    t.play("U50")
    clear(t)
    t.play("N24")
    clear(t)
    check(t.state["area"][:2] == [15, 33] and 108 in t.state["story_flags"], "Missed priest")
    step(t, 96, 204)
    transition(t, 15, 1, "D")
    step(t, 272, 144)
    t.play("U3,N4,A2,N30")
    clear(t)
    visit(t, False)

    # Spend nine points from the search on strength, then return to the first den room.
    t.play("S3,N60,A6,N30," + "R4,N8," * 9 + "A6,N30,S6,N60")
    travel(t, (392, 632), SITES[8][1])
    for i in range(32):
        check(t.state["area"][:2] == [9, 1] and t.state["player"][6] < 100,
              "Unexpected training start")
        step(t, 284, 92)
        transition(t, 9, 2, "R")
        check(sorted(e[1] for e in t.state["enemies"]) == [47, 47, 108, 108],
              "Missing opponents in Thieves Den")
        fight(t)
        check(t.state["player"][7] == 336260 + (i + 1) * 7570, "XP mismatch")
        step(t, 21, 92)
        transition(t, 9, 1, "L")

    travel(t, (48, 240), (2161, 857, 71, 71))
    visit(t, True)
    cross(t)
    step(t, 172, 284)
    transition(t, 15, 1, "D")
    step(t, 468, 592)
    t.play("A,N32,A2,N25")
    check(t.state["menu"] == "Save", "Expected the village save menu")
    clear(t)


def inspect(t):
    attempts = []
    xp = 336260
    for r in t.rows():
        check(not {115, 119, 128, 149} & set(r["story_flags"]), "Unexpected story progress")
        check(r["current"] == 2, "Unexpected fighter")
        current = r["party"][2][4]
        if current != xp:
            check(r["area"][:2] == [9, 2] and current > xp, "Unexplained XP")
            xp = current
        if [517, 0] in r["nodes"]:
            attempts.append([r["frame"], *r["party"][2][3:]])
    check([a[1:] for a in attempts] == [[93, 336260], [100, 578500]], "Unexpected III21 attempts")
    return dict(attempts=attempts, frames=t.state["frame"], wins=128, clears=32)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start", type=Path, help="Unedited 9-1 pad immediately after the sixth ball")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    source = args.start.resolve(strict=True)
    original = source.read_bytes()
    read(source, "iii.field.9.1.1")
    binary = args.exe or test_binary()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="earth-village-"))
    print("Private traces", out, flush=True)
    with Trace(out / "first", source, binary) as first:
        route(first)
    report = inspect(first)
    print("PASS village", report, flush=True)
    slot = first.directory / SLOT
    read(slot, "iii.field.15.1.1")
    with Trace(out / "continued", slot, binary) as resumed:
        clear(resumed)
        check(resumed.state["current"] == 2
              and BALLS | VILLAGE | {WALL} <= set(resumed.state["story_flags"]),
              "Lost village progress on Continue")
        step(resumed, 272, 146)
        resumed.play("U35")
        check(resumed.state["player"][1] < 118, "Wall returned after Continue")
        cross(resumed)
    with Trace(out / "repeat", source, binary) as repeat:
        repeat.play(",".join(first.buttons))
    compare(first.rows(), repeat.rows())
    check(slot.read_bytes() == (repeat.directory / SLOT).read_bytes(), "Cold replay save mismatch")
    check(original == source.read_bytes(), "Source save changed")
    report.update(exe_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  save_sha256=hashlib.sha256(original).hexdigest(), repeat=repeat.state["frame"],
                  continued=resumed.state["frame"])
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS cold replay and Continue", out / "results.json")


if __name__ == "__main__":
    main()
