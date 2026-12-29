"""Reconcile the per-phase retry run with the roster, behavior sheet and unbranched route."""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_opponents import ROOT, check_selectors, digest, opponents, private, require


def guide(path):
    stages = {}
    for line in path.read_text(encoding="utf8").splitlines():
        if not re.match(r"^\| \d+ \|", line):
            continue
        ty, label, fighter, style, gain, result = line.strip("| ").split(" | ")
        name, _, n = label.replace("`", "").partition(" ")
        key = name, int((n or "1").split("/")[0])
        who = {"Goku": 0, "Gohan": 1, "Vegeta": 4, "Trunks": 9, "Piccolo": 10}[fighter]
        require(result and key not in stages, f"Missing or duplicate callback {name}")
        stages[key] = int(ty), style, who, int(gain)
    return stages


def verify(doc, roster, text):
    require("test result: ok. 1 passed" in text, "Playthrough failed")
    expected = {(r["goal"], r["stage"]): (ty, r["style"]) for ty, r in roster.items()}
    require({k: v[:2] for k, v in doc.items()} == expected, "Guide differs from controllers")
    trials = Counter()
    wins = Counter()
    stages = Counter()
    active = None
    for line in text.splitlines():
        if line.startswith("R5 attempt "):
            name, n = line.split()[2].split("/")
            require(active is None, "Abandoned retry")
            active = name, int(n) + 1
        if line.startswith("R5 continue "):
            name, n = line.split()[2].split("/")
            key = name, int(n) + 1
            require(key == active, "Wrong return from title")
            active = None
            row = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", line)}
            ty, _, leader, _ = doc[key]
            require(row["foe"] == ty and row["leader"] == leader, f"Wrong combatant {key}")
            require(row["loaded"] == doc[name, 1][2], f"Wrong restored leader {key}")
            require(row["guard"] > 0 and row["damage"] >= row["hp"] > 0, f"Missing guard or KO {key}")
            trials[key] += 1
        if line.startswith("Combat "):
            name, n, who, ty, gain = re.match(
                r"Combat (\S+) stage (\d+)/\d+ leader (\d+) type (\d+) .* xp \+(\d+) ", line
            ).groups()
            k = name, int(n)
            require((int(ty), int(who), int(gain)) == (doc[k][0], *doc[k][2:]), f"Wrong XP owner {k}")
            stages[k] += 1
        if line.startswith("R5 rematch "):
            name = line.split()[2]
            require(all(trials[k] == 1 and stages[k] >= 1 for k in doc if k[0] == name),
                    f"Rematch before KO and win {name}")
            wins[name] += 1
    require(active is None and trials == Counter(doc.keys()), "Missing or repeated Continue")
    require(wins == Counter({name for name, _ in doc}), "Missing or repeated rematch")
    require(all(stages[k] >= 2 for k in doc), "Missing normal victory after retry")
    return len(trials), len(wins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("normal", type=Path)
    parser.add_argument("branched", type=Path)
    args = parser.parse_args()
    check_selectors()
    report = verify(guide(ROOT / "docs/R5_GUIDED.md"), opponents(),
                    private(args.log).read_text(encoding="utf8"))
    for name in ["buttons.txt", "second.txt", "saves/legacy-one/slot1.sav"]:
        require(digest(private(args.normal / name)) == digest(private(args.branched / name)),
                f"Retry changed {name}")
    print("PASS", report[0], "phase losses and continues,", report[1], "rematches, unchanged winning routes")
