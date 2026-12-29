"""Replay branches from real button prefixes, with exact presented-action evidence."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import ROOT, check, commands, digest, private, test_binary

INVENTORY = ROOT/"checks/r4/inventory/shots.json"


def targets(data, everything=False):
    out = {}
    for s in data["sheets"].values():
        sampled = data["pixels"]["samples"].get(s["image"], {})
        for name, track in s["animations"].items():
            if name not in sampled or everything:
                key = s["sheet"], track["raw_index"]
                check(key not in out, "Ambiguous raw action")
                out[key] = name
    return out


def validate(branches, frames):
    labels = {"base"}
    at = 0
    for b in branches:
        check(set(b) == {"at", "label", "steps"}, "Only a controller branch is allowed")
        label = b["label"]
        check(re.fullmatch("[A-Za-z0-9_-]{1,96}", label) and label not in labels, "Invalid branch name")
        labels.add(label)
        check(type(b["at"]) is int and at <= b["at"] <= frames, "Branches must be in prefix order")
        at = b["at"]
        check(b["steps"] and all(type(k) is type(n) is int and 0 <= k < 1024 and 1 <= n <= 100000
                                 for k, n in b["steps"]), "Invalid button sequence")
    return labels


def play(binary, fixture, dest, plan, content):
    dest.mkdir(parents=True)
    (dest/"plan.json").write_text(json.dumps(plan, separators=(",", ":")), encoding="ascii")
    if (fixture/"start.sav").exists():
        shutil.copyfile(private(fixture/"start.sav"), dest/"start.sav")
    env = dict(os.environ, WF_REPLAY_DIR=str(dest))
    for var in ("WF_LEGACY_TEST_CONTENT", "WF_CLASSIC", "WF_ROM", "WF_R4_SCRIPTS"):
        env.pop(var, None)
    if content:
        env["WF_LEGACY_TEST_CONTENT"] = str(content.resolve(strict=True))
    with (dest/"stdout.log").open("wb") as out, (dest/"stderr.log").open("wb") as err:
        subprocess.run([binary, "--ignored", "--exact", "replay_test::branches::play", "--nocapture"],
                       env=env, cwd=ROOT, check=True, stdout=out, stderr=err, timeout=2400)
    check("test result: ok. 1 passed" in (dest/"stdout.log").read_text(errors="replace"), "Test did not run")


def run(fixture, branches, output, binary=None, content=None, each=False, frames=False,
        everything=False, repeat=True, inventory=INVENTORY, stop=None, special=False,
        watch=None, blank=None, battle=None):
    fixture, output = private(fixture), private(output)
    if binary is None:
        binary = test_binary()
    binary = binary.resolve(strict=True)
    buttons = private(fixture/"buttons.txt")
    base = list(commands(buttons.read_text(encoding="ascii").strip()))
    total = sum(n for _, n in base)
    if stop is not None:
        check(0 < stop <= total, "Invalid prefix length")
        total = stop
        prefix = []
        for k, n in base:
            prefix.append((k, min(stop, n)))
            stop -= n
            if stop <= 0:
                break
        base = prefix
    labels = validate(branches, total)
    names = targets(json.loads(inventory.read_bytes()), everything)
    plan = dict(base=base, branches=branches, targets=sorted(names), frames=frames, each=each)
    if special:
        plan["special"] = True
    if battle is not None:
        check(not special and not (fixture/"start.sav").exists(), "Battle must start from the launcher")
        plan["battle"] = battle
    if watch:
        plan["watch"] = sorted(set(watch))
    if blank:
        check(watch and all(s in watch and (s,r) in names for s,r in blank), "Missing blank target")
        plan["blank"] = sorted(blank)
    play(binary, fixture, output, plan, content)
    rows = list(map(json.loads, (output/"pixels.jsonl").read_bytes().splitlines()))
    results = list(map(json.loads, (output/"results.jsonl").read_bytes().splitlines()))
    check(len(results) == len(labels) and {r["label"] for r in results} == labels, "Incomplete plan")
    check(results[-1]["tick"] == total, "Incorrect base length")
    for row in rows:
        check(row["pixels"] > 0 and (row["sheet"], row["raw"]) in names and row["label"] in labels,
              "Unmatched draw")
    if repeat:
        second = output/"repeat"
        play(binary, fixture, second, plan, content)
        for name in ("plan.json", "pixels.jsonl", "results.jsonl"):
            check(digest(output/name) == digest(second/name), f"Divergence in {name}")
        images = {r["file"] for r in rows if r["file"]}
        if watch:
            check(digest(output/"transitions.jsonl") == digest(second/"transitions.jsonl"), "Transition drift")
            for line in (output/"transitions.jsonl").read_bytes().splitlines():
                row = json.loads(line).get("zero")
                if row:
                    check(blank and (row["sheet"], row["raw"]) in blank and row["pixels"] == 0, "Bad zero draw")
                    if row["file"]:
                        images.add(row["file"])
        for name in images:
            check(digest(output/name) == digest(second/name), f"Image changed in {name}")
    counts = dict(schema=1, repeated=repeat, frames=total+sum(n for b in branches for _, n in b["steps"]),
                  base=total, branches=len(branches), records=len(rows),
                  actions=len({(r["sheet"], r["raw"]) for r in rows}), inventory=digest(inventory),
                  plan=digest(output/"plan.json"), observer=digest(binary), buttons=digest(buttons),
                  slot=digest(output/"start.sav") if (output/"start.sav").exists() else None,
                  samples=digest(output/"pixels.jsonl"), results=digest(output/"results.jsonl"))
    if watch:
        counts["transitions"] = digest(output/"transitions.jsonl")
    (output/"proof.json").write_text(json.dumps(counts), encoding="ascii")
    print(output.name, {k:counts[k] for k in ("frames","branches","records","actions","repeated")}, flush=True)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("plan", help='JSON branch list or "-" for a base replay only')
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--content", type=Path)
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    parser.add_argument("--stop", type=int, help="Only run the first N base frames")
    parser.add_argument("--each", action="store_true", help="Deduplicate separately within each branch")
    parser.add_argument("--special", action="store_true", help="Observe flight patrols and Scouter menu sprites only")
    parser.add_argument("--frames", action="store_true", help="Keep each positive sample image")
    parser.add_argument("--all", action="store_true", help="Test all track IDs, including the earlier matches")
    parser.add_argument("--once", action="store_true", help="Exploration only. Excluded from verified reports.")
    args = parser.parse_args()
    run(args.fixture, [] if args.plan == "-" else json.loads(Path(args.plan).read_bytes()), args.output,
        args.exe, args.content, args.each, args.frames, args.all, not args.once, args.inventory, args.stop, args.special)
