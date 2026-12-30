"""Cold-play private controller scripts and check the exact Scouter record earned."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile
import time

from PIL import Image

from campaign import CONTINUE, CONTENT, EXE, ROOT, check
from phase8h import CHECKS, SLOT, digest, environment, launch, private
from replay_trace import commands

START = 0x380
COUNT = 232
# Native database IDs. Scene-only sightings and inactive templates are
# accounted for separately from records unlocked with a live cursor.
SCENES = {8, 21, 51, 111, 200}
UNPLACED = {17, 88, 140, 183}
UNSPAWNED = {127, 186, 231}
DUPLICATE = {81}


def coverage(ids):
    missing = set(range(COUNT)) - ids
    check(missing == SCENES | UNPLACED | UNSPAWNED | DUPLICATE,
          f"Recheck Scouter coverage, missing {sorted(missing)}")


def visible(image, index):
    # At native resolution the empty grid has only black and green pixels.
    # Even a valid unlock and a nonempty description can hide a blank idle.
    check(image.size == (240, 160), "Expected a native Scouter frame")
    rgb = image.convert("RGB")
    grid = {color for _, color in rgb.crop((8, 8, 104, 104)).getcolors(96 * 96)}
    check(grid - {(0, 0, 0), (0, 74, 0)}, f"Empty Scouter sprite at {index}")
    label = rgb.crop((8, 128, 104, 151)).getcolors(96 * 23)
    check(any(color == (255, 255, 255) for _, color in label), f"Empty Scouter label at {index}")


def review(paths, player, db):
    build = digest(player)
    ids = set()
    for path in paths:
        report = json.loads(private(path / "report.json").read_bytes())
        check(report["player"] == build, "Different player")
        for row in report["results"]:
            index, frames = row["index"], row["frames"]
            folder = private(path / f"scan-{index:03}")
            check(row["player"] == build and index not in ids
                  and digest(private(folder / "buttons.txt")) == row["buttons"]
                  and digest(private(folder / f"f{frames:06}.png")) == row["image"],
                  "Duplicate or changed scan")
            state = json.loads(private(folder / "state.jsonl").read_bytes())
            seed = private(folder / "start.sav")
            check(digest(seed) == row["seed"], "Scan branch source changed")
            confirm(index, frames, json.loads(seed.read_bytes())["story"]["flags"], state)
            with Image.open(folder / f"f{frames:06}.png") as image:
                visible(image, index)
            ids.add(index)
    coverage(ids)
    print(len(ids), "new scans,", len({db[i]["name"] for i in ids}), "name IDs", flush=True)


def confirm(index, frames, flags, state):
    check(type(index) is int and 0 <= index < COUNT, "Invalid scan index")
    check(len(flags) >= (START + COUNT) // 8 and all(
        not flags[bit // 8] & (1 << (bit % 8)) for bit in range(START, START + COUNT)
    ), "Use a slot with no prior scans")
    unlocked = [n - START for n in state["story"]["flags"] if START <= n < START + COUNT]
    check(state["dump"] == frames and unlocked == [index], f"Wrong scan {index}, observed {unlocked}")


def replay(player, build, out, job):
    index, seed, script = job
    folder = out / f"scan-{index:03}"
    slot = folder / "profile" / SLOT
    buttons = folder / "buttons.txt"
    slot.parent.mkdir(parents=True)
    # The played prefix may visit a pad before it opens the Scouter.
    # Keep the original bytes separate from the game's writable copy.
    initial = seed.read_bytes()
    (folder / "start.sav").write_bytes(initial)
    slot.write_bytes(initial)
    text = script.read_text("ascii").strip()
    buttons.write_text(text, encoding="ascii")
    frames = sum(n for _, n in commands(text))
    check(0 < frames < 6000000 and build == digest(player), "Unexpected replay length or player")
    cmd = launch(folder / "profile", "--launcher-keys", CONTINUE, "--input-file", buttons,
                 "--frames", str(frames), "--dump", folder, "--dump-every", str(frames),
                 "--size", "240x160")
    cmd[0] = player
    start = time.monotonic()
    with (folder / "run.log").open("wb") as log:
        proc = subprocess.run(cmd, cwd=ROOT, env=environment(), timeout=300, stdout=log, stderr=subprocess.STDOUT)
    seconds = round(time.monotonic() - start, 3)
    check(proc.returncode == 0 and f"{frames} steps (".encode() in (folder / "run.log").read_bytes(),
          f"Player failed at {index}")
    state = json.loads((folder / "state.jsonl").read_bytes())
    confirm(index, frames, json.loads(seed.read_bytes())["story"]["flags"], state)
    image = folder / f"f{frames:06}.png"
    with Image.open(image) as frame:
        visible(frame, index)
    result = dict(index=index, frames=frames, seconds=seconds, seed=digest(seed), buttons=digest(buttons),
                  image=digest(image), player=build)
    (folder / "result.json").write_text(json.dumps(result))
    print(index, frames, seconds, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path, nargs="?")
    parser.add_argument("plan", type=Path, nargs="?")
    parser.add_argument("--review", type=Path, nargs="+", help="Verify all final scan batches together")
    parser.add_argument("--jobs", type=int, default=1, choices=(1, 2, 3))
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    player = private(args.candidate) if args.candidate else EXE
    build = digest(player)
    db = json.loads((CONTENT / "base/ui/menu/scouter.json").read_bytes())["db"]
    check(len(db) == COUNT and db[80] == db[81], "Reaudit installed database")
    if args.review:
        return review(args.review, player, db)
    check(args.campaign and args.plan, "Supply a campaign archive and scan plan")
    archive = private(args.campaign)
    legs = json.loads(private(archive / "run.json").read_bytes())["legs"]
    earned = {r["after"] for r in legs if r["after"] == digest(private(archive / r["name"] / "result.sav"))}
    jobs = []
    ids = set()
    for entry in json.loads(private(args.plan).read_bytes()):
        index = entry["index"]
        seed = private(CHECKS / entry["source"])
        script = private(CHECKS / entry["buttons"])
        check(index in range(COUNT) and index not in ids and digest(seed) in earned
              and digest(script) == entry["sha256"], "Duplicate scan or unverified inputs")
        ids.add(index)
        jobs.append((index, seed, script))
    check(jobs, "No scan controls")
    out = Path(tempfile.mkdtemp(prefix="phase8h-scans-", dir=CHECKS))
    print(out, flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(lambda job: replay(player, build, out, job), jobs))
    missing = sorted(set(range(COUNT)) - ids)
    report = dict(player=build, results=results, missing=missing)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(len(ids), "unlocks.", len({db[i]["name"] for i in ids}), "name IDs. Missing", missing)


if __name__ == "__main__":
    main()
