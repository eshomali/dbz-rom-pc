"""Revisit optional native rewards with controller input from an earned postgame save."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import walk
from r4_replay import digest, private
from r5_ledger_play import segment
from replay_trace import Trace, test_binary
from tournament import chase, free, until
from tools.audit.r4_natural import ORIGIN, ROUTES


def turn(t, x, y, face="U2,N5"):
    walk(t, x, y, live=True, stop_event=True)
    t.play(face)


def finish(t):
    until(t, "end of dialogue", free, 6000, "A,N4")


def begin(t, event, node=None):
    r = t.play("A2,N6")
    check(r["last"] == [r["frame"] - 7, f"s{event:03}"], f"Expected event {event} at {r['frame']}: {r['last']}")
    if node is not None:
        until(t, f"event {event}, node {node}", lambda row: [event, node] in row["nodes"], 600, "A,N4")


def talk(t, event, node=None):
    begin(t, event, node)
    finish(t)


def unchanged(t, before):
    for key in ("supplies", "equipment", "story_flags", "zenie"):
        check(t.state[key] == before[key], f"{key} changed at {t.state['frame']}")


def refuse(t, event, prompt, decline):
    before = t.state
    begin(t, event, prompt)
    r = t.play("N170,D3,N10,A2,N8")
    check([event, decline] in r["nodes"], f"Missed refusal in event {event}: {r['nodes']}")
    finish(t)
    unchanged(t, before)


def steak(t):
    refuse(t, 175, 5, 11)
    talk(t, 175)
    final = t.state
    check(not final["supplies"][7] and final["supplies"][63] == 1, "Steak exchange")
    talk(t, 175, 13)
    unchanged(t, final)


def lighthouse(t):
    for i, (food, prize) in enumerate(((15, 52), (6, 60), (16, 51), (17, 56), (9, 62), (18, 59))):
        refuse(t, 347, 9 + i * 10, 65)
        before = t.state
        talk(t, 347)
        bag = before["supplies"].copy()
        bag[food] -= 1
        bag[prize] += 1
        check(t.state["supplies"] == bag and set(t.state["story_flags"]) == set(before["story_flags"]) | {363+i},
              f"Wrong exchange for {prize}")
    final = t.state
    talk(t, 347, 67)
    unchanged(t, final)


def ninja(t):
    for i, prize in enumerate((47, 46, 49, 44, 48, 45)):
        refuse(t, 391, 7, 17)
        before = t.state
        talk(t, 391)
        bag = before["supplies"].copy()
        bag[prize] += 1
        gear = before["equipment"].copy()
        gear.remove(126)
        check(t.state["supplies"] == bag and t.state["equipment"] == gear
              and (370 in t.state["story_flags"]) == (i == 5), f"Wrong ninja exchange for {prize}")
    final = t.state
    check(126 in final["equipment"], "No spare bandana to test")
    talk(t, 391, 19)
    unchanged(t, final)


def fish(t):
    refuse(t, 229, 5, 7)
    before = t.state
    begin(t, 229, 9)
    t.play("N170,D2,N5,D2,N5,D2,N5,A2,N8")
    finish(t)
    unchanged(t, before)
    for choice, item in ((0, 35), (1, 34), (2, 36)):
        before = t.state
        begin(t, 229, 9)
        t.play("N170," + "D2,N5," * choice + "A2,N8")
        finish(t)
        bag = before["supplies"].copy()
        bag[item] -= 1
        money = t.state["zenie"] - before["zenie"]
        if money:
            low, high = ((100, 499), (500, 999))[choice]
            check(low <= money <= high, "Wrong fish payout")
        else:
            prize = 80 if t.state["supplies"][80] else 20
            check(prize != 80 or choice == 2, "Wrong fish earned exhibit")
            bag[prize] += 1
        check(t.state["supplies"] == bag, f"Wrong fish payment for {item}")
    before = t.state
    check(before["supplies"][36] == 0, "Should have no snapper left")
    begin(t, 229, 9)
    r = t.play("N170,D2,N5,D2,N5,A2,N8")
    check([229, 6] in r["nodes"], "Missing-fish refusal absent")
    finish(t)
    unchanged(t, before)
    return {"snapper": 80 if before["supplies"][80] else 20}


def beans(t):
    turn(t, 240, 185, "U3,N3")
    flags = set(t.state["story_flags"])
    claimed = sum(1 << i for i in range(4) if 350 + i in flags)
    chapters = len(flags & {0, 13, 43, 54, 73, 119, 121, 126, 138, 148})
    check(79 in flags and claimed < chapters, "Expected unclaimed chapter beans")
    for _ in range(chapters - claimed):
        before = t.state
        talk(t, 230, 12)
        check(t.state["supplies"][21] == before["supplies"][21] + 1, "Missing Senzu Bean")
    final = t.state
    for _ in range(3):
        talk(t, 230, 10)
        unchanged(t, final)
    return dict(earned=chapters-claimed, claims=chapters)


def laundry(t):
    walk(t, 113, 150, live=True, stop_event=True)
    turn(t, 144, 154, "U3,N3")
    start = t.state
    talk(t, 185, 14)
    before = t.state
    check(Counter(before["equipment"]) + Counter([1]) == Counter(start["equipment"])
          and {371, 375}.issubset(before["story_flags"]), "Missing laundry request")
    talk(t, 185, 76)
    unchanged(t, before)
    walk(t, 232, 73, live=True, stop_event=True)
    t.play("U50,N45,D50,N45")
    walk(t, 200, 113, live=True, stop_event=True)
    walk(t, 200, 102, live=True, stop_event=True)
    t.play("U12,R17,U14,N110,U15")
    check(t.state["area"][:2] == [4, 21], "Missed Capsule Corp. entrance")
    t.play("D120,N35")
    check(t.state["area"][:2] == [4, 20] and 372 in t.state["story_flags"], "Laundry still pending")
    turn(t, 128, 153)
    turn(t, 104, 146, "U2,N4")
    talk(t, 185, 52)
    final = t.state
    check(Counter(final["equipment"]) == Counter(before["equipment"]) + Counter([9])
          and not {371, 372, 375}.intersection(final["story_flags"]), "Wrong clean shirt or stale request")
    talk(t, 185, 2)
    check(t.state["equipment"] == final["equipment"] and t.state["supplies"][24] == final["supplies"][24] + 1,
          "Duplicate laundry reward or missing cookie")


def scouter(t):
    turn(t, 232, 107, "U2,N4")
    check(128 in t.state["story_flags"] and 153 not in t.state["story_flags"], "Already upgraded")
    talk(t, 199, 29)
    final = t.state
    check(153 in final["story_flags"], "No Scouter upgrade")
    talk(t, 199, 2)
    unchanged(t, final)


def unique(t, event, item, equipment=False):
    key = "equipment" if equipment else "supplies"
    before = t.state[key].count(item) if equipment else t.state[key][item]
    talk(t, event)
    final = t.state
    after = final[key].count(item) if equipment else final[key][item]
    check(after == before + 1, f"Reward {item} missing from {event}")
    r = t.play("A2,N12")
    if r["running"]:
        check(r["last"][1] == f"s{event:03}", "Interacted with a different NPC")
        finish(t)
    unchanged(t, final)
    return dict(event=event, item=item, gear=equipment, count=after)


def cross(t, x, y, direction, room):
    walk(t, x, y, live=True, stop_event=True, tolerance=5)
    t.play(direction + "44,N75" if t.state["area"][1] != room else "N65")
    check(t.state["area"][1] == room, f"Missed room {room}: {t.state['area']}")


def clear(t):
    until(t, "battle", lambda r: not r["enemies"] and free(r), 4200, chase)
    t.play("N20")


def weights(t):
    turn(t, 416, 325)
    unique(t, 82, 49, True)
    turn(t, 472, 325)
    unique(t, 83, 83, True)
    before = t.state
    walk(t, 594, 192, live=True, stop_event=True)
    check(t.play("R60,N70")["area"][:2] == [1, 12], "Exit training ground")
    check(t.play("L47,N63")["area"][:2] == [1, 11], "Return to training ground")
    r = t.send("details")
    check({4, 5}.issubset(r["story_flags"]) and not any(q["obj"].get("List") in ([0, 2], [0, 3])
                                                      for q in r["triggers"]), "Weight chests still active")
    check(r["equipment"] == before["equipment"], "Weight rewards did not survive map reload")


def heaven(t):
    check(t.play("L2,N45,A2,N120")["area"][:2] == [22, 1], "Heaven unavailable")
    turn(t, 56, 170, "U3,N3")
    reward = unique(t, 490, 41, True)
    check(152 in t.state["story_flags"], "Missing Dabura flag")
    return reward


def hfil(t, prize):
    check(t.play("DL2,N45,A2,N120")["area"][:2] == [18, 1], "HFIL unavailable")
    cross(t, 310, 23, "U", 2)
    cross(t, 288, 85, "R", 3)
    clear(t)
    cross(t, 160, 24, "U", 4)
    cross(t, 288, 244, "R", 5)
    if prize == 141:
        turn(t, 174, 57)
        return unique(t, 440, 141, True)
    cross(t, 18, 180, "L", 4)
    clear(t)
    cross(t, 112, 286, "D", 3)
    t.play("D16," + "LA2,L4," * 20 + "N20")
    cross(t, 45, 23, "U", 4)
    cross(t, 48, 23, "U", 6)
    cross(t, 286, 80, "R", 7)
    cross(t, 86, 23, "U", 8)
    cross(t, 108, 126, "D", 7)
    cross(t, 276, 25, "U", 8)
    cross(t, 208, 82, "R", 9)
    if prize == 93:
        turn(t, 536, 79)
        return unique(t, 441, 93, True)
    cross(t, 356, 286, "D", 10)
    walk(t, 336, 271, live=True, stop_event=True)
    check(188 not in t.state["story_flags"], "Wrong switch state")
    t.play("N2,B3,BLD5,BD13,B16,N74,N72,A1,N3,A1,N29")
    check(188 in t.state["story_flags"], "Remote switch did not turn")
    before = t.state
    reach = "N100,B3,BL20,B16,N130"
    t.play(reach)
    finish(t)
    final = t.play("N100")
    check(final["last"][1] == "s442" and 215 in final["story_flags"]
          and final["equipment"] == before["equipment"] + [143], "Missing remote chest")
    r = t.play(reach + ",N100")
    check(r["last"] == final["last"], "Remote reward triggered twice")
    unchanged(t, final)


def forest_chest(t):
    cross(t, 17, 278, "L", 4)
    cross(t, 14, 126, "L", 5)
    turn(t, 110, 391)
    return unique(t, 315, 141, True)


def forest_gate(t):
    # Switch from Goku to Vegeta at the save point before taking the eastern path.
    turn(t, 136, 162, "U2,N6")
    r = t.play("A2,N40,D2,N11,A2,N42," + "R2,N10,"*4 + "A2,N75")
    check(r["current"] == 4 and r["player"][6] >= 120, "Vegeta unavailable")
    cross(t, 268, 24, "U", 2)
    cross(t, 107, 24, "U", 3)
    cross(t, 91, 24, "U", 6)
    cross(t, 104, 24, "U", 7)
    turn(t, 449, 75)
    check(187 not in t.state["story_flags"], "Gate was already open")
    t.play("A2,N6")
    finish(t)
    check(187 in t.state["story_flags"], "Gate did not open")
    check(t.play("U90,N45")["area"][:2] == [8, 8], "Could not cross Vegeta gate")
    cross(t, 115, 26, "U", 9)
    cross(t, 383, 26, "U", 10)
    turn(t, 185, 64)
    return unique(t, 316, 15, True)


def district(t):
    cross(t, 18, 67, "L", 19)
    cross(t, 82, 127, "D", 20)
    turn(t, 110, 295)
    return unique(t, 115, 8, True)


def desert(t):
    cross(t, 148, 285, "D", 5)
    turn(t, 83, 254)
    return unique(t, 370, 20, True)


def desert_hidden(t):
    cross(t, 442, 125, "R", 15)
    check(t.play("R350,N90")["area"][:2] == [11, 16], "Desert detour failed")
    turn(t, 391, 136)
    before = t.state
    check([371, 1] in t.play("A2,N6")["nodes"], "Missed hidden reward")
    finish(t)
    final = t.state
    check(204 in final["story_flags"] and final["equipment"] == before["equipment"] + [18],
          "Missing hidden equipment")
    r = t.play("A2,N6")
    check(r["last"][1] == "inline_0x080831A8" and not r["nodes"], "Already claimed")
    unchanged(t, final)


def airship_return(t):
    # This is the return trip from the Warlord. Crossing the lift after
    # collecting the exhibit must not lead to a second rematch.
    until(t, "lift landing", free, 500, "N4")
    walk(t, 112, 351, live=True, stop_event=True)
    t.play("U10,N10")
    r = t.send("details")
    check(r["area"][:2] == [12, 27] and r["supplies"][58] == 1
          and {95, 116, 149, 151}.issubset(r["story_flags"]), "Missing Warlord consequence")
    check(not any(q["obj"].get("List") == [0, 0] for q in r["triggers"]), "Return lift still active")


def race(t, src):
    refuse(t, 162, 1, 6)
    check(not t.state["supplies"][61], "Declining gave an exhibit")
    run = segment(src, 130124, 131620)
    for attempt in range(2):
        if attempt:
            walk(t, 275, 288, live=True, stop_event=True)
            turn(t, 232, 280, "U3,N2")
        start = t.state["frame"]
        r = t.play(run)
        check(r["last"] == [start + 1307, "s164"] and r["supplies"][61] == 1
              and t.send("details")["stopwatch"] == [False, 941], "Wrong race result or duplicate shoes")


def floor_again(t, summit):
    if summit:
        turn(t, 222, 10, "U20,N60")
    area, item, x, y = (15, 77, 232, 249) if summit else (8, 79, 312, 355)
    turn(t, x, y, "A2,N12")
    r = t.send("details")
    check(r["area"][:2] == [area, 32 if summit else 12] and r["supplies"][item] == 1
          and not r["pickups"] and not r["running"], f"Floor item {item} reappeared")


def summit(t, east):
    x, y, event, item, keys = ((478, 367, 433, 61, "BLD12,BL6") if east
                               else (132, 383, 432, 147, "BLD15,BD5"))
    walk(t, x, y, live=True, stop_event=True)
    reach = "N5,B3," + keys + ",B16,N135"
    before = t.state
    t.play(reach)
    finish(t)
    final = t.play("N100")
    check(final["last"][1] == f"s{event}" and final["equipment"] == before["equipment"] + [item]
          and event-222 in final["story_flags"], "Missing summit chest")
    r = t.play(reach + ",N100")
    check(r["last"] == final["last"], "Duplicate summit award")
    unchanged(t, final)


def pyramid(t):
    records = [unique(t, 424, 53)]
    for x, event, item in ((66, 423, 21), (226, 425, 142), (306, 426, 146)):
        turn(t, x, 88)
        records.append(unique(t, event, item, True))
    check({206, 207, 208, 209}.issubset(t.state["story_flags"]), "Missing chest flags")
    return records


# Buttons before the activation in R4's earned collection. The live game
# decides whether the trigger is available, which reward it gives and when.
CASES = {
    "airship-return": (32559, airship_return),
    "summit-return": (96670, lambda t: floor_again(t, True)),
    "forest-return": (231500, lambda t: floor_again(t, False)),
    "race": (130124, race),
    "desert": (44930, desert),
    "desert-hidden": (47600, desert_hidden),
    "west-chest": (89450, lambda t: summit(t, False)),
    "east-chest": (90320, lambda t: summit(t, True)),
    "district-gear": (175134, district),
    "vegeta-gate": (224332, forest_gate),
    "forest-gear": (225219, forest_chest),
    "pyramid": (16101, pyramid),
    "summit": (93180, (434, 54)),
    "city": (120567, (183, 64)),
    "steak": (121469, steak),
    "laundry": (122729, laundry),
    "scouter": (123410, scouter),
    "lab": (123640, (200, 74)),
    "hercule": (127915, (153, 55)),
    "coast": (149924, (356, 43)),
    "lighthouse": (151754, lighthouse),
    "ninja": (159808, ninja),
    "forest": (165406, (394, 65)),
    "home": (170844, (107, 72)),
    "sword": (171588, (108, 70)),
    "district": (175134, (114, 57)),
    "key": (178204, (118, 40)),
    "locked": (181032, (117, 71)),
    "lookout": (211957, (213, 76)),
    "fish": (214409, fish),
    "beans": (214409, beans),
    "heaven": (216017, heaven),
    "hfil5": (216017, lambda t: hfil(t, 141)),
    "hfil9": (216017, lambda t: hfil(t, 93)),
    "hfil10": (216017, lambda t: hfil(t, 143)),
    "weights": (218202, weights),
    "office": (216520, (60, 75)),
    "mansion": (217642, (72, 81)),
    "ancients": (219931, (95, 73)),
    "pole": (229348, (326, 68)),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Private earned R4 first/museum folder")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--epilogue", type=Path, help="Private output folder from r7_native_credits.py")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    src = private(args.recording)
    seed = private(src / "start.sav")
    binary = args.exe or test_binary()
    origin = ORIGIN
    if args.epilogue:
        seed = private(args.epilogue / "return/saves/legacy-one/slot1.sav")
        origin = "234abd430fbb515bc9b66338aef38c16b824e751cad97331a6a518f3644ff3de"
        check("iii.credits" in json.loads(seed.read_bytes())["progress"]["events"], "Missing credits")
    check(digest(seed) == origin and digest(private(src / "buttons.txt")) == ROUTES["museum"][1],
          "Use the original earned recording or the corresponding credited return")
    for flag in ("WF_R4_PIXELS", "WF_R5_IMPACTS", "WF_LEGACY_TEST_CONTENT"):
        os.environ.pop(flag, None)
    # Bookmark only the controller-earned state before each interaction.
    # This mode logs branch summaries instead of a continuous frame trace.
    os.environ["WF_MUSEUM_PILOT"] = "1"
    root = ROOT / "checks/r7/native"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    report = dict(executable=digest(binary), origin=origin, cases={})
    failed = []
    with Trace(out / "branches", seed, binary) as t:
        for name, (at, case) in sorted(CASES.items(), key=lambda pair: pair[1][0]):
            if args.case and name not in args.case:
                continue
            if at > t.state["frame"]:
                t.play(segment(src, t.state["frame"], at))
            check(t.state["frame"] == at, "Incorrect checkpoint")
            t.send("mark base")
            start = len(t.buttons)
            try:
                if case is race:
                    value = race(t, src)
                else:
                    value = unique(t, *case) if isinstance(case, tuple) else case(t)
                check(free(t.state) and t.state["player"][2] > 0, "No control after interaction")
                report["cases"][name] = dict(start=at, end=t.state["frame"], area=t.state["area"],
                                             result=value, controls=t.buttons[start:])
                print("PASS", name, value or "", flush=True)
            except (AssertionError, ValueError, RuntimeError) as err:
                print("FAIL", name, err, flush=True)
                failed.append(name)
            finally:
                # Keep the main controller stream free of discarded branches.
                del t.buttons[start:]
                t.send("back base")
    check(digest(seed) == origin, "Source save changed")
    (out / "result.json").write_text(json.dumps(dict(report, failed=failed), indent=2)+"\n", encoding="ascii")
    check(not failed, f"Failed cases {failed}")


if __name__ == "__main__":
    main()
