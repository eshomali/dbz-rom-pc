"""Verify both powered Gotenks departures from the Diablo Desert ledge."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_branches as runner
from r4_native_cast import cold_proof
from r4_roster_finish import accepts


CHECKS = runner.ROOT / "checks"
OUTPUT = CHECKS / "r4finish/gotenks"
APPROACH = "29e0608e6b17c447324cf306beb1099d7637a5da4593dbe8875f2d16df298e06"
EXPECTED = {
    (120, 15): ("ss", 34, 13),
    (120, 16): ("ss", 34, 17),
    (121, 15): ("ss3", 35, 13),
}


def plans(approach):
    # The private input recording starts at the earned run023 slot. Fly to
    # Diablo, draw the War Machine left, dash up the 11-15 stairs, cross
    # 11-14 and perform Fusion Dance at the top of 11-13 near (128, 32).
    runner.check(runner.digest(approach) == APPROACH, "Changed Gotenks travel inputs")
    travel = approach.read_text("ascii")
    runner.check(sum(n for _, n in runner.commands(travel)) == 3873, "Incomplete Fusion Dance")
    # Skill 20 powers up Gotenks. Three shoulder taps select skill 22.
    start, ledge = travel + ",B3,N222,", "U2,N4,A2,N315"
    return [dict(at=0, label=label, steps=[list(s) for s in runner.commands(start + power + ledge)])
            for label, power in (("ss", ""), ("ss3", "l2,N3," * 3 + "B4,N260,"))]


def report(source, output, binary, approach):
    folder = runner.private(output / "paired/run023")
    branches = plans(approach)
    if not (folder / "proof.json").exists():
        runner.run(source, branches, folder, binary=binary, stop=1)
    plan = json.loads((folder / "plan.json").read_bytes())
    runner.check(branches == plan["branches"] and not ({"battle", "special"} & plan.keys()),
                 "Unexpected Gotenks branch or mode")
    samples = {}
    verified = cold_proof(source, folder, runner.digest(binary), runner.digest(runner.INVENTORY), samples)
    end = {d["label"]: d["end"] for d in map(json.loads, (folder / "results.jsonl").read_bytes().splitlines())}
    sheets = json.loads(runner.INVENTORY.read_bytes())["sheets"]
    rows = []
    for (sheet, raw), (label, form, room) in EXPECTED.items():
        last = end[label]
        runner.check(last["area"] == [11, 17, 1] and last["last"][1] == "inline_0x08082EB0"
                     and last["current"] == 5 and last["player"][4] == form, "Unexpected ledge outcome")
        sample = samples.get((sheet, raw), {}).get("sample")
        runner.check(sample and sample["label"] == label and sample["area"] == [11, room, 1]
                     and sample["ty"] == form and accepts(sample, sheets[str(sheet)]),
                     f"Missing visible powered Gotenks action {sheet}:{raw}")
        reason = (f"run023 {label} tick {sample['tick']}, form {form}, {sample['pixels']} changed pixels "
                  f"in 11-{room} during the 11-13 ledge crossing after Fusion Dance.")
        rows.append(dict(sheet=sheet, raw=raw, status="visible", reason=reason))
    return dict(rows=rows, runs=[verified["path"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=CHECKS / "r4next/actions6.exe")
    parser.add_argument("--source", type=Path, default=CHECKS / "r4close/stable/run023")
    parser.add_argument("--approach", type=Path, default=OUTPUT / "approach.txt")
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    output = runner.private(args.out)
    result = report(runner.private(args.source), output, args.exe, runner.private(args.approach))
    runner.private(output / "report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Verified {len(result['rows'])} powered Gotenks actions")


if __name__ == "__main__":
    main()
