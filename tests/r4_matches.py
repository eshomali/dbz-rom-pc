"""Verify difficult reactions through ordinary native matches without a story save."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import check, private, run


def trials():
    # Each tuple names the atlas action, selected fighter, form, opponent,
    # level, launcher/CLI, and buttons. CLI battles use the original gauges.
    for sheet, form in ((95, 42), (96, 43)):
        yield sheet, 10, "gogeta", form, 18, 95, False, "R36,N375"
    yield 104, 18, "gohan", 17, 18, 95, False, "R36,N900"
    yield 261, 18, "trunks", 22, 18, 110, True, "R24,"+"A3,r62,R6,"*7+"N2160"
    yield 134, 18, "goku", 3, 49, 200, True, "R12,"+"A2,N8,R3,"*100+"N80"
    for sheet, raw, form in ((120, 11, 34), (121, 12, 35)):
        yield sheet, raw, "gotenks", form, 49, 160, True, "l2,N5,"*4+"B4,N280"
    yield 30, 10, "trunks", 21, 12, 158, False, "l2,N5,l2,N5,U12,R7,B105,N80"
    yield 136, 10, "trunks", 21, 50, 158, False, "l2,N5,l2,N5,U3,R35,B105,N80"
    yield 264, 8, "trunks", 21, 132, 175, False, "l2,N4,l2,N5,R15,B115,N85,"+"A2,N4,"*40+"N120"
    # Let the sphere run out, then close the gap to receive the spit.
    for sheet, fighter, form, delay in (
        (106, "goku", 0, 487), (109, "goku", 3, 681), (110, "goku", 4, 681),
        (103, "gohan", 15, 646), (105, "gohan", 18, 600), (261, "trunks", 22, 686),
        (270, "vegeta", 26, 553), (273, "vegeta", 28, 483), (274, "vegeta", 29, 483)
    ):
        approach = "R30,"+"A3,r54,R6,"*7 if form in (3, 4, 18, 22) else "R24,"+"A3,r62,R6,"*7
        yield sheet, 22, fighter, form, 18, 110, True, approach+f"N{delay},U{59 if form == 26 else 47},N900"


def plans():
    for sheet, raw, fighter, form, enemy, level, launcher, buttons in trials():
        config = dict(fighter=fighter, form=form, enemy=f"t{enemy}", level=level, seed=1,
                      launcher=launcher, arena="crater" if launcher else "forest")
        yield f"m{sheet}_{raw}", config, buttons, (sheet, raw)
    # The same controls in the forest and the boss's own room. Reaching
    # state 124 proves that the boss got past MoveToPoint in state 123.
    for arena in ("forest", "demon"):
        config = dict(fighter="goku", form=0, enemy="t18", level=125, seed=1, launcher=False, arena=arena)
        yield "corner_"+arena, config, "U2,R42,"+"A3,r62,R6,"*8+"N8000", None


def check_corner(rows):
    states = [v["state"] for v in rows if v["sheet"] == 64 and v["ty"] == 18 and v["kind"] == "enemy"]
    check(123 in states and 124 in states[states.index(123)+1:], "Boss stalled before stone spit")


def knockdowns():
    # Recheck the other six powered reactions excluded by the old
    # record-only rule. A form number is insufficient to identify an atlas.
    for sheet, fighter, form in ((109, "goku", 3), (110, "goku", 4), (115, "goten", 20),
                                 (273, "vegeta", 28), (274, "vegeta", 29), (276, "vegito", 40)):
        config = dict(fighter=fighter, form=form, enemy="t18", level=110, seed=1,
                      launcher=True, arena="crater")
        yield f"m{sheet}_18", config, "R24,"+"A3,r62,R6,"*7+"N3500", (sheet, 18)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--knockdowns", action="store_true")
    args = parser.parse_args()
    root = private(args.output)
    root.mkdir(parents=True)
    for name, config, controls, pair in (knockdowns() if args.knockdowns else plans()):
        source = root/"inputs"/name
        source.mkdir(parents=True)
        (source/"buttons.txt").write_text(controls, encoding="ascii")
        dest = root/name
        run(source, [], dest, binary=args.exe, watch=[pair[0]] if pair else [64], battle=config, frames=True)
        if pair:
            check(any((x["sheet"], x["raw"]) == pair for x in map(json.loads, (dest/"pixels.jsonl").read_bytes().splitlines())),
                  f"Missing visible action {pair}")
        else:
            check_corner(map(json.loads, (dest/"transitions.jsonl").read_bytes().splitlines()))


if __name__ == "__main__":
    main()
