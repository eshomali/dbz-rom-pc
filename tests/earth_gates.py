"""Exercise both East District walls before taking Nimbus on the first school day."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import transition, walk
from legacy_one import read
from replay_trace import Trace, test_binary
from tournament import chase, event, fight, free, move, until
from tournament_verify import compare


def lunch(t):
    t.play("R12,D53")
    move(t, 0, 128)
    transition(t, 2, 2, "D")
    move(t, 0, 216)
    transition(t, 2, 8, "D")
    move(t, 0, 283)
    move(t, 1, 348)
    move(t, 0, 248)
    event(t, 110, "D")
    until(t, "finish lunch", free, 3000, "A,N4")
    transition(t, 2, 9, "D")


def approach(t):
    move(t, 1, 217)
    transition(t, 2, 10, "R")
    walk(t, 201, 29)
    transition(t, 2, 11, "U")
    walk(t, 268, 25)
    transition(t, 2, 90, "U")


def interact(t, number, opening):
    t.play("U39" if number == 517 else "U17")
    pos = t.state["player"][:2]
    event(t, number, "A,N4")
    until(t, "finish gate interaction", free, 1200, "A,N4")
    t.play("U45" if opening else "U15" if number == 517 else "U18")
    flags = t.state["story_flags"]
    check(187 not in flags and (159 in flags) == opening, "Unexpected gate flags")
    if opening:
        check(pos[1] == 224 and t.state["player"][1] < 200, "Failed to cross III03")
    else:
        check(t.state["player"][:2] == pos and pos[1] == (224 if number == 517 else 80),
              "The level wall did not block movement")


def second_wall(t):
    transition(t, 2, 11, "D")
    move(t, 1, 50)
    transition(t, 2, 12, "R")
    # Spend the carried points on Strength in the status menu.
    before = t.send("details")["record"]
    check(before["points"] == 19, "Unexpected carried stat points")
    t.play("S3,N60,A6,N30," + "R6,N12," * 19 + "A6,N30,S6,N60")
    after = t.send("details")["record"]
    check(after["points"] == 0 and after["str_"] == before["str_"] + 19, "Strength allocation failed")
    fight(t)
    walk(t, 172, 126)
    transition(t, 2, 13, "D")
    walk(t, 197, 115)
    transition(t, 2, 14, "R")
    walk(t, 195, 371)
    transition(t, 2, 33, "R")
    walk(t, 224, 91)
    interact(t, 518, False)
    walk(t, 24, 125)
    transition(t, 2, 14, "L")
    walk(t, 18, 298)
    transition(t, 2, 13, "L")
    walk(t, 118, 25)
    transition(t, 2, 12, "U")


def earn(t):
    # Hold off the first group, then use the lunch item from s110.
    t.play("U7,L5," + "A,N8," * 11 + "N8")
    for _ in range(2):
        t.play("LA,L5," * 24 + "N5")
    fight(t)
    hp = t.state["player"][2]
    t.play("S3,N60,r5,N40,A6,N40,A6,N40,B6,N30,S6,N60,B6,N60")
    check(t.state["player"][2] == hp + 40 and free(t.state), "Lunch item did not restore 40 HP")
    for _ in range(48):
        if t.state["player"][6] >= 65:
            break
        area = t.state["area"][1]
        if area == 12:
            walk(t, 178, 120)
            transition(t, 2, 13, "D")
            area = 13
        check(area in (11, 13), "Unexpected training exit")
        transition(t, 2, 12, "R" if area == 11 else "U")
        # Melee can carry the fighter through the west exit before a full clear.
        until(t, "earn XP in 2-12", lambda r: r["area"][:2] != [2, 12]
              or not r["enemies"] and free(r), 2200, chase)
        t.play("N24")
        until(t, "finish training screen", free, 180, "A,N4")
    check(t.state["player"][6:] == [65, 22915], "Unexpected earned level or XP")
    walk(t, 21, 96)
    transition(t, 2, 11, "L")
    walk(t, 270, 25)
    transition(t, 2, 90, "U")
    interact(t, 517, True)


def cross_again(t):
    t.play("U80")
    check(t.state["area"][:2] == [2, 90] and t.state["player"][1] < 200
          and 159 in t.state["story_flags"] and 187 not in t.state["story_flags"],
          "III03 was not open on return")


def return_to_pad(t):
    transition(t, 2, 11, "D")
    transition(t, 2, 90, "U")
    cross_again(t)
    transition(t, 2, 11, "D")
    walk(t, 220, 441)
    transition(t, 2, 10, "D")
    walk(t, 22, 215)
    transition(t, 2, 9, "L")
    walk(t, 246, 36)
    transition(t, 2, 8, "U")
    walk(t, 226, 334, live=True)
    move(t, 0, 162)
    move(t, 1, 291)
    event(t, 11, "A,N4")
    until(t, "open save screen", lambda r: r["menu"] == "Save", 120)
    until(t, "save at East District", free, 600, "A,N4")


def inspect(trace, prefix):
    xp = 15345
    visits, attempts = [], []
    previous = opened = qualified = None
    for row in trace.rows():
        if row["frame"] <= prefix:
            continue
        level, total = row["party"][1][3:]
        area = row["area"][:2]
        flags = row["story_flags"]
        check(row["current"] == 1 and area[0] == 2 and 43 not in flags and 187 not in flags,
              f"Unexpected story change at {row['frame']}")
        if area == [2, 12] and area != previous:
            visits.append(0)
        if total != xp:
            check(area == [2, 12] and total - xp in (70, 90, 140, 160), "Unexpected XP award")
            visits[-1] += total - xp
            xp = total
        if level == 65 and not qualified:
            qualified = [row["frame"], total]
        for script in (517, 518):
            if [script, 0] in row["nodes"]:
                attempts.append([row["frame"], script, area[1], level, total])
        if 159 in flags and not opened:
            opened = row["frame"]
        if opened:
            check(159 in flags, "Lost III03 while returning")
        previous = area
    check([a[1:] for a in attempts] == [[517, 90, 55, 15345], [518, 33, 56, 15575],
                                       [517, 90, 65, 22915]], f"Unexpected attempts {attempts}")
    check(opened and qualified and qualified[1] == 22825 and qualified[0] < attempts[-1][0] < opened,
          "Did not earn level 65 before opening")
    # Each visit offers two 70-XP opponents and one 90-XP opponent. Simultaneous
    # knockouts can show up as one XP change in a controller frame.
    check(Counter(visits) == {230: 31, 140: 2, 160: 1}, f"Unexpected training totals {visits}")
    return dict(attempts=attempts, earned_level_65=qualified, opened=opened, xp_per_visit=visits,
                frames_from_refusal=opened-attempts[0][0], frames=row["frame"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snake_save", type=Path, help="Direct Snake Way start.sav from -TestLegacyThree")
    parser.add_argument("--exe", type=Path, help="Native test binary with replay details support")
    args = parser.parse_args()
    source = args.snake_save.resolve(strict=True)
    original = source.read_bytes()
    check(len(read(source, "iii.snake_way")["progress"]["quests"]) == 141,
          "Expected the direct route with 141 objectives")
    binary = args.exe or test_binary()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="earth-gates-"))
    print("Private traces", out, flush=True)
    with Trace(out / "adaptive", source, binary) as run:
        run.play((ROOT / "tests/inputs/tournament.txt").read_text(encoding="ascii").strip())
        prefix = run.state["frame"]
        check(run.state["area"][:2] == [2, 1] and run.state["player"][6:] == [55, 15345],
              "Unexpected tournament endpoint")
        lunch(run)
        approach(run)
        interact(run, 517, False)
        second_wall(run)
        earn(run)
        return_to_pad(run)
    report = inspect(run, prefix)
    print("PASS earned", report, flush=True)
    slot = run.directory / "saves/legacy-one/slot1.sav"
    before = slot.read_bytes()
    read(slot, "iii.field.2.8.1")
    with Trace(out / "continued", slot, binary) as resumed:
        until(resumed, "resume at East District", free, 200)
        check(resumed.state["area"][:2] == [2, 8] and resumed.state["player"][6:] == [65, 22915]
              and 159 in resumed.state["story_flags"], "Continue lost earned progress")
        walk(resumed, 224, 332, live=True)
        move(resumed, 1, 421)
        transition(resumed, 2, 9, "D")
        approach(resumed)
        cross_again(resumed)
    check(before == slot.read_bytes(), "Continue changed the original pad")
    with Trace(out / "repeat", source, binary) as repeat:
        repeat.play(",".join(run.buttons))
    compare(run.rows(), repeat.rows())
    check(before == (repeat.directory / "saves/legacy-one/slot1.sav").read_bytes(),
          "Cold replays produced different manual saves")
    check(original == source.read_bytes(), "Snake Way save changed")
    report.update(exe_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  save_sha256=hashlib.sha256(original).hexdigest(), repeat=repeat.state["frame"],
                  continued=resumed.state["frame"])
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("PASS cold replay and Continue", out / "results.json")


if __name__ == "__main__":
    main()
