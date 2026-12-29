"""Controller-only supplements to the R5 native encounter ledger."""
import argparse
from itertools import chain, groupby, islice, repeat
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from earth import flight_keys
from replay_trace import KEYS
from r5_native import SLOT, Trace, check, commands, digest, private
from story_credits import ending


def segment(src, start, stop):
    masks = commands((src / "buttons.txt").read_text(encoding="ascii").strip())
    keys = chain.from_iterable(repeat(key, n) for key, n in masks)
    return ",".join(("".join(c for i, c in enumerate(KEYS) if key >> i & 1) or "N") +
                    str(len(list(g))) for key, g in groupby(islice(keys, start, stop)))


def target(s, kind):
    return next((e for e in s["enemies"] if e[1] == kind), None)


def attack(t, kind, count):
    for _ in range(count):
        s = t.state
        e = target(s, kind)
        if not e or s["running"]:
            break
        check(s["player"] and s["player"][2], "lost alternate encounter")
        x, y = s["player"][:2]
        dx, dy = e[2] - x, e[3] - y
        key = ("L" if dx < 0 else "R") if abs(dx) > abs(dy) else ("U" if dy < 0 else "D")
        t.play(key + ("A" if max(abs(dx), abs(dy)) <= 30 else "") + "2,N2")


def alternate(t, src, run):
    if run == 0:
        t.play(segment(src, 0, 251386))
        check(target(t.state, 111) and target(t.state, 147), "wrong dual start")
        xp = t.state["party"][1][4]
        t.play("U8")
        attack(t, 147, 150)
        check(t.state["last"][1] == "s309", "missing Yamu callback")
        t.play("A,N3," * 25 + "N1")
        phase = t.state
        check(target(phase, 112) and not target(phase, 111) and 53 in phase["story_flags"]
              and 52 not in phase["story_flags"] and phase["party"][1][4] == xp + 350,
              "wrong Spopovich replacement")
        t.play("D15," + "AD1,D4," * 40 + "N1")
        check(t.state["last"][1] == "s308" and not t.state["enemies"]
              and t.state["party"][1][4] == xp + 850, "wrong Spopovich reward")
        t.play("A,N4," * 440 + "N5")
        check(52 in t.state["story_flags"] and 53 in t.state["story_flags"]
              and t.state["party"][1][4] == xp + 850, "repeat payout")
    else:
        # Switch to Trunks at the save pad, then take the same flight.
        t.play("N120,U2,N4,A3,N36,D2,N4,A2,N65,R2,N5,A2,N80")
        t.play(segment(src, 114, 5265))
        phase = t.state
        check(phase["current"] == 3 and target(phase, 39), "missing opposite spar")
        attack(t, 39, 500)
        check(t.state["last"][1] == "s226", "wrong sparring handler")
        t.play("A,N3," * 130 + "N1")
        check(t.state["area"][:2] == [6, 7] and 130 in t.state["story_flags"]
              and t.state["party"][3][4] - phase["party"][3][4] == 11500,
              "wrong Trunks sparring reward")
    return {"phase": phase, "end": t.state}


def flights(t, src):
    t.play(segment(src, 0, 137620))
    t.send("mark sky")
    samples = {}
    for i, suffix in ((1, "D04"), (2, "D68"), (4, "E1C")):
        t.send("back sky")
        for _ in range(1100):
            row = t.state
            if not row["flight"] or row["running"]:
                break
            enemy = row["enemies"][i]
            check(enemy[:2] == [i, 141], "wrong airborne marker")
            u, v = enemy[2:4]
            x, y = row["player"][:2]
            key = flight_keys(row, u - 8, v - 8, 16, 16)
            t.play(key + ("5" if max(abs(x-u), abs(y-v)) > 48 else "2"))
        contact = t.state
        check(contact["last"][1] == "inline_0x08072" + suffix
              and any(n == 509 for n, idx in contact["nodes"]), "wrong flight callback")
        t.play("A,N4," * 220 + "N1")
        flag = 392 + i
        check(flag not in contact["story_flags"] and flag in t.state["story_flags"],
              "missing flight reward")
        samples[flag] = [contact["frame"], contact["last"], t.state["frame"]]
    return samples


# Earned frame, expected enemy position, approach direction, five-tick
# steps before the punches, number of punches, expected open exit.
BLISTERS = (
    (17460, 56, 200, "L", 4, 17, "D77C"),
    (18528, 64, 184, "U", 0, 9, "D8CC"),
    (19260, 168, 280, "R", 13, 9, "D894"),
    (32453, 176, 128, "D", 4, 9, "D9AC"),
    (32609, 376, 136, "D", 6, 9, "D9E4"),
    (33354, 40, 184, "U", 0, 5, "DC0C"),
    (33553, 224, 192, "D", 7, 9, "DC40"),
)


