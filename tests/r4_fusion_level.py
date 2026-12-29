"""Get the level-up scene while the forced fusion is still fighting in 18-14."""
import argparse
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_branches import ROOT, commands, run

SOURCE = ROOT/"checks/r4close/stable/run013"
AT = 298314


def plan():
    # Leave the last enemy and skip the final farm rotation. Vegeta enters
    # the two boss fights near the next threshold. Preserve the save-pad
    # visit, retry the dance and finish while the fused body is active.
    steps = list(commands("N22,R24,D86,U16,R25,N26"))
    tick = 0
    for k, n in commands((SOURCE/"buttons.txt").read_text(encoding="ascii").strip()):
        start, end = max(299760, tick), min(tick+n, 305457)
        if start < end:
            steps.append((k, end-start))
        tick += n
        if tick >= 305457:
            break
    steps += list(commands(
        "A2,N5,A2,N8,A2,N9,N115,N75,N52,N173,R,N1,B,N1,R,N1,A,N1,D,N92,N202,"
        "N84,N25,U39,A2,N18,A2,N12,U32,LU7,U21,"+
        "A1,N4,"*30+"N2,"+"A1,N4,"*48+"N2,R17,"+
        ("A1,N4,"*46+"N3,")*2+"RU14,R4,"+"A1,N4,"*46+"N3,N100,R12,"+"A1,N4,"*46+"N3,N80"))
    return [dict(at=AT, label="component_level", steps=steps)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    run(SOURCE, plan(), args.output, binary=args.exe, stop=AT, watch=[93], frames=True)
