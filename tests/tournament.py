"""Play through the Other World Tournament using controller inputs alone."""
import argparse
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check, CONTINUE
from legacy_one import play, read
from replay_trace import Trace, commands, test_binary
from tournament_classic import classic_training
from tournament_verify import compare, summarize, verify_windows


def free(r):
    return (r["player"] is not None and not (r["busy"] or r["running"] or r["menu"] or r["arrival"])
            and r["fade"] == "Normal")


def until(t, reason, condition, limit, buttons="N"):
    last = t.state["frame"] + limit
    while not condition(t.state):
        value = buttons(t.state) if callable(buttons) else buttons
        if t.state["frame"] + sum(n for _, n in commands(value)) > last:
            t.send("picture")
            raise RuntimeError(f"{reason} timed out at {t.state} in {t.directory}")
        t.play(value)


def talk(t, flag, limit=3000):
    until(t, f"finish scene for flag {flag}", lambda r: flag in r["flags"] and free(r), limit, "A,N4")


def room(t, area, buttons, limit=340):
    until(t, f"enter {area}", lambda r: r["area"][:2] == [1, area], limit, buttons)


def move(t, axis, target, limit=300):
    sign = 1 if t.state["player"][axis] < target else -1
    direction = ("RL", "DU")[axis][int(sign < 0)]
    until(t, f"walk {direction} to {target}", lambda r: sign * (target - r["player"][axis]) <= 0,
          limit, direction)


def grounds(t):
    room(t, 11, "D")
    talk(t, 3)
    t.play("N20")
    move(t, 1, 213)
    until(t, "approach the training grounds", lambda r: r["running"], 340, "R")
    talk(t, 6)
    room(t, 12, "R")
    talk(t, 7)


def chase(r):
    if not r["player"] or r["menu"] or r["running"] or r["busy"] or not r["enemies"]:
        return "A,N4"
    x, y = r["player"][:2]
    _, _, a, b, _ = min(r["enemies"], key=lambda e: (e[2] - x) ** 2 + (e[3] - y) ** 2)
    dx, dy = a - x, b - y
    h, v = "R" if dx > 0 else "L", "D" if dy > 0 else "U"
    # Walk into striking range, then face the target between attack edges.
    if max(abs(dx), abs(dy)) > 24:
        return (h if abs(dx) > 5 else "") + (v if abs(dy) > 5 else "") + "4"
    d = h if abs(dx) > abs(dy) else v
    return f"{d}A,{d}4"


def fight(t):
    until(t, "defeat opponents", lambda r: not r["enemies"] and free(r), 3000, chase)
    t.play("N24")


def second(t):
    move(t, 1, 90)
    move(t, 0, 254)
    room(t, 13, "U")
    until(t, "trigger second group", lambda r: r["running"], 200, "U")
    talk(t, 8)
    fight(t)


def third(t):
    move(t, 1, 190)
    move(t, 0, 293)
    room(t, 14, "D")
    until(t, "trigger third group", lambda r: r["running"], 200, "D")
    talk(t, 9)
    fight(t)


def duel(t):
    move(t, 1, 214)
    room(t, 15, "R")
    until(t, "approach duel", lambda r: r["running"] or r["enemies"], 200, "R")
    until(t, "meet challenger", lambda r: r["enemies"] and free(r), 1800, "A,N4")
    fight(t)
    talk(t, 10)


def event(t, number, key, limit=360):
    until(t, f"trigger s{number}", lambda r: any(n[0] == number for n in r["nodes"]), limit, key)


def snake(t):
    until(t, "gain control on Snake Way", free, 260)
    move(t, 1, 176)
    event(t, 39, "R")
    talk(t, 1)
    room(t, 2, "R", 560)
    until(t, "leave the fog", free, 140)
    move(t, 0, 340)
    room(t, 5, "U")
    until(t, "cross the lobby", free, 150)
    room(t, 3, "U")
    until(t, "enter Yemma's office", free, 150)
    move(t, 0, 205)
    move(t, 1, 360)
    event(t, 48, "A,N4")
    talk(t, 2)
    move(t, 0, 149)
    move(t, 1, 256)
    move(t, 0, 112)
    move(t, 1, 248)
    event(t, 55, "A,N4")
    until(t, "finish the attendant's dialogue", free, 1200, "A,N4")
    room(t, 4, "U")
    until(t, "arrive at the exit", free, 140)
    move(t, 1, 402)
    move(t, 0, 352)
    event(t, 61, "U")
    until(t, "reach the mansion", lambda r: r["area"] == [1, 10, 1] and free(r), 3500, "A,N4")
    move(t, 1, 338)
    event(t, 11, "A,N4")
    until(t, "mansion save prompt", lambda r: r["menu"] == "Save", 60)
    until(t, "save on the pad", free, 500, "A,N4")
    until(t, "release controls", lambda r: not r["held"], 4)
    move(t, 1, 286)


def training(t):
    grounds(t)
    fight(t)
    second(t)
    third(t)
    duel(t)


