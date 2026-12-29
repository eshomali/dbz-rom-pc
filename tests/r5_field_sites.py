"""Join private source census records to every runtime field opponent and check reach."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import re

from campaign import ROOT, check
from r4_replay import private

# These isolated crater shelves do not connect to any on-foot arrival
# using Buu's 16x8 footprint. Only these exact rim placements are legal.
RIM = {2: (784, 232), 6: (432, 320), 8: (208, 232)}


def layer(text, size):
    grid = bytearray()
    count = shift = state = 0
    for octet in base64.b64decode(text, validate=True):
        count |= (octet & 127) << shift
        check(count <= size - len(grid) and shift <= 14, "Invalid collision run")
        if octet > 127:
            shift += 7
        else:
            grid.extend(bytes([state]) * count)
            count = shift = 0
            state ^= 1
    check(not shift and len(grid) == size, "Incomplete collision layer")
    return grid


def inspect(grid, at):
    w, h, walk, shot = grid
    x, y = at

    def fit(u, v):
        return (0 <= u <= w * 8 - 16 and 0 <= v <= h * 8 - 8
                and all(walk[j*w+i] for j in range(v//8, (v+7)//8+1) for i in range(u//8, (u+15)//8+1)))

    def sight(dx, dy):
        if not 24**2 <= dx*dx + dy*dy <= 56**2 or not fit(x+dx, y+dy):
            return False
        for n in range(33):
            idx = ((y + 4 + int(n*dy/32)) // 8)*w + (x + 8 + int(n*dx/32)) // 8
            if not (walk[idx] and shot[idx]):
                return False
        return True

    check(fit(x, y), f"Bad 16x8 enemy footprint at {at}")
    for radius in range(24, 57, 8):
        for dx in range(-radius, radius+1, 8):
            for dy in range(-radius, radius+1, 8):
                if max(abs(dx), abs(dy)) == radius and sight(dx, dy):
                    return x + dx, y + dy
    raise ValueError(f"No legal approach to {at}")


LIVE = re.compile(r"R5 encounter(I{1,2}) (\d+) (\d+) (\d+) \((\d+), (\d+)\) \((\d+), (\d+)\) (\d+)$")


def observations(report, logs, traces):
    """Only a live actor in a probe or button replay proves activation."""
    sites = {row["type"]: row for row in report}
    for log in logs:
        for line in log.read_text(encoding="utf8").splitlines():
            if "R5 encounterI" not in line:
                continue
            match = LIVE.search(line)
            check(match, f"Malformed live encounter in {log.name}")
            game = len(match[1])
            source, slot, ty, x, y, u, v, key = map(int, match.groups()[1:])
            site = sites.get(ty)
            check(site and (site["game"], site["source"], site["slot"]) == (game, source, slot),
                  (game, source, slot, ty, "wrong live placement"))
            check(key in (16, 32, 64, 128), (ty, key, "invalid approach input"))
            site.setdefault("probe", dict(log=log.name, start=[x, y], feet=[u, v], input=key))
    for directory in traces:
        files = sorted(directory.rglob("trace.jsonl"))
        check(files, f"No replay traces under {directory}")
        for file in files:
            seen = set()
            with private(file).open(encoding="utf8") as stream:
                for line in stream:
                    frame = json.loads(line)
                    for _, ty, x, y, _ in frame["enemies"]:
                        if ty not in sites or ty in seen:
                            continue
                        site = sites[ty]
                        check(frame["area"] == [99, site["room"] + 1, 1],
                              (ty, frame["area"], "wrong live area"))
                        seen.add(ty)
                        site.setdefault("replay", dict(path=str(file.relative_to(ROOT / "checks")),
                                                       frame=frame["frame"], first_at=[x, y]))
    missing = []
    for game in (1, 2):
        rows = [row for row in report if row["game"] == game]
        absent = [(row["source"], row["slot"]) for row in rows if "probe" not in row and "replay" not in row]
        print(f"Live {game} | {len(rows) - len(absent)}/{len(rows)} unique | "
              f"{sum('probe' in row for row in rows)} probes | "
              f"{sum('replay' in row for row in rows)} replay | {len(absent)} missing", absent[:40])
        missing.extend((game, *pair) for pair in absent)
    return missing


def verify(run, census, content, output, logs=(), traces=(), require_live=False):
    rows = [json.loads(line.split("R5 patrols ", 1)[1])
            for log in (run, *logs) for line in log.read_text(encoding="utf8").splitlines()
            if "R5 patrols [" in line]
    check(rows and len(rows[0]) == 836 and all(r == rows[0] for r in rows),
          "Run the Legacy III postgame observer with WF_R5_FIELD_AUDIT=1")
    actual = {tuple(r[:3]): r[3:] for r in rows[0]}
    check(len(actual) == len({r[6] for r in rows[0]}) == 836, "Duplicate placement or type")
    manifest = json.loads(census.read_bytes())
    report = []
    for game, folder, offset in ((1, "legacy-one/maps/l1_%02d", 1000), (2, "legacy-two/maps/l2_%03d", 1200)):
        placements = manifest[f"legacy{game}"]["placements"]
        rooms = sorted({p["room"] for p in placements if p["role"] == "field"})
        summary = Counter()
        for room in rooms:
            path = content / (folder % room)
            actors = json.loads((path / "source.json").read_bytes())["actors"]
            col = json.loads((path / "collision.json").read_bytes())
            w, h = col["width"], col["height"]
            grid = w, h, layer(col["walk"], w*h), layer(col["shot"], w*h)
            for p in placements:
                if p["room"] != room or p["role"] != "field":
                    continue
                slot = p["slot"]
                key = game, room, slot
                actor = actors[slot]
                area, x, y, ty, sheet, hp, strength, xp, loot = actual.pop(key)
                check(actor["at"] == p["at"] and actor["sprite"] == p["sprite"]
                      and (game == 1 or actor["class"] == p["cls"]), (key, "source drift"))
                check(sheet == p["sprite"] + offset, (key, "sprite"))
                meta = content / "legacy-art/sprites" / f"{sheet}_era_actor_{p['sprite']:03d}/sprite.json"
                check(json.loads(meta.read_bytes())["source"]["actor"] == p["sprite"], (key, "wrong atlas"))
                rank = room // 12 if game == 1 else 2 + room // 80
                expected = (24 + rank*10, 2 + rank, 10 + rank*5)
                if key in ((1, 28, 1), (2, 129, 5)):
                    expected = (38, 4, 20)
                elif sheet in (1090, 1097):
                    expected = (1, 2 + rank, 5)
                check((hp, strength, xp) == expected, (key, "stats"))
                no_drop = key in ((2, 109, 0), (2, 119, 2), (2, 322, 0)) or sheet in (1090, 1097)
                check(loot == int(not no_drop), (key, "drop eligibility"))
                if game == 1 and room == 9 and slot in RIM:
                    check((x, y) == RIM[slot] and sheet == 1097, (key, "wrong crater placement"))
                else:
                    check((p["at"][0]-x)**2 + (p["at"][1]-y)**2 <= 16**2, (key, "large relocation"))
                approach = inspect(grid, (x, y))
                summary["exact" if [x, y] == p["at"] else "shifted"] += 1
                summary[next(iter(p["when"]))] += 1
                report.append(dict(game=game, source=room, slot=slot, condition=p["when"], source_at=p["at"],
                                   source_class=p["cls"], room=area, at=[x, y], type=ty, sheet=sheet,
                                   hp=hp, strength=strength, xp=xp, drops=bool(loot), approach=approach))
        print("Sites PASS", game, len(rooms), dict(summary))
    check(not actual and len(report) == 836, "Runtime and census differ")
    missing = observations(report, [run, *logs], traces)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as stream:
        json.dump(report, stream)
    check(not require_live or not missing, f"{len(missing)} missing live placements, see {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("census", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--logs", nargs="+", type=Path, default=[], help="Additional Windows observer logs")
    parser.add_argument("--traces", nargs="+", type=Path, default=[], help="Private gameplay branch directories")
    parser.add_argument("--require-live", action="store_true", help="Require all 836 types to appear in play")
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    args = parser.parse_args()
    verify(private(args.run), private(args.census), args.content, private(args.out),
           list(map(private, args.logs)), list(map(private, args.traces)), args.require_live)
