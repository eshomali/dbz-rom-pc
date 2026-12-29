"""Exercise III fighter tracks from unmodified earned route prefixes."""
import argparse
from pathlib import Path

if __package__:
    from .r4_branches import ROOT, commands, private, run
else:
    from r4_branches import ROOT, commands, private, run

# Intervals begin at an idle or walking frame in an earned trace. Test the
# same controls after a skill change to catch both a base and a powered form.
SITES = {
    0: [(30169, 16), (49473, 14), (225177, 22), (234481, 52), (251393, 18)],
    1: [(665, 15), (1441, 15)],
    2: [(257, 26), (108361, 30)],
    4: [(22625, 4), (28441, 10), (28817, 10)],
    5: [(1441, 2)],
    10: [(65, 19)],
    12: [(69569, 2)],
    13: [(65, 2), (305457, 44)],
    14: [(9937, 36), (16633, 38), (18729, 38)],
    16: [(841, 13)],
    18: [(3217, 27), (3993, 27)],
    19: [(881, 0), (12177, 39), (59161, 8)],
    20: [(2129, 0)],
    21: [(4537, 19)],
    23: [(1305, 19)],
    27: [(257, 21)],
}


def variations():
    neutral = "N8,"
    move = "r12,N5,R2,N3,R10,N7,L2,N3,L10,N7,U2,N3,U10,N7," + "A2,N5,"*16 + "N40"
    yield "move", neutral+move
    yield "wait", neutral+"N4200"
    for cycle in range(4):
        cast = neutral+"l2,N3,"*cycle
        yield f"charge{cycle}", cast+"B94,N72"
        change = cast+"B3,N133,"
        yield f"turn{cycle}", change+move
        yield f"hold{cycle}", change+"N1750"
        for next_skill in range(4):
            yield f"cast{cycle}_{next_skill}",change+"l2,N3,"*next_skill+"B70,N50"


def plan(sites):
    return [dict(at=at, label=f"form{form}_{at}_{name}",steps=list(commands(text)))
            for at,form in sorted(sites) for name,text in variations()]


# A second cast after the first transformation finishes, or a different
# combat location when the ordinary encounter can interrupt the charge.
ADVANCED = {
    1: [(665,15,1), (43657,2,1)],
    2: [(257,26,1)],
    5: [(1441,2,1)],
    9: [(401,19,2)],
    12: [(69569,2,1)],
    13: [(318057,11,0)],
    14: [(9937,36,1), (16633,38,0)],
    18: [(3217,27,1)],
    19: [(881,0,1), (12177,39,1), (59161,8,2), (60193,27,1)],
    20: [(2129,0,1)],
    21: [(4537,19,2), (5513,31,1)],
    23: [(1305,19,2)],
    27: [(257,21,1)],
}


def advanced(sites):
    move = next(variations())[1]
    for at, form, change in sites:
        for cycle in (range(4) if form in (31, 36) else [change]):
            first = "N4,"+"l2,N3,"*cycle+"B3,N222,"
            def branch(suffix, text):
                return dict(at=at, label=f"power{form}_{at}_{cycle}_{suffix}", steps=list(commands(text)))
            yield branch("base", move)
            yield branch("move", first+move)
            yield branch("wait", first+"N2600")
            for k in range(4):
                second = first+"l2,N3,"*k+"B4,"
                yield branch(f"charge{k}", second+"B88,N45")
                yield branch(f"turn{k}", second+"N220,"+move)
                if form in (0, 2, 31, 36):
                    for j in range(4):
                        yield branch(f"cast{k}_{j}", second+"N220,"+"l2,N3,"*j+"B65,N60")

def followups():
    # Shift the attack by a few ticks when a hit interrupts the combo.
    # Cycle past the initial four spells and try another cast after the
    # transformation. Only the selected animation can earn a record.
    sites = {
        1: [(665, 1)],
        2: [(257, 0)],
        12: [(69569, 1)],
        14: [(9937, 1)],
        18: [(3217, 1)],
        19: [(881, 1), (12177, 1)],
        21: [(4537, 2), (5513, 1), (6961, 1)],
        23: [(1305, 2)],
        27: [(257, 1)],
    }
    for n, points in sites.items():
        actions = []
        for at, cycle in points:
            def add(label, text):
                actions.append(dict(at=at, label=f"chain{at}_{label}", steps=list(commands(text))))
            start = "N4," + "l2,N3," * cycle + "B3,N217,"
            if n == 14:
                start = "N4,B3,N222,l2,N3,B4,N220,"
            for j in range(7):
                spin = start + "l2,N3,"*j
                add(f"spell{j}", spin + "B85,N140,r12,N6,A5,N75")
                add(f"level{j}", spin + "B3,N226,l3,N4,B67,N80")
            for j in range(6):
                add(f"melee{j}", start + f"N{1+j*5}," + (f"A2,N{j+2},"*23) + "N82")
                add(f"hit{j}", start + "LDRULU"[j] + f"{12+j*8},N680")
            add("idle", "N3700")
        yield n, actions