def barriers(t, src):
    samples = {}
    for frame, u, v, key, steps, punches, suffix in BLISTERS:
        t.play(segment(src, t.state["frame"], frame))
        t.send("mark approach")
        check(any(e[1:4] == [6, u, v] for e in t.state["enemies"]), "wrong blister")
        outcomes = []
        for defeat in (False, True):
            t.send("back approach")
            if defeat:
                t.play(f"{key}1,{key}4," * steps + f"{key}A1,{key}4," * punches + "N20")
                check(not any(e[1:4] == [6, u, v] for e in t.state["enemies"]), "blister alive")
                check(t.state["last"][1] == "inline_0x0808" + suffix
                      and frame < t.state["last"][0] <= t.state["frame"], "wrong blister callback")
            if frame == 17460:
                t.play("U4")
            row = t.play(key + "96")
            x, y = row["player"][:2]
            passed = {"L": x < u, "R": x > u, "U": y < v, "D": y > v}[key]
            check(passed == defeat and row["player"][2] > 0, "wrong blister collision")
            outcomes.append([row["frame"], x, y])
        samples["inline_0x0808" + suffix] = outcomes
        t.send("back approach")
    return samples


SUMMONS = {
    1: (44155, 145, "N735,L2,N2,l,N2,l,N2,B3,N92", 146),
    13: (302531, 51, "D25,r1600", 56),
    19: (12175, 120, "RU25,U40,r160", 13),
}


def summon(t, src, run):
    at, owner, moves, kind = SUMMONS[run]
    t.play(segment(src, 0, at))
    check(target(t.state, owner) and not target(t.state, kind), "wrong summon start")
    t.play(moves)
    check(target(t.state, owner) and target(t.state, kind), "missing summon")
    return t.state


def hand(t, src):
    """Replay the Janemba branch with the special-body observer enabled."""
    at, owner, moves, _ = SUMMONS[13]
    t.play(segment(src, 0, at))
    check(target(t.state, owner), "missing Janemba")
    t.send("impact hand")
    t.play(moves)
    t.send("impact off")


def volcano(t, src):
    t.play(segment(src, 0, 91593))
    check(t.state["area"][:2] == [15, 25] and 180 in t.state["story_flags"], "wrong volcano pad")
    t.play("U10,L58,N56")
    check(t.state["area"][:2] == [15, 27] and target(t.state, 100), "missing conditional Colossus")
    return t.state


def credits(t):
    ending(t)
    seen = {}
    for s in t.rows():
        check(not target(s, 132), "unexpected Uub combatant")
        for n, node in s["nodes"]:
            if n in (190, 311, 312):
                seen.setdefault(n, s["frame"])
    check(list(seen) == [190, 311, 312] and t.state["menu"] == "Title", "wrong ending jump")
    return seen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hand-only", action="store_true",
                        help="Separate hand recording using the impact observer")
    for option in ("root", "museum", "exe", "out"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    out, root, museum = map(private, (args.out, args.root, args.museum))
    for name in ("WF_R4_PIXELS", "WF_MUSEUM", "WF_R5_IMPACTS",
                 "WF_MUSEUM_PILOT", "WF_CLASSIC", "WF_ROM"):
        os.environ.pop(name, None)
    if args.hand_only:
        os.environ["WF_R5_IMPACTS"] = "1"
        src = root / "verified" / "run013"
        with Trace(out, src / "start.sav", args.exe) as t:
            hand(t, src)
        return
    out.mkdir(parents=True)
    report = dict(observer=digest(args.exe))
    for run, label in ((0, "yamu"), (14, "trunks"), (1, "yakon"), (13, "janemba"),
                       (19, "ghost"), (2, "flights"), (19, "barriers"), (19, "credits"), (0, "volcano")):
        src = museum if label == "volcano" else root / "verified" / f"run{run:03}"
        start = src / (SLOT if label == "credits" else "start.sav")
        if label in ("flights", "barriers"):
            os.environ["WF_MUSEUM_PILOT"] = "1"
        else:
            os.environ.pop("WF_MUSEUM_PILOT", None)
        dest = out / label
        with Trace(dest, start, args.exe) as t:
            if label in ("yamu", "trunks"):
                result = alternate(t, src, run)
            elif label in ("yakon", "janemba", "ghost"):
                result = summon(t, src, run)
            elif label == "credits":
                result = credits(t)
            else:
                result = {"flights": flights, "barriers": barriers, "volcano": volcano}[label](t, src)
        check(digest(dest / "start.sav") == digest(start), "changed staged slot")
        report[label] = dict(result=result, trace=digest(dest / "trace.jsonl"),
                             buttons=digest(dest / "buttons.txt"), source=digest(start))
        print(label, "passed", flush=True)
        (out / "replays.json").write_text(json.dumps(report), encoding="ascii")


if __name__ == "__main__":
    main()
