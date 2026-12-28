"""Test III01 after leaving a trainee alive, using native controller input only."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from campaign import ROOT, check
from legacy_one import read
from replay_trace import Trace, test_binary
from tournament import (chase, duel, event, fight, free, gate, grounds, move, room,
                        second, snake, talk, training, until)
from tournament_verify import ROUTE, compare


def partial(t, xp, remaining):
    until(t, "earn trainee XP", lambda r: free(r) and r["player"][7] >= xp, 3000, chase)
    t.play("N24")
    check(t.state["player"][7] == xp and len(t.state["enemies"]) == remaining,
          "Defeated an unexpected number of trainees")


def recover(t):
    grounds(t)
    fight(t)
    second(t)
    move(t, 1, 190)
    move(t, 0, 293)
    room(t, 14, "D")
    until(t, "trigger third group", lambda r: r["running"], 200, "D")
    talk(t, 9)
    partial(t, 21904, 1)
    duel(t)
    check(t.state["player"][6:] == [64, 22304], "Unexpected post-duel level or XP")

    # The first visit also triggers the level gate lesson.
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

    event(t, 517, approach, 1500)
    until(t, "dismiss denial", free, 1200, "A,N4")
    position = t.state["player"][:2]
    t.play("U15")
    check(free(t.state) and t.state["player"][:2] == position and 157 not in t.state["flags"],
          "The under-level gate failed to block northward movement")
    move(t, 1, 130)
    room(t, 14, "L")
    until(t, "regain control in training room", free, 180)
    enemies = t.state["enemies"]
    check(len(enemies) == 4 and all(e[1] == 86 and e[4] > 0 for e in enemies),
          "Four living trainees did not return")
    partial(t, 22829, 3)
    move(t, 1, 214)
    room(t, 15, "R")
    until(t, "return to gate", free, 180)
    move(t, 1, 130)


def audit(trace, missed):
    areas, departures, awards, attempts = [], [], [], []
    prev = opened = crossed = None
    for r in trace.rows():
        area = r["area"]
        if not areas or areas[-1] != area:
            if areas and areas[-1] == [1, 14, 1]:
                departures.append([e[0] for e in prev["enemies"] if e[1] == 86 and e[4] > 0])
            areas.append(area)
            if area == [1, 16, 1]:
                crossed = r["frame"]
        level, xp = r["party"][0][3:]
        if not awards or awards[-1][-1] != xp:
            awards.append([r["frame"], area[1], level, xp])
        if [517, 0] in r["nodes"]:
            check(r["current"] == 0 and 10 in r["flags"] and area == [1, 15, 1],
                  "Unexpected fighter or gate location")
            attempts.append([r["frame"], level, xp])
        if 157 in r["flags"] and opened is None:
            check(area == [1, 15, 1] and r["current"] == 0 and [level, xp] == [65, 22829]
                  and attempts and attempts[-1][1:] == [65, 22829], "Gate opened early")
            opened = r["frame"]
        prev = r

    detour = [[1, 14, 1], [1, 15, 1]] if missed else []
    check(areas == ROUTE[:11] + detour + ROUTE[11:12], f"Unexpected route {areas}")
    check(opened and crossed and opened < crossed and free(r) and r["player"][2] > 0 and 157 in r["flags"],
          "Failed to regain control past the open gate")
    check([a[1:] for a in attempts] == ([[64, 22304]] if missed else []) + [[65, 22829]],
          f"Unexpected gate attempts {attempts}")
    check([len(group) for group in departures] == ([1, 3] if missed else [0]),
          f"Unexpected survivors at the room exits {departures}")
    gains = [(12, 525)] * 2 + [(13, 525)] * 3 + [(14, 525)] * (3 if missed else 4)
    gains += [(15, 400)] + ([(14, 525)] if missed else [])
    check(awards[0][2:] == [60, 17704] and
          [(b[1], b[3] - a[3]) for a, b in zip(awards, awards[1:])] == gains,
          f"Unexpected XP awards {awards}")
    if missed:
        check(departures[0][0] in departures[1], "No proof of defeating a respawned trainee")
        check(attempts[0][0] < awards[-1][0] < attempts[-1][0] < opened,
              "Missing recovery between denial and opening")
    return dict(awards=awards, survivors=departures, attempts=attempts,
                opened=opened, crossed=crossed, control=r["frame"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snake_save", type=Path, help="Direct-route start.sav from -TestLegacyThree")
    parser.add_argument("--exe", type=Path, help="Native test binary from -Test")
    args = parser.parse_args()
    source = args.snake_save.resolve(strict=True)
    original = source.read_bytes()
    check(len(read(source, "iii.snake_way")["progress"]["quests"]) == 141,
          "Expected the direct route with 141 objectives")
    binary = args.exe or test_binary()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="tournament-recovery-"))
    print("Private traces", out, flush=True)
    result = dict(save_sha256=hashlib.sha256(original).hexdigest(),
                  exe_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    for name, route in (("baseline", training), ("missed", recover)):
        with Trace(out / name, source, binary) as trace:
            snake(trace)
            route(trace)
            gate(trace)
            until(trace, "control after crossing", free, 180)
        result[name] = audit(trace, name == "missed")
        print(name, result[name], flush=True)

    with Trace(out / "repeat", source, binary) as repeat:
        repeat.play(",".join(trace.buttons))
    compare(trace.rows(), repeat.rows())
    check(original == source.read_bytes(), "Source changed")
    missed = result["missed"]
    result["frames"] = dict(
        extra_to_open=missed["opened"] - result["baseline"]["opened"],
        attempt_to_award=missed["awards"][-1][0] - missed["attempts"][0][0],
        attempt_to_open=missed["opened"] - missed["attempts"][0][0],
        attempt_to_cross=missed["crossed"] - missed["attempts"][0][0],
        identical_repeat=repeat.state["frame"])
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print("PASS", result["frames"])


if __name__ == "__main__":
    main()