def scenes():
    yield 2, plan([(138601, 21), (148377, 21)])
    yield 12, (plan([(21458, 7), (21617, 7), (33353, 36)]) +
               [dict(at=41011, label=f"herc{i}", steps=list(commands("N25,"+"l2,N3,"*i+"B35,N40")))
                for i in range(4)])
    yield 21, [dict(at=4537, label=f"miss{i}",
                    steps=list(commands(f"N{i},B3,N324,"+"A,N,"*10+"N535"))) for i in (4, 137)]


def bosses():
    # Leave space at different HP thresholds for longer ranged AI states.
    for n, cuts in [(19, [12176, 12326, 12486, 12596]), (2, [82768, 82918, 83078, 83170]),
                    (11, [65064, 65374, 65484]), (17, [110288, 110438, 110598, 110655])]:
        actions = []
        for at in cuts:
            for j, heading in enumerate(("L", "U", "R", "D")):
                retreat = heading + str(27+j*6) + ",N7,"
                for k, defense in enumerate(["N1200", "r1343,N40", "B60,N820"]):
                    text = retreat + defense
                    actions.append(dict(at=at, label=f"space{at}_{j}_{k}", steps=list(commands(text))))
            for i in (0, 1, 2):
                text = "N3,"+"l2,N4,"*i+"B3,N228," + "U25,L16,D16,R26,N22,"*8 + "N660"
                actions.append(dict(at=at, label=f"circle{at}_{i}", steps=list(commands(text))))
        yield n, actions


def reactions():
    # Let the boss see an incoming blast, hit the same rock twice, or
    # interrupt his attack and wait out the counter. All route clocks are
    # measured from the first real input loaded from the earned slot.
    for n, cuts in [(19, (12276, 12315, 12364, 12430)), (2, (82768, 82872, 82980, 83109)),
                    (11, (65064, 65235, 65555, 65666))]:
        actions = []
        for at in cuts:
            for j in range(7):
                if n == 19:
                    for i in range(4):
                        pattern = "N2," + "l2,N3,"*i + f"D{2+5*j},U2,N2," + "B15,N40,"*6 + "N50"
                        actions.append(dict(at=at, label=f"absorb{at}_{j}_{i}", steps=list(commands(pattern))))
                elif n == 2:
                    for i, text in enumerate(("N", "r", "D", "U")):
                        pattern = f"N{1+5*j},U5," + f"A3,{text}{14+8*j},U4,"*5 + "N420"
                        actions.append(dict(at=at, label=f"counter{at}_{j}_{i}", steps=list(commands(pattern))))
                else:
                    for i, text in enumerate(("L", "D", "R")):
                        pattern = f"N4,{text}{6+5*j},D20,N50,r480,N25,r1250"
                        actions.append(dict(at=at, label=f"landing{at}_{j}_{i}", steps=list(commands(pattern))))
        yield n, actions


def timing():
    # Give Vegeta an uninterrupted wait. At low enemy HP move from the west
    # wall towards either boulder and hold block through repeated landings.
    yield 19, [dict(at=104809, label="quiet", steps=list(commands("N4200")))]
    yield 11, [dict(at=at, label=f"rock{at}_{x}_{y}",
                    steps=list(commands(f"R{x},{y},r1840")))
               for at in (67110, 67200)
               for x in (42, 48, 54, 60, 65, 72, 78, 84, 90, 98, 105, 115, 120, 125)
               for y in ("D37", "D46", "D53", "U12", "U18", "U25")]


