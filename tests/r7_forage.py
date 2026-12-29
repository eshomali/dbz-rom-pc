"""Walk to every Legacy I field pickup from a reached pad or door on an earned save."""

import argparse
from collections import Counter, defaultdict, deque
import json
import os
from pathlib import Path
import subprocess
import tempfile

from tools.audit.r7_first import FIELD
from tools.audit.r7_second import walk
from tools.inventory.rom import Invalid, require

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "checks"
TEST = "legacy_test::forage::earned_return"
SLOT = Path("saves/legacy-one/slot1.sav")
GIFTS = {"i.island.return": (1, 2), "i.bridge.cross": (1, 0),
         "i.revive": (1, 1), "i.detour.lab": (0, 1)}


def private(path):
    full = path.resolve(strict=True)
    require(CHECKS.resolve() in full.parents and full.is_file(), "Use an isolated input under checks")
    return full


def read_fields(pack):
    for i in range(42):
        folder = pack / "maps" / f"l1_{i:02}"
        yield json.loads((folder / "source.json").read_bytes()), json.loads((folder / "collision.json").read_bytes())


def destinations(rows, collision, landmarks):
    """Independent check of banks using only the import and observed pad and door landings."""
    width, height = collision["width"], collision["height"]
    cells = walk(collision["walk"], width, height)
    queue = deque((x // 8, y // 8) for x, y in landmarks)
    feet = set()
    while queue:
        i, j = queue.popleft()
        point = 8*i, 8*j
        if point in feet or not (0 <= i < width - 1 and 0 <= j < height):
            continue
        if not (cells[j*width+i] and cells[j*width+i+1]):
            continue
        feet.add(point)
        queue.extend(((i-1, j), (i+1, j), (i, j-1), (i, j+1)))
    sites = {}
    free = feet.difference(tuple(p["at"]) for p in rows)
    for row in rows:
        at = x, y = tuple(row["at"])
        if at not in sites:
            if any(max(abs(x-u), abs(y+4-v)) < 24 for u, v in feet):
                sites[at] = at
            else:
                require(bool(free), "No reachable bank")
                _, v, u = min(((x-u)**2 + (y-v)**2, v, u) for u, v in free)
                sites[at] = u, v
                free.remove((u, v))
        yield sites[at]


def gifts(lines):
    counts = Counter()
    for line in lines:
        if not line.startswith("R7 giftI "):
            continue
        _, _, route, key, *values = line.split()
        h, b, herbs, beans = map(int, values)
        dh, db = GIFTS[key]
        require(0 <= h <= 6 and 0 <= b <= 3 and (herbs, beans) == (min(6, h+dh), min(3, b+db)),
                "Unexpected scripted grant")
        counts[route, key] += 1
    return counts


def check(lines, areas):
    require(any(line.startswith(f"test {TEST} ...") or line.startswith("test third_test::play_third ...")
                for line in lines) and any(line.startswith("test result: ok. 1 passed") for line in lines)
            and not any("test result: FAILED" in line for line in lines),
            "No passing Windows pickup probe")
    require(Counter(line for line in lines if line.startswith(("R7 capI ", "R7 orbI "))) ==
            Counter(["R7 capI 11 6", "R7 capI 19 3", "R7 orbI 31 5", "R7 orbI 32 10", "R7 orbI 33 20"]),
            "Missing full bag or depleted EP check")
    landmarks = defaultdict(set)
    walks = {}
    breaks = set()
    for line in lines:
        if line.startswith("R2 padI "):
            room, x, y = map(int, line.split()[2:5])
            landmarks[room].add((x, y))
        elif line.startswith("R2 walkI "):
            room, x, y = map(int, line.split()[8:11])
            landmarks[room].add((x, y))
        elif line.startswith("R2 smashI "):
            room, _, _, x, y, u, v = map(int, line.split()[2:])
            if min(u, v) >= 0:
                breaks.add((room, x, y))
        elif line.startswith("R7 forageI "):
            room, slot, item, x, y, ax, ay, u, v = map(int, line.split()[2:])
            require((room, slot) not in walks and (ax, ay) in landmarks[room], "Unproved start or duplicate")
            require(max(abs(x-u), abs(y+4-v)) <= 24, "Out-of-range pickup")
            walks[room, slot] = item, (x, y), (ax, ay) != (u, v)
    items = Counter()
    relocated = covered = moved = 0
    for room, (area, collision) in enumerate(areas):
        rows = area["pickups"]
        sites = destinations(rows, collision, landmarks[room])
        for index, source in enumerate(rows):
            item, at, walked = walks.pop((room, index))
            require(item == source["item"], "Wrong field variant")
            require(at == next(sites), "Unexpected field relocation")
            moved += walked
            relocated += at != tuple(source["at"])
            items[item] += 1
            if any(o["at"] == source["at"] for o in area["obstacles"]):
                require((room, *source["at"]) in breaks, "Missing confirmed obstacle strike")
                covered += 1
    require(not walks and items == FIELD and covered == 24 and moved == 234 and relocated == 31,
            "Incomplete or changed field sweep")
    return dict(collected=sum(items.values()), walked=moved, adapted=relocated,
                struck_cover=covered, by_id=dict(items))


def run(binary, save, fresh):
    target = CHECKS / "r7close"
    target.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=target, prefix="forage-"))
    print(out, flush=True)
    slot = out / SLOT
    slot.parent.mkdir(parents=True)
    slot.write_bytes(private(save).read_bytes())
    env = {key: value for key, value in os.environ.items() if not key.startswith("WF_")}
    env.update(WF_R7_FORAGE="1", WF_R6_EPILOGUE=str(out))

    def replay(name, log):
        with log.open("wb") as stream:
            subprocess.run([binary, "--exact", name, "--ignored", "--nocapture", "--test-threads=1"],
                           check=True, stdout=stream, stderr=subprocess.STDOUT, cwd=ROOT, env=env)
        return log.read_text(encoding="utf-8", errors="replace").splitlines()

    lines = replay(TEST, out / "probe.log")
    result = check(lines, read_fields(ROOT / "userdata/content/legacy-one"))
    require(gifts(lines) == {("deferred", "i.detour.lab"): 1}, "Missing postgame lab hand-in")
    if fresh:
        opening = replay("legacy_test::play_legacy_one", out / "opening.log")
        require(gifts(opening) == {("main", key): 1 for key in GIFTS}, "Missing fresh hand-in")
        result["scripted_grants"] = sum(sum(pair) for pair in GIFTS.values())
        older = replay("legacy_test::forage::compatibility", out / "compatibility.log")
        # Native --nocapture can print the first event on the test name line.
        require([line.split()[-1] for line in older if "R7 compatibleI " in line]
                == ["classic", "legacy-one"], "Missing Classic or old template startup")
        result["compatibility"] = ["classic", "without_pickups"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observer", type=Path)
    parser.add_argument("save", type=Path, help="Isolated earned direct West City slot under checks")
    parser.add_argument("--fresh", action="store_true", help="Also run the full Legacy I timeline and startup checks")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.observer.resolve(strict=True), args.save, args.fresh)))
    except (Invalid, KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc) if isinstance(exc, Invalid) else "Check the private observer input and logs")


if __name__ == "__main__":
    main()
