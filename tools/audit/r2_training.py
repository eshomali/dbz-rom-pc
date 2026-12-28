"""Project ordinary fights on the approach side of each mounted III level wall."""
import argparse
from collections import Counter, defaultdict, deque
import csv
import json
from pathlib import Path
import re
import tempfile

from tools.inventory.rom import require
from .r2_native import ROOT, SLOTS, DIRECTIONS, components, decode, fits, landing, samples
from .readiness_layers import Layers


def thresholds(levels):
    stock = {row["level"]: row["total_xp"] for row in levels}
    require(len(stock) == len(levels) == 151 and set(stock) == set(range(50, 201))
            and stock[50] == 0 and all(stock[n] > stock[n-1] for n in range(51, 201)),
            "invalid mounted XP table")
    xp = {n: 5*n*(n-1) for n in range(1, 61)}
    for n in range(61, 201):
        xp[n] = xp[60] + stock[n] - stock[60]
    return xp


def costs(gap, step, exp):
    require(gap >= 0 and step > 0 and exp > 0, "invalid budget")
    return {"reference_kills": (gap + exp - 1) // exp, "last_level_kills": (step + exp - 1) // exp}


def eligible(obj, enemy):
    """Return a condition tag, or None for unsuitable encounters."""
    if (obj.get("on_defeat", True) is not None or enemy.get("boss", True) is not None
            or enemy.get("exp", 0) <= 0 or obj["list"].get("list") != 1):
        return None
    cond = obj["condition"]
    if cond == {"always": True}:
        return "always"
    if len(cond) == 1:
        key, value = next(iter(cond.items()))
        if key in ("flag_set", "flag_clear") and type(value) is int and 0 < value < 512:
            return f"{key} {value}"
    return None


def requirements(condition, read_script):
    """Only conjunctions of literal switches used by the registered wall actions."""
    if set(condition) == {"flag_clear"}:
        return [-condition["flag_clear"]]
    source = read_script(condition["script"]).split("fn main() {", 1)[-1].strip()
    match = re.fullmatch(r"return int\(([^;]+)\);\s*}", source)
    require(match, "unknown wall predicate")
    required = []
    for part in match[1].split(" && "):
        test = re.fullmatch(r"(get|not)_flag\((\d+)\) != 0", part)
        require(test, "unknown wall switch")
        required.append(int(test[2]) * (1 if test[1] == "get" else -1))
    return required


def compatible(tag, required):
    if tag == "always":
        return True
    key, value = tag.split()
    return (int(value) if key == "flag_clear" else -int(value)) not in required


def landing_pad(source, edge):
    """A flight script first places the player in the air, then jumps to the ground."""
    world, area = map(int, edge["to"].split("-"))
    pos = [world, area, edge["variant"], *edge["dest"]]
    warp = "warp(" + ", ".join(map(str, pos)) + ");"
    require(source.count(warp) == source.count("warp(") == 1, "flight warp mismatch")
    jumps = re.findall(r"jump_to\(0, (\d+), (\d+), \d+\);", source.split(warp)[1])
    require(len(jumps) == 1, "ambiguous flight landing")
    return tuple(map(int, jumps[0]))


def close_wall(tiles, rect):
    x0, y0, x1, y1 = rect
    require(0 <= x0 < x1 <= 2048 and 0 <= y0 < y1 <= 2048, "invalid wall")
    for j in range(y0 // 8, (y1+7) // 8):
        for i in range(x0 // 8, (x1+7) // 8):
            tiles[256*j+i] = 0


def paths(graph, start, forbidden=()):
    seen = {start: [start]}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        for dest in sorted(graph.get(here, ())):
            if dest in seen or dest[0] in forbidden:
                continue
            seen[dest] = seen[here] + [dest]
            queue.append(dest)
    return seen


def roundtrips(graph, start, forbidden):
    back = defaultdict(set)
    for u, destinations in graph.items():
        for v in destinations:
            back[v].add(u)
    out = paths(graph, start, forbidden)
    incoming = paths(back, start, forbidden)
    return {p: (out[p], incoming[p][::-1]) for p in out.keys() & incoming.keys()}


def compare(report, log):
    """Check independently computed figures, never infer XP from staged movement."""
    from .r2_native import gate_budget
    native = {"summary": {}}
    gate_budget(native, log)
    ours = {r["location"]: r for r in report["stages"]}
    for case in native["gate_reference"]:
        row = ours[case["gate"]]
        require(all(row[key] == case[key] for key in ("id", "base_xp", "target_xp", "last_level_xp")),
                f"native XP mismatch at {row['id']}")
    report["summary"]["observed_budget_checks"] = len(native["gate_reference"])


def audit(content):
    layers = Layers(content)

    def read(path):
        return json.loads(layers.winner(path).read_bytes())

    def script(name):
        return layers.winner(f"scripts/inline/{name}.rhai").read_text(encoding="utf8")

    def catalog(folder, field):
        result = {}
        for name in layers.winners:
            if not name.startswith(folder + "/") or not name.endswith(".json"):
                continue
            obj = read(name)
            if field in obj:
                require(obj[field] not in result, "duplicate definition")
                result[obj[field]] = obj
        return result

    xp = thresholds(read("levels.json")["levels"])
    fighters = catalog("characters", "index")
    initial = [xp[60 if i == 0 else fighters[i]["new_game"]["level"]] for i in range(5)]
    initial.append((initial[2] + initial[3]) // 2)
    enemies = catalog("enemies", "type")
    with (ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig") as handle:
        gates = [r for r in csv.DictReader(handle) if r["Era"] == "III"]
    rooms = {r["key"]: r for r in read("world/areas.json")["areas"]}
    edges = read("world/graph.json")["edges"]
    require(len(gates) == len({g["Location"] for g in gates}) == 26, "gate register changed")
    sites = {g["Location"].split(".")[0] for g in gates}
    require(len(sites) == 13, "wall count changed")
    regions = {(rooms[k]["world"], rooms[k]["name"]) for k in sites}
    objects, headers, floors, labels = {}, {}, {}, {}
    for k, room in rooms.items():
        # No inferred links between variants, through other walls or across region boundaries.
        if (room["world"], room["name"]) not in regions or len(room["maps"]) != 1:
            continue
        base = f'maps/{room["maps"][0]}/'
        layout = read(base + "objects.json")
        objects[k] = next(g["objects"] for g in layout["areas"] if g["key"] == k)
        headers[k] = layout["map_triggers"]
        floors[k] = decode(read(base + "collision.json")["walk"])
        entry = (room.get("on_enter") or {}).get("script")
        if entry:
            source = script(entry)
            for call in re.findall(r"\bblock_area\(([^)]+)\)", source):
                close_wall(floors[k], tuple(map(int, call.split(","))))
        labels[k] = components(floors[k])[0]

    def node(k, x, y):
        if fits(floors[k], x, y):
            return k, labels[k][y//8*256+x//8]
        return None

    graph, flight, landings = defaultdict(set), defaultdict(list), {}
    atlas = read(f'maps/{rooms["0-50"]["maps"][0]}/objects.json')
    flyer = next(g["objects"] for g in atlas["areas"] if g["key"] == "0-50")
    placements = defaultdict(list)
    excluded = Counter()
    for k, entries in objects.items():
        for o in entries:
            if o["type"] != "enemy":
                continue
            foe = enemies[o["enemy_type"]]
            tag = eligible(o, foe)
            p = node(k, *o["pos"])
            if tag and p:
                placements[p].append(dict(index=o["list"]["index"], type=o["enemy_type"],
                                          condition=tag, exp=foe["exp"]))
            else:
                excluded["ineligible" if not tag else "off_walk_grid"] += 1
    for edge in edges:
        u, v = edge["from"], edge["to"]
        if u == "0-50" and v in floors:
            obj = flyer[edge["object_index"]]
            source = script(obj["script"])
            require(obj["condition"] == edge["condition"], "flight condition drift")
            landing_flags = []
            if edge.get("conditional") or edge["condition"] != {"always": True}:
                # Only consider the late return after both replacement scenes.
                if v != "20-1":
                    continue
                require("return get_flag(132);" in script(edge["condition"]["script"])
                        and "if get_flag(132) != 0 && not_flag(133) != 0" in source
                        and "if get_flag(148) != 0 && not_flag(149) != 0" in source
                        and source.count("if ") == 2, "late return changed")
                landing_flags = [132, 133, 149]
            landings[node(v, *landing_pad(source, edge))] = landing_flags
        if u not in floors:
            continue
        if v == "0-50" and edge.get("activation", {}).get("mode") == "button":
            r = edge["rect"]
            p = node(u, r["x"]+r["w"]//2, r["y"]+r["h"]//2)
            if p and (edge["condition"] == {"always": True} or "flag_set" in edge["condition"]):
                flight[p].append(edge["condition"])
        if (v not in floors or "push" not in edge or edge["condition"] != {"always": True}
                or rooms[u]["world"] != rooms[v]["world"] or rooms[u]["name"] != rooms[v]["name"]):
            continue
        obj = (headers[u][edge["map_trigger_index"]] if "map_trigger_index" in edge
               else objects[u][edge["object_index"]])
        require(obj["to"]["key"] == v and obj["rect"] == edge["rect"]
                and obj["condition"] == edge["condition"] and obj["push"] == edge["push"]
                and [obj["to"]["x"], obj["to"]["y"]] == edge["dest"], "exit drift")
        push = edge["push"]
        dx, dy = DIRECTIONS[push]
        sx, sy = DIRECTIONS[push if edge.get("relative") else obj["to"].get("facing") or push]
        for x, y in samples(edge["rect"], push):
            a = node(u, x, y)
            if not a or node(u, x-8*dx, y-8*dy) != a:
                continue
            bx, by = landing(edge, x, y)
            b = node(v, bx+16*sx, by+16*sy)
            if b and a != b and all(node(v, bx+d*sx, by+d*sy) == b for d in range(16)):
                graph[a].add(b)

    # A return flight must land in the same component as its take-off pad.
    pads = sorted(p for p in flight if p in landings)
    result = []
    for row in gates:
        k, index = row["Location"].split(".")
        slot, goal = SLOTS.index(row["Fighter"]), int(row["Reference level"])
        action = next(o for o in objects[k] if o["list"] == dict(list=0, index=int(index)))
        required = requirements(action["condition"], script)
        signs = [o for o in objects[k] if o.get("label") and o["params"][1:3] == [goal, slot]]
        require(len(signs) == 1 and action["type"] == "script_trigger"
                and action["activation"]["mode"] == "button", "wall/sign mismatch")
        rect = action["rect"]
        x, y = rect["x"]+rect["w"]//2, rect["y"]+rect["h"]-8
        start = node(k, x, y)
        require(start and not node(k, x, y-8), f"missing closed approach at {k}")
        gap, step = max(0, xp[goal] - initial[slot]), xp[goal] - xp[goal-1]
        trips = roundtrips(graph, start, sites - {k})
        options = defaultdict(list)

        def collect(travel, detour=None):
            cycles = [a + b[1:] for a, b in travel.values() if len(a) > 1]
            # Even the same room requires a distinct departure and reload.
            if not cycles:
                return
            cycle = min(cycles, key=lambda route: (len(route), route))
            for p, (out, back) in travel.items():
                reload_path = back + out[1:] if len(out) > 1 else cycle
                for foe in placements[p]:
                    tag = foe["condition"]
                    if not compatible(tag, required) or (detour and tag != "always"):
                        continue
                    tier = "flight" if detour else "local" if tag == "always" else "conditional"
                    bonus = (slot == 0 and goal <= 65 and p[0] in ("1-12", "1-13", "1-14")
                             and foe["type"] == 86 and foe["exp"] == 225)
                    gain = foe["exp"] + (300 if bonus else 0)
                    options[tier].append(dict(**foe, gain=gain, out=out, back=back,
                                              reload_path=reload_path, flight=detour,
                                              **costs(gap, step, gain)))

        collect(trips)
        for pad in pads:
            if pad not in trips:
                continue
            for other in pads:
                landing_flags = landings[pad] + landings[other]
                if any(-f in required for f in landing_flags):
                    continue
                if rooms[other[0]]["world"] != rooms[k]["world"] and other[0] not in sites:
                    collect(roundtrips(graph, other, sites),
                            dict(to_pad=trips[pad][0], return_from_pad=trips[pad][1],
                                 destination=other, landing_flags=landing_flags,
                                 outbound=flight[pad], inbound=flight[other]))
        for tier, values in options.items():
            values.sort(key=lambda r: (len(r["out"]), len(r["back"]), -r["gain"], r["out"], r["index"]))
        nearest = {}
        for tier, values in options.items():
            for i, value in enumerate(values):
                nearest.setdefault(tier, {}).setdefault(value["condition"], i)
        result.append(dict(id=row["Key"], location=row["Location"], fighter=SLOTS[slot], level=goal,
                           base_xp=initial[slot], target_xp=xp[goal], reference_gap=gap,
                           last_level_xp=step, wall_flags=required, nearest_index=nearest,
                           candidates=dict(options)))
    coverage = Counter()
    for row in result:
        tiers = set(row["candidates"])
        coverage.update(tiers)
        if not tiers:
            coverage["unresolved"] += 1
        if tiers == {"flight"}:
            coverage["flight_only"] += 1
    return dict(status="projection only", stages=result, excluded=excluded, summary=coverage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--gates", type=Path, help="optional native cost log")
    args = parser.parse_args(argv)
    report = audit(args.content)
    if args.gates:
        compare(report, args.gates)
    folder = ROOT / "checks"
    folder.mkdir(exist_ok=True)
    dest = Path(tempfile.mkdtemp(dir=folder, prefix="r2-training-")) / "training.json"
    dest.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print(json.dumps(report["summary"]))
    print(dest)


if __name__ == "__main__":
    main()