def counters():
    # Let the dark sphere end naturally after three spaced strikes. Cover
    # a base and a transformed response while Dabura targets the player.
    stagger = "N31,U5," + "A3,r62,U4," * 5
    yield 2, [dict(at=82768, label=f"stone{i}_{j}_{k}", steps=list(commands(
        stagger + f"N{i}," + ("l2,N3,"*j+"B3," if j else "") + f"{k}36,N2000")))
        for i in (20, 260, 470, 630) for j in range(3) for k in "NURL"]
    yield 11, [dict(at=67110, label=f"jump{x}_{y}_{delay}", steps=list(commands(
        f"R{x},{y},r{delay},R20,N22,L15,r{delay},R18,N28,L16,r780")))
        for x in (63, 72, 80, 104, 112, 120) for y in ("D58", "U15")
        for delay in (75, 145, 230, 320, 504)]


def summons():
    # Ghosts can appear in empty rooms. Keep the combat cases too for
    # charge, pursuit and contact before the hit removes the projectile.
    for n, at in ((14, 9937), (21, 5513)):
        yield n, [dict(at=at, label=f"ghost{cycle}_{charge}",
                       steps=list(commands("N4," + "l2,N3,"*cycle + f"B{charge},N520")))
                  for cycle in range(5) for charge in (3, 90)]


def pursue():
    for n, checkpoints in [(14, [9937, 16633, 18729]), (12, [33353])]:
        yield n, [dict(at=at, label=f"pursue{at}_{cycle}_{direction}",
                       steps=list(commands(direction + "18,N3," + "l2,N3,"*cycle + "B64,N213")))
                  for at in checkpoints for cycle in range(5) for direction in "NURDL"]


def rematches():
    # Some encounters are normally won in a single combo. Give the
    # enemies time to face a weak shot, block and take a separate hit.
    for n, cuts in {
        11: [(1508, "L"), (3188, "U"), (3416, "L"), (82820, "U")],
        13: [(31264, "U"), (32788, "R"), (108868, "R")],
        19: [(2128, "U")], 20: [(4744, "R")], 32: [(4552, "L")],
    }.items():
        actions = []
        for at, face in cuts:
            for delay in (1, 6, 12, 18, 30, 48, 66, 96, 120):
                for i, choice in enumerate(("B3,N120", "A2,N32,A2,N110", "r35,N25,A6,N70",
                                            "R21,U23,L35,N2,B6,N180")):
                    text = f"N{delay},{face}4,N1," + choice
                    actions.append(dict(at=at, label=f"hit{at}_{delay}_{i}", steps=list(commands(text))))
        yield n, actions


def plans():
    for n, sites in SITES.items():
        yield "fighters", n, plan(sites)
    for n, sites in ADVANCED.items():
        yield "powered", n, list(advanced(sites))
    for n, steps in followups():
        yield "chain", n, steps
    for n, steps in scenes():
        yield "story", n, steps
    for n, steps in bosses():
        yield "boss", n, steps
    for n, steps in reactions():
        yield "reaction", n, steps
    for n, steps in timing():
        yield "timing", n, steps
    for n, steps in counters():
        yield "counter", n, steps
    for n, steps in summons():
        yield "summon", n, steps
    for n, steps in pursue():
        yield "pursue", n, steps
    for n, steps in rematches():
        yield "rematch", n, steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"checks/r4next")
    parser.add_argument("--source", type=Path, default=ROOT/"checks/r4close/stable")
    parser.add_argument("--extra", type=Path, default=ROOT/"checks/r4close/scriptProof")
    parser.add_argument("--one", type=Path, default=ROOT/"checks/r4close/resolved/one")
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    out = private(args.out)
    if args.baseline:
        for n in range(35):
            name = f"run{n:03}"
            run(args.source/name, [], out/"baseline"/name, binary=args.exe)
        for name in ("travel", "retry"):
            run(args.extra/name, [], out/"baseline"/name, binary=args.exe)
    for group, n, steps in plans():
        name = f"run{n:03}"
        run(args.source/name, steps, out/group/name, binary=args.exe, stop=steps[-1]["at"])
    run(args.source/"run013", [dict(at=304898, label="janemba_retry",
        steps=list(commands("A,N3,"*1800+"N80")))], out/"scenes/run013", binary=args.exe,
        stop=304898, each=True, frames=True)
    run(args.one, [dict(at=16232, label="mallet",
        steps=list(commands("r15,N6,R3,N3,R55,N42")))], out/"finalRestore", binary=args.exe,
        stop=16432, everything=True)


if __name__ == "__main__":
    main()
