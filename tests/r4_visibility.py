"""Compare pre-fix and current room captures on the same pair of guided input streams."""
import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image
from campaign import ROOT
from r4_replay import check, digest, private


# The campaign, controller tick and actor in the recorded extended routes.
# Counts measure actual pixels changed by removing the draw. Matching background
# colours can make them lower than the number of opaque pixels in the atlas.
MEETINGS = {
    ("one", 3316, 1082): "nest",
    ("one", 10742, 1057): "Kami",
    ("one", 13887, 1004): "guide",
    ("one", 32950, 1069): "west",
    ("one", 33262, 1072): "east",
    ("one", 33562, 1072): "north",
    ("two", 18875, 157): "island",
    ("two", 57574, 1346): "wolf",
}


def read(folder):
    fields, exposures, ids, traces = {}, {}, set(), {}
    for era in ("one", "two"):
        run = private(folder/era)
        record = json.loads((run/"verified.json").read_bytes())
        check(record["verified"] and record["samples"] == digest(run/"pixels.jsonl"), "Unverified run")
        traces[era] = (record["buttons"], record["trace"], record["slot"], record["frames"])
        for line in (run/"pixels.jsonl").read_bytes().splitlines():
            row = json.loads(line)
            if row["kind"] not in ("actor", "player"):
                continue
            ident = (era, row["tick"], row["sheet"])
            key = (*ident, row["frame"], row["dir"], row["flip"], row["kind"], row["raw"])
            fields[key] = row["pixels"]
            if row["kind"] == "actor" and ident in MEETINGS:
                exposures[MEETINGS[ident]] = row["pixels"]
            if era == "two" and row["kind"] == "player":
                ids.add(row["sheet"])
    return fields, exposures, ids, traces


def halo_clearance(folder):
    """Find every opaque halo pixel above each actual player contribution."""
    with Image.open(ROOT/"userdata/content/base/effects/halo/sheet.png") as png:
        halo = png.convert("RGBA")
    mask = [(i, j, halo.getpixel((i, j))[:3]) for i in range(halo.width)
            for j in range(halo.height) if halo.getpixel((i, j))[3]]
    check(mask, "Missing halo")
    gaps = Counter()
    for row in map(json.loads, (folder/"pixels.jsonl").read_bytes().splitlines()):
        if row["kind"] != "player" or row["sheet"] != 1053:
            continue
        with Image.open(folder/"pixels"/f'{row["tick"]}.png') as png:
            picture = png.convert("RGB")
        x, top, right, _ = row["bounds"]
        matches = [top-y-halo.height
                   for y in range(max(0, top-halo.height-10), top-halo.height+1)
                   for left in range(max(0, x-16), min(right+6, picture.width-halo.width+1))
                   if all(picture.getpixel((left+i, y+j)) == rgb for i, j, rgb in mask)]
        check(len(matches) == 1 and matches[0] > 0, f'Halo obscured at tick {row["tick"]}')
        gaps[matches[0]] += 1
    check(gaps, "No visible mallet poses")
    return dict(gaps)


def verify(previous, current, transforms):
    before, old, _, prev = read(previous)
    after, new, ids, now = read(current)
    check(prev == now, "The HUD comparison needs identical inputs, traces and saves")
    for branch, transformed in [("chamber", 916), ("perfect", 914)]:
        folder = private(transforms/branch if transforms else current/(branch+"Proof"))
        proof = json.loads((folder/"verified.json").read_bytes())
        check(proof["verified"] and proof["samples"] == digest(folder/"pixels.jsonl"), "Unverified transformation")
        seen = {r["sheet"] for r in map(json.loads, (folder/"pixels.jsonl").read_bytes().splitlines())
                if r["kind"] == "player"}
        check({transformed-1, transformed} <= seen, "Missing base or transformed body")
        ids.update(seen)
    check(set(range(900, 906)) | set(range(912, 919)) <= ids, "Missing Legacy II costume")
    shared = before.keys() & after.keys()
    reduced = [k for k in shared if after[k] < before[k]]
    check(not reduced, f"Lost visibility at {reduced[:5]}")
    check(set(old) == set(new) == set(MEETINGS.values()), "Missing exposure")
    check(new["north"] >= old["east"], "North Hut resident still obscured")
    check(all(new[k] > old[k] for k in old if k != "east"), "Occlusion regression")
    return dict(halo_gaps=halo_clearance(current/"one"),
                compared=len(shared), improved=sum(after[k] > before[k] for k in shared),
                reduced=len(reduced), before=old, after=new, player_sheets=sorted(ids))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--transforms", type=Path, help="Verified branches from r4_transform.py")
    args = parser.parse_args()
    print(json.dumps(verify(args.previous, args.current, args.transforms)))
