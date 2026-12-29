"""Play the Trilogy training course and check the first gate, retry and Classic refusal."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from journal import receipts
from legacy_one import read
from r4_replay import digest, private
from r5_native import SLOT, lose
from replay_trace import Trace, test_binary
from tournament import (approach_gate, duel, event, fight, free, gate, grounds, move, room,
                        second, snake, talk, training, until)
from tournament_recovery import audit, recover
from tournament_verify import ROUTE


def refused(t, classic=False):
    event(t, 517, approach_gate, 1500)
    t.play("N150")
    text = t.send("details").get("dialog")
    check(text, "No active dialogue at the first gate")
    hint = ("level 65", "Go left", "always return")
    if classic:
        check(not any(part in text for part in hint), "Trilogy hint leaked into Classic")
    else:
        check(all(part in text for part in hint), "Missing training hint")
    t.send("picture")
    until(t, "dismiss refusal", free, 1200, "A,N4")
    t.play("U15")
    check(free(t.state) and t.state["area"] == [1, 15, 1] and t.state["player"][1] == 128
          and 157 not in t.state["flags"], "Walked through a closed gate")


def third_group(t):
    move(t, 1, 190)
    move(t, 0, 293)
    room(t, 14, "D")
    until(t, "trigger third group", lambda r: r["running"], 200, "D")
    talk(t, 9)
    t.play("DR52,R54,DR70")


def abandon(t):
    # Walk past all nine trainees and finish the duel at level 60.
    grounds(t)
    t.play("UR130")
    move(t, 1, 90)
    move(t, 0, 254)
    room(t, 13, "U")
    until(t, "trigger second group", lambda r: r["running"], 200, "U")
    talk(t, 8)
    t.play("UR35,R130")
    third_group(t)
    duel(t)
    for xp in (18104, 20204, 22304):
        check(t.state["player"][7] == xp, "Unexpected XP before refusal")
        refused(t)
        move(t, 1, 130)
        room(t, 14, "L")
        until(t, "return to training", free, 180)
        check([e[1] for e in t.state["enemies"] if e[4] > 0] == [86] * 4,
              "Missing repeatable trainees")
        fight(t)
        move(t, 1, 214)
        room(t, 15, "R")
        until(t, "return to the gate", free, 180)
        check(10 in t.state["flags"] and not t.state["enemies"], "Duel reset on return")
        move(t, 1, 130)


def retry(t):
    pad = digest(t.directory / SLOT)
    grounds(t)
    fight(t)
    second(t)
    third_group(t)
    check(t.state["player"][6:] == [63, 20329], "Wrong training progress before defeat")
    lose(t, 0)  # Ordinary native defeat handler and title Continue.
    until(t, "regain control at the pad", free, 240)
    r = t.state
    check(digest(t.directory / SLOT) == pad and r["area"] == [1, 10, 1] and r["flags"] == [1, 2]
          and r["player"][2:4] == [135, 90] and r["player"][6:] == [60, 17704],
          "Defeat failed to restore the mansion save")
    training(t)


def verify(t, case, start):
    if case in ("all", "missed"):
        return audit(t, case == "missed")
    areas, awards, attempts = [], [], []
    xp, reserves = start, None
    ko = title = opened = None
    for r in t.rows():
        area, frame = r["area"], r["frame"]
        if not areas or areas[-1] != area:
            areas.append(area)
        if reserves is None:
            reserves = [p[4] for p in r["party"][1:]]
        check(r["current"] == 0 and [p[4] for p in r["party"][1:]] == reserves,
              "Wrong leader or XP recipient")
        level, value = r["party"][0][3:]
        if xp != value:
            awards.append([frame, area[1], value - xp])
            xp = value
        if r["player"] and r["player"][2] <= 0 and not ko:
            ko = frame
        if r["menu"] == "Title" and not title:
            title = frame
        if [517, 0] in r["nodes"]:
            check(area == [1, 15, 1] and 10 in r["flags"], "Gate reached before duel")
            attempts.append([frame, level, xp])
        if 157 in r["flags"] and not opened:
            check(attempts and attempts[-1][1:] == [65, xp] and xp >= 22825, "Gate opened early")
            opened = frame

    route = ROUTE[:12]
    gains = [(12, 525)] * 2 + [(13, 525)] * 3 + [(14, 525)] * 4 + [(15, 400)]
    expected = [[65, start + 5125]]
    if case == "retry":
        route = ROUTE[:10] + [[0, 2, 1], ROUTE[0]] + ROUTE[5:12]
        gains = gains[:5] + [(10, -2625)] + gains
        check(ko and title and awards[4][0] < ko < title < awards[5][0], "Missing defeat and Continue")
    else:
        check(not ko and not title, "Unexpected defeat")
    if case == "abandon":
        route = ROUTE[:11] + ROUTE[9:11] * 3 + ROUTE[11:12]
        gains = [(15, 400)] + [(14, 525)] * 9 + [(14, 225)] * 3
        expected = [[60, 18104], [63, 20204], [64, 22304], [65, 23504]]
    if case == "journal":
        gains = gains[:7] + [(14, 225)] * 2 + [(15, 400)]
        expected = [[65, start + 4525]]
    check(areas == route and [(room, delta) for _, room, delta in awards] == gains,
          f"Wrong route or awards {case} {areas} {awards}")
    check([a[1:] for a in attempts] == expected and opened and attempts[-1][0] < opened < frame
          and 157 in r["flags"] and free(r) and r["player"][2] > 0, f"Wrong gate result {attempts}")
    return dict(awards=awards, attempts=attempts, ko=ko, title=title, opened=opened, control=frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path, help="Main-only Snake Way start.sav")
    parser.add_argument("journal", type=Path, help="Snake Way checkpoint with 52 Journal rewards")
    parser.add_argument("--archive", type=Path, help="Optional historical 17,700 XP Snake Way slot")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--compare", type=Path, help="Optional older observer for identical input replays")
    args = parser.parse_args()
    binary = args.exe or test_binary()
    for key in ("WF_MUSEUM_PILOT", "WF_MUSEUM", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(key, None)
    os.environ["WF_R6_DIALOG"] = "1"
    root = ROOT / "checks/r6/training"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    results = {"exe": digest(binary)}
    cases = dict.fromkeys(("all", "missed", "abandon", "retry"), args.direct)
    cases["journal"] = args.journal
    if args.archive:
        cases["archive"] = args.archive
    for case, path in cases.items():
        source = private(path)
        original = digest(source)
        before = read(source, "iii.snake_way")
        start = before["story"]["chars"][0]["rec"]["xp"]
        if case == "journal":
            check(len(receipts(before)) == 52 and {"optional.212", "optional.213", "optional.214"} <= receipts(before)
                  and start == 19359, "Use a full route with all three sparring rewards")
        else:
            check(not receipts(before) and len(before["progress"]["quests"]) == 141
                  and start == (17700 if case == "archive" else 17704), "Wrong direct route")
        with Trace(out / case, source, binary) as t:
            snake(t)
            {"missed": recover, "abandon": abandon, "retry": retry}.get(case, training)(t)
            gate(t)
            until(t, "control after crossing", free, 180)
        pad = read(t.directory / SLOT, "iii.grand_kai")
        check(digest(source) == original and pad["progress"] == before["progress"]
              and pad["story"]["zenie"] == before["story"]["zenie"], "Changed source, receipts or wallet")
        result = verify(t, case, start)
        results[case] = dict(result, start=start, source=original, trace=digest(t.directory / "trace.jsonl"))
        print("PASS", case, result["attempts"], result["control"], flush=True)

    with Trace(out / "classic", binary=binary) as t:
        t.play((ROOT / "tests/inputs/story-first-save.txt").read_text(encoding="ascii").strip())
        training(t)
        check(t.state["player"][6:] == [62, 4625], "Changed Classic XP")
        refused(t, classic=True)
    results["classic"] = dict(refused=t.state["frame"], trace=digest(t.directory / "trace.jsonl"))
    print("PASS Classic refusal", flush=True)
    if args.compare:
        results["comparison"] = digest(args.compare)
        for case in (*cases, "classic"):
            start = None if case == "classic" else out / case / "start.sav"
            with Trace(out / "comparison" / case, start, args.compare) as t:
                t.play((out / case / "buttons.txt").read_text(encoding="ascii"))
            check(digest(t.directory / "trace.jsonl") == results[case]["trace"], f"Frame mismatch in {case}")
            print("PASS identical gameplay", case, t.state["frame"], flush=True)
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
