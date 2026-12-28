"""Native travel evidence for R2. Keep installed data and output in private checks."""
import argparse
import base64
from collections import Counter, defaultdict, deque
import csv
from functools import lru_cache
import json
from pathlib import Path
import tempfile

from tools.inventory.rom import require
from .__main__ import ROOT
from .readiness_layers import Layers

DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
SLOTS = ("Goku", "Gohan", "Goten", "Kid Trunks", "Vegeta", "Gotenks")


def decode(encoded):
    """Alternating blocked/open counts as in MapDef::collision."""
    tiles = bytearray()
    count = shift = value = 0
    for octet in base64.b64decode(encoded, validate=True):
        count |= (octet & 127) << shift
        require(count <= 65536 - len(tiles) and shift <= 14, "invalid native walk run")
        if octet & 128:
            shift += 7
        else:
            tiles.extend(bytes([value]) * count)
            count = shift = 0
            value ^= 1
    require(len(tiles) == 65536 and not shift, "incomplete native walk grid")
    return tiles


def fits(tiles, x, y):
    """Half-open 16 by 8 foot box including every touched tile at unaligned pixels."""
    if x < 0 or y < 0 or x > 2032 or y > 2040:
        return False
    i = (y // 8) * 256 + x // 8
    width = 2 + (x % 8 != 0)
    return all(tiles[i:i+width]) and (y % 8 == 0 or all(tiles[i+256:i+256+width]))


def components(tiles):
    """4-connected graph of valid aligned foot positions. Diagonal contact alone cannot join it."""
    from array import array
    free = {i for i, v in enumerate(tiles) if v and i % 256 < 255 and tiles[i+1]}
    labels = array("H", [0]) * 65536
    sizes = [0]
    for start in sorted(free):
        if start not in free:
            continue
        free.remove(start)
        queue = deque([start])
        sizes.append(0)
        while queue:
            i = queue.popleft()
            labels[i] = len(sizes) - 1
            sizes[-1] += 1
            for nxt in (i+1, i-1, i+256, i-256):
                if nxt in free:
                    free.remove(nxt)
                    queue.append(nxt)
    return labels, sizes


def samples(r, push):
    """Candidate entry strip, center first, followed by aligned tiles and edges."""
    x, y, w, h = (r[k] for k in ("x", "y", "w", "h"))
    require(w > 0 and h > 0, "invalid native rect")

    def values(base, size):
        return sorted({base, base+size-1, base+size//2, *range((base+7)//8*8, base+size, 8)},
                      key=lambda n: (abs(n - base - size//2), n))

    dx, dy = DIRECTIONS[push]
    for q in values(x, w) if dy else values(y, h):
        for j in range(min(4, h if dy else w)):
            if dy:
                yield q, y + (j if dy > 0 else h-1-j)
            else:
                yield x + (j if dx > 0 else w-1-j), q


def landing(edge, x, y):
    a, b = edge["dest"]
    if edge.get("relative"):
        return a + x - edge["rect"]["x"], b + y - edge["rect"]["y"]
    return a, b


def camera(view, x, y):
    return [max(0, min(x+8-120, view[0])), max(0, min(y+4-80, view[1]))]


def inventory(content):
    layers = Layers(content)

    def read(key):
        return json.loads(layers.winner(key).read_bytes())

    rooms = {row["key"]: row for row in read("world/areas.json")["areas"]}
    edges = read("world/graph.json")["edges"]
    maps = sorted({k for room in rooms.values() for k in room["maps"]})
    require((len(rooms), len(maps), len(edges)) == (452, 427, 950), "native baseline changed")
    owners = defaultdict(list)
    for key, room in rooms.items():
        for v, name in enumerate(room["maps"], 1):
            owners[name].append([key, v])

    @lru_cache(maxsize=None)
    def terrain(name):
        tiles = decode(read(f"maps/{name}/collision.json")["walk"])
        labels, sizes = components(tiles)
        meta = read(f"maps/{name}/map.json")
        attrs = {p["name"]: p["value"] for p in meta["properties"]}
        return tiles, labels, sizes, [attrs["camera_max_x"], attrs["camera_max_y"]]

    @lru_cache(maxsize=None)
    def objects(name):
        return read(f"maps/{name}/objects.json")

    def node(name, x, y):
        tiles, labels, sizes, view = terrain(name)
        if not fits(tiles, x, y):
            return None
        i = labels[y//8*256 + x//8]
        require(i > 0, "walkable point missing component")
        return dict(x=x, y=y, ground=i, size=sizes[i], camera=camera(view, x, y))

    sheets = {}
    for name in maps:
        tiles, labels, sizes, view = terrain(name)
        sheets[name] = dict(owners=owners[name], ground_components=sizes[1:], camera_max=view,
                            active=layers.winners[f"maps/{name}/collision.json"],
                            props=len(objects(name)["props"]))
    routes = []
    cases = []
    exits = defaultdict(list)
    pads = defaultdict(list)
    for key, room in rooms.items():
        for v, name in enumerate(room["maps"], 1):
            group = next(item for item in objects(name)["areas"] if item["key"] == key)
            for obj in group["objects"]:
                if obj["type"] == "save_point":
                    r = obj["rect"]
                    here = node(name, r["x"] + r["w"]//2, r["y"] + r["h"]//2)
                    if here:
                        pads[key, v, here["ground"]].append(obj["list"]["index"])

    for i, edge in enumerate(edges):
        u, v = edge["from"], edge["to"]
        require(u in rooms and v in rooms, "unresolved native destination")
        source, target = rooms[u], rooms[v]
        one, two = edge.get("from_variant", 0), edge["variant"]
        require(0 <= one <= len(source["maps"]) and 0 <= two <= len(target["maps"]), "invalid variant")
        routes.append(dict(id=i, edge=edge, paths=[]))
        route = routes[-1]
        for si, src in enumerate(source["maps"], 1):
            if one and one != si:
                continue
            if "map_trigger_index" in edge:
                obj = objects(src)["map_triggers"][edge["map_trigger_index"]]
            else:
                obj = next(q for q in objects(src)["areas"] if q["key"] == u)["objects"][edge["object_index"]]
            if "push" in edge:
                push = edge["push"]
                require(push in DIRECTIONS and obj["push"] == push and obj["rect"] == edge["rect"]
                        and obj["to"]["key"] == v and obj["to"]["variant"] == two
                        and [obj["to"]["x"], obj["to"]["y"]] == edge["dest"], "exit binding drift")
                dx, dy = DIRECTIONS[push]
                face = push if edge["relative"] else obj["to"].get("facing") or push
                require(face in DIRECTIONS, "missing arrival direction")
            for ti, dst in enumerate(target["maps"], 1):
                if two and two != ti:
                    continue
                path = dict(source_layout=src, source_variant=si, destination_layout=dst, destination_variant=ti)
                route["paths"].append(path)
                if "push" not in edge:
                    path["status"] = "script"
                    if all(isinstance(q, int) for q in edge["dest"]):
                        path["arrival"] = node(dst, *edge["dest"])
                    path["trace"] = ("Follow flight altitude and landing flags." if u == "0-50" else
                                     "Capture caller, dynamic coordinates and returned control.")
                    continue
                path.update(status="source", facing=face)
                for x, y in samples(edge["rect"], push):
                    ax, ay = x-16*dx, y-16*dy
                    if not all(fits(terrain(src)[0], x-d*dx, y-d*dy) for d in range(17)):
                        continue
                    here = node(src, ax, ay)
                    bx, by = landing(edge, x, y)
                    dest = node(dst, bx, by)
                    if not dest and path["status"] == "escape":
                        continue
                    path.update(approach=here, threshold=[x, y], projected=[bx, by], arrival=dest)
                    if not dest:
                        path["status"] = "destination"
                        continue
                    sx, sy = DIRECTIONS[face]
                    if not all(fits(terrain(dst)[0], bx+d*sx, by+d*sy) for d in range(1, 17)):
                        path["status"] = "escape"
                        continue
                    path["status"] = "lane"
                    break
                if "approach" not in path:
                    # Some exits sit inside initially solid props. Locate valid
                    # feet farther back without pretending the approach is clear.
                    for d in range(16, 65, 8):
                        for x, y in samples(edge["rect"], push):
                            here = node(src, x - d*dx, y - d*dy)
                            if here:
                                path.update(probe=here, threshold=[x, y])
                                break
                        if "probe" in path:
                            break
                if "approach" in path:
                    here = path["approach"]
                    exits[u, si, here["ground"]].append([i, v])
                if "approach" in path or "probe" in path:
                    here = path.get("approach", path.get("probe"))
                    if not any(c[0] == i and c[3] == si for c in cases):
                        cases.append([i, *map(int, u.split("-")), si, here["x"], here["y"],
                                      push, *map(int, v.split("-")), two, face, *edge["dest"],
                                      int(bool(edge["relative"]))])
                path["trace"] = {
                    "source": "Check active blockers, script entry and non-grid approach.",
                    "destination": "Check on-enter collision, relative offsets and changed props.",
                    "escape": "Check arrival autowalk and alternate retreat directions.",
                    "lane": "Walk the candidate and recheck under actual flags and enemies.",
                }[path["status"]]
    counts = Counter()
    for route in routes:
        for path in route["paths"]:
            counts[path["status"]] += 1
            if path.get("arrival"):
                key = (route["edge"]["to"], path["destination_variant"], path["arrival"]["ground"])
                path["return_candidates"] = [n for n, dst in exits[key] if dst == route["edge"]["from"]]
                path["onward_candidates"] = [n for n, dst in exits[key] if dst != route["edge"]["from"]]
                path["pad_candidates"] = pads[key]
    require(all(r["paths"] for r in routes), "edge without variant")
    summary = dict(areas=len(rooms), layouts=len(maps), aliases=sum(len(v)>1 for v in owners.values()),
                   multiple=sum(len(r["maps"])>1 for r in rooms.values()), edges=len(edges),
                   by_kind=dict(Counter(e["kind"] for e in edges)), by_path=dict(counts), cases=len(cases))
    return dict(summary=summary, layouts=sheets, routes=routes), cases


FOLLOW_UP = {
    "entry moved": "Start from the incoming route and follow the arrival walk before approaching again.",
    "entry busy": "Complete the entry scene and check its objective and flag changes.",
    "entry redirected": "Trace the entry script and its replacement destination.",
    "entry blocked": "Check the source gate, breakables and collision before attempting this lane.",
    "other activation": "Identify the competing event and replay after its completion.",
    "other exit": "Check overlapping exits and their variant and destination predicates.",
    "no fade": "Inspect the active flag predicate, direction and full trigger span.",
    "arrival busy": "Wait for the arrival scene and test the first controllable frame.",
    "arrival blocked": "Check the destination wall and standable feet before and after the prerequisite.",
    "redirected": "Follow the intermediate warp through the final arrival.",
    "variant": "Compare the selector to the current chapter and party.",
    "outside camera": "Check camera limits at the actual landing.",
    "facing": "Check the departure direction and arrival animation.",
    "escape": "Walk from the landing to the next legal threshold or pad.",
}


def observations(report, cases, log):
    """Read both fresh copies of each approach. Reject duplicate and incomplete evidence."""
    expected = {(phase, case[0], case[3]) for phase in ("early", "return") for case in cases}
    counts = defaultdict(Counter)
    directions = {key: i for i, key in enumerate(("down", "up", "left", "right"))}
    manifests = {(case[0], case[3]): case for case in cases}
    for line in log.read_text(encoding="utf-8-sig").splitlines():
        if not line.startswith("R2 path "):
            continue
        row = json.loads(line.removeprefix("R2 path "))
        key = (row["phase"], row["id"], row["variant"])
        require(key in expected, "duplicate or unexpected approach")
        expected.remove(key)
        route = report["routes"][row["id"]]
        require(row["status"] == "cleared" or row["status"] in FOLLOW_UP, "unknown approach outcome")
        if row["status"] == "cleared":
            case = manifests[row["id"], row["variant"]]
            approach = row.get("approach")
            require(isinstance(approach, list) and 1 <= len(approach) <= 33
                    and all(isinstance(p, list) and len(p) == 2 and all(type(v) is int for v in p)
                            for p in approach), "missing field approach")
            x, y = approach[-1]
            require(abs(case[4] - x) + abs(case[5] - y) <= 1, "start outside the planned approach")
            require(row["area"][:2] == list(map(int, route["edge"]["to"].split("-")))
                    and (not case[9] or row["area"][2] == case[9])
                    and row["area"][2] in [p["destination_variant"] for p in route["paths"]]
                    and len(row["player"]) >= 3 and len(row["camera"]) == 4, "unmatched arrival")
            x, y, facing = row["player"][:3]
            left, top, right, bottom = row["camera"]
            require(facing == directions[case[10]] and left < x+16 and x < right
                    and top < y+8 and y < bottom, "wrong arrival facing or camera")
        route.setdefault("observations", []).append(row)
        counts[row["phase"]][row["status"]] += 1
    require(not expected, "missing approach observations")
    report["summary"]["observations"] = {k: dict(v) for k, v in counts.items()}
    results = Counter()
    follow_up = []
    for case in cases:
        records = report["routes"][case[0]]["observations"]
        phases = {r["phase"] for r in records if r["variant"] == case[3] and r["status"] == "cleared"}
        results["both" if len(phases) == 2 else next(iter(phases), "neither")] += 1
        if not phases:
            failed = {r["phase"]: r["status"] for r in records if r["variant"] == case[3]}
            follow_up.append(dict(edge=case[0], source=f"{case[1]}-{case[2]}", variant=case[3],
                                  destination=f"{case[7]}-{case[8]}", **failed,
                                  trace=" ".join(FOLLOW_UP[s] for s in sorted(set(failed.values())))))
    report["follow_up"] = follow_up
    report["summary"]["cleared_by_phase"] = dict(results)


def gate_budget(report, log, *, require_pads=False):
    """Compare the executable's actual curve and staged checks to the public register."""
    with (ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig") as file:
        rows = {r["Location"]: r for r in csv.DictReader(file) if r["Era"] == "III"}
    require(len(rows) == 26, "native gate register changed")
    costs = []
    pads = {}
    expected = Counter({loc: 1 for loc in rows})
    expected["20-4.1"] += 1
    orders = set()
    for line in log.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("R2 padIII "):
            _, _, key, flag, level = line.split()
            require(key in rows and key not in pads, "duplicate or unknown pad return")
            pads[key] = (int(flag), int(level))
        if not line.startswith("R2 cost "):
            continue
        cost = json.loads(line.removeprefix("R2 cost "))
        loc = cost["gate"]
        require(expected[loc] > 0, "duplicate or unexpected level wall")
        expected[loc] -= 1
        ref = rows[loc]
        require(0 <= cost["slot"] < len(SLOTS) and SLOTS[cost["slot"]] == ref["Fighter"]
                and int(ref["Reference level"]) == cost["level"], "wrong level or fighter")
        require(cost["base_gap"] == max(0, cost["target_xp"] - cost["base_xp"])
                and cost["last_level_xp"] > 0, "inconsistent gate budget")
        if loc == "20-4.1":
            require(cost["opened"] == 186, "wrong 20-4 completion flag")
            orders.add(163 in cost["flags"])
        costs.append(dict(cost, id=ref["Key"], fighter=ref["Fighter"]))
    require(not any(expected.values()) and len(orders) == 2, "missing stage or 20-4 order")
    require(sum(c["opened"] == 187 for c in costs) == 5, "temporary wall count")
    if require_pads or pads:
        require(pads == {c["gate"]: (c["opened"], c["level"]) for c in costs},
                "missing or mismatched gate save")
    report["gate_reference"] = costs
    report["summary"]["gates"] = dict(stages=len(rows), cases=len(costs),
                                      checkpoint_returns=len(pads),
                                      sites=len({key.split(".")[0] for key in rows}),
                                      at_floor=sorted({c["id"] for c in costs if not c["base_gap"]}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--run", type=Path, help="log of the early and return probes")
    parser.add_argument("--gates", type=Path, help="log of the 26 native gate tests")
    args = parser.parse_args(argv)
    report, cases = inventory(args.content)
    if args.run:
        observations(report, cases, args.run)
        from . import r2_branches
        r2_branches.join(args.content, report, cases, args.run.read_text(encoding="utf-8-sig").splitlines())
    if args.gates:
        gate_budget(report, args.gates)
    base = ROOT / "checks"
    base.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=base, prefix="r2-native-"))
    if args.run:
        r2_branches.write_review(report, dest)
        with (dest / "follow-up.csv").open("w", encoding="utf8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=["edge", "source", "variant", "destination",
                                                         "early", "return", "trace"])
            writer.writeheader()
            writer.writerows(report["follow_up"])
    (dest / "routes.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    (dest / "approaches.txt").write_text("".join(" ".join(map(str, c)) + "\n" for c in cases), encoding="ascii")
    print(json.dumps(report["summary"]))
    print(dest)


if __name__ == "__main__":
    main()