def gate(t):
    check(t.state["player"][6] == 65 and 10 in t.state["flags"], "Unqualified for the gate")

    def approach(r):
        if r["running"]:
            return "A,N4"
        x, y = r["player"][:2]
        if y > 137:
            return "U"
        if y < 128:
            return "D"
        if abs(x - 256) > 4:
            return "R" if x < 256 else "L"
        return "U" if y > 130 or r["player"][5] != 1 else "A,N4"

    until(t, "open Goku's level 65 gate", lambda r: 157 in r["flags"] and free(r), 1600, approach)
    room(t, 16, "U")


def cave(t):
    until(t, "enter cave", free, 150)
    move(t, 1, 167)
    t.play("l2,N10")  # Select the beam.
    until(t, "break the barrier", lambda r: 11 in r["flags"], 200, "B")
    t.play("N")
    room(t, 17, "U")
    event(t, 96, "N")
    until(t, "finish the chest scene", free, 1600, "A,N4")
    t.play("l2,N10,B10,UB38")  # Instant Transmission, target the chest.
    event(t, 99, "N")
    talk(t, 12, 5200)
    event(t, 101, "U")


def tournament(t):
    until(t, "opening match", lambda r: r["enemies"] and free(r), 6000, "A,N4")
    event(t, 102, chase, 5200)
    event(t, 103, chase, 6200)
    until(t, "Gohan's first playable scene", lambda r: r["area"] == [2, 1, 1]
          and r["current"] == 1 and 13 in r["flags"] and free(r), 5100, "A,N4")
    t.play("N20")
    move(t, 0, 150, 40)


def course(t):
    snake(t)
    training(t)
    gate(t)
    cave(t)
    tournament(t)

def windows(out, source, trace):
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    slot.write_bytes(source.read_bytes())
    buttons = ",".join(trace.buttons)
    every = 111
    rows = play(profile, "cold", CONTINUE, buttons, every)
    verify_windows(trace, rows, every)
    before, pad = read(source, "iii.snake_way"), read(slot, "iii.grand_kai")
    check(pad["history"] == before["history"] and pad["progress"] == before["progress"]
          and pad["story"]["play_frames"] > before["story"]["play_frames"],
          "Manual save lost the campaign or failed to advance")
    check(slot.read_bytes() == (trace.directory / "saves/legacy-one/slot1.sav").read_bytes(),
          "Observer and Windows pad files differ")
    return slot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snake_save", type=Path, help="Unedited direct-route start.sav from -TestLegacyThree")
    parser.add_argument("--exe", type=Path, default=None, help="Native test binary from -Test")
    args = parser.parse_args()
    source = args.snake_save.resolve(strict=True)
    before = read(source, "iii.snake_way")
    check(len(before["progress"]["quests"]) == 141, "Expected the direct route with 141 objectives")
    binary = args.exe or test_binary()
    inputs = ROOT / "tests/inputs"
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="tournament-"))
    print("Private traces", out, flush=True)
    report = {}
    with Trace(out / "adaptive", source, binary) as first:
        course(first)
    report["adaptive"] = summarize(first)
    print("PASS adaptive", first.state["frame"], flush=True)
    with Trace(out / "fixed", source, binary) as fixed:
        fixed.play((inputs / "tournament.txt").read_text(encoding="ascii").strip())
    compare(first.rows(), fixed.rows())
    report["fixed"] = summarize(fixed)
    print("PASS identical cold traces", fixed.state["frame"], flush=True)
    # Exercise the packaged Windows launcher independently, once per cold trace.
    first_slot = windows(out / "launch-one", source, first)
    second_launch = out / "launch-two"
    slot = windows(second_launch, source, fixed)
    check(first_slot.read_bytes() == slot.read_bytes(), "Cold Windows saves differ")
    saved = slot.read_bytes()
    with Trace(out / "pad", slot, binary) as pad:
        training(pad)
        gate(pad)
        cave(pad)
        tournament(pad)
    report["pad"] = summarize(pad, reload=True)
    for key in ("party", "flags", "player", "years"):
        check(report["pad"][key] == report["fixed"][key], f"Different {key} after Continue")
    rows = play(second_launch / "profile", "reload", CONTINUE, ",".join(pad.buttons), 111)
    verify_windows(pad, rows, 111)
    check(slot.read_bytes() == saved, "Continue unexpectedly changed the manual save")
    print("PASS both Windows launches and pad reload", pad.state["frame"], flush=True)
    with Trace(out / "classic", binary=binary) as reference:
        reference.play((inputs / "story-first-save.txt").read_text(encoding="ascii").strip())
        classic_training(reference)
        gate(reference)
        cave(reference)
        tournament(reference)
    report["classic"] = summarize(reference, classic=True)
    print("PASS Classic reference", reference.state["frame"], flush=True)
    check(before == read(source, "iii.snake_way"), "Source changed")
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS", out / "results.json")


if __name__ == "__main__":
    main()
