"""Remeasure the two long Continues with earned slots and original controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import statistics
import tempfile

from campaign import EXE, check
from phase8h import CHECKS, SLOT, digest, plan, private, run


def case(folder, route, name):
    folder = private(folder)
    data = plan(folder / "plan.json", folder)
    check(data["route"] == route, "Wrong archived campaign")
    legs = data["legs"]
    i = next(i for i, leg in enumerate(legs) if leg["name"] == name)
    check(i > 0, "Expected a Continue")
    prior = private(folder / legs[i-1]["name"] / "result.sav")
    reference = private(folder / name)
    rows = json.loads(private(folder / "run.json").read_bytes())["legs"]
    check(rows[i]["name"] == name and digest(prior) == rows[i]["before"]
          and digest(private(reference / "result.sav")) == rows[i]["after"],
          "Archived save chain changed")
    return legs[i], prior, reference


def measure(folder, exe, job):
    leg, prior, reference = job
    dest = folder / leg["name"]
    profile = dest / "profile"
    slot = profile / SLOT
    slot.parent.mkdir(parents=True)
    slot.write_bytes(prior.read_bytes())
    timing = run(profile, dest, leg, False, executable=exe, measure_load=True)
    check(timing["startup"] is not None, "No first sample time")
    check(digest(slot) == digest(reference / "result.sav"), "Different save")
    check(digest(dest / "state.jsonl") == digest(reference / "state.jsonl"), "Different state")
    images = sorted(path.name for path in reference.glob("*.png"))
    check(images and images == sorted(path.name for path in dest.glob("*.png")), "Different images")
    for name in images:
        check(digest(dest / name) == digest(private(reference / name)), f"Different frame {name}")
    stages = re.findall(r"startup: (\w+) (\d+) ms", (dest / "release.log").read_text(errors="replace"))
    return dict(name=leg["name"], images=len(images), stages=stages, **timing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    parser.add_argument("mixed", type=Path)
    parser.add_argument("--baseline", type=Path, help="Earlier private player copy")
    parser.add_argument("--candidate", type=Path, help="Defaults to installed player")
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--overlaps", type=int, default=3)
    args = parser.parse_args()
    check(args.pairs > 0 and args.overlaps >= 0, "Invalid repetition count")
    jobs = [case(args.direct, "main", "iii-14"), case(args.mixed, "mixed", "iii-12")]
    out = Path(tempfile.mkdtemp(prefix="phase8h-launch-", dir=CHECKS))
    print(out, flush=True)
    builds = {"candidate": private(args.candidate) if args.candidate else EXE}
    if args.baseline:
        builds["baseline"] = private(args.baseline)
    hashes = {k: digest(path) for k, path in builds.items()}
    rows = []
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        for i in range(args.pairs + args.overlaps):
            overlap = i >= args.pairs
            for key in list(builds)[::1 if i % 2 else -1]:
                exe = builds[key]
                folder = out / f"{i:02}-{key}"
                check(digest(exe) == hashes[key], "Player changed during retest")
                if overlap:
                    futures = [pool.submit(measure, folder, exe, job) for job in jobs]
                    results = [f.result() for f in futures]
                else:
                    results = [measure(folder, exe, job) for job in jobs]
                for entry in results:
                    rows.append(dict(build=key, iteration=i, overlap=overlap, **entry))
                (out / "report.json").write_text(json.dumps(dict(hashes=hashes, runs=rows), indent=2))
                print(folder.name, "overlap" if overlap else "single", [r["startup"] for r in results], flush=True)
    for key in builds:
        for overlap in [False, True]:
            times = [r["startup"] for r in rows if r["build"] == key and r["overlap"] == overlap]
            if times:
                print(key, "overlap" if overlap else "single", "median", statistics.median(times), "max", max(times))


if __name__ == "__main__":
    main()
