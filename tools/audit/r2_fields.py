"""Bind native field records to measured room loads and travel results."""
from collections import Counter, defaultdict
import json

from tools.inventory.rom import require
from .readiness_cases import ADAPTED, ALT, PLAY, UNUSED
from .readiness_layers import Layers


def loaded_layouts(lines, layouts):
    expected = {(area,v): key for key,m in layouts.items() for area,v in m["owners"]}
    found = {}
    for line in lines:
        if not line.startswith("R2 layoutIII "):
            continue
        r = json.loads(line.removeprefix("R2 layoutIII "))
        pair = (r["area"], r["variant"])
        key = r["map"]
        require(expected.pop(pair,None) == key, "unknown, duplicate or swapped native layout")
        m = layouts[key]
        require(r["camera"] == m["camera_max"] and r["props"] == m["props"],
                "native camera or prop mismatch")
        require(len(set(r["triggers"])) == len(r["triggers"]), "duplicate native trigger")
        found[pair] = r
    require(not expected, "missing native layout loads")
    return found


def verdict(route):
    """Keep scene stops, physical control, and negative evidence separate."""
    i = route["id"]
    branch = route.get("branch")
    if "exception" in route:
        return (ALT if i == 426 else UNUSED), route["exception"]
    if branch:
        require(branch["status"] == "cleared", "unfinished route follow-up")
        if "end" in branch["case"]:
            return ALT, f"Script waypoint. Control and escape at {branch['arrival'][:3]}."
        if i == 120:
            return ADAPTED, "Trilogy landing corrected to y=88. Walkable departure."
        return PLAY, "Staged prerequisites. Observed source activation, load and escape."
    phases = [r["phase"] for r in route["observations"] if r["status"] == "cleared"]
    require(phases, "no successful physical approach")
    return PLAY, f"Door, arrival and escape verified in {', '.join(phases)}."


def integrate(active, content, lines, native):
    layers = Layers(content)
    rows = {(r["category"],r["id"]):r for r in active if r["game"] == "buu"}
    layouts = native["layouts"]
    loads = loaded_layouts(lines, layouts)
    touched = defaultdict(set)
    exits = set()
    counts = Counter()
    for route in native["routes"]:
        i, edge = route["id"], route["edge"]
        u, v = edge["from"], edge["to"]
        key = f"{u}.{i}"
        r = rows["transition",key]
        require(r["links"] == list(dict.fromkeys((u,v))) and r["source"].split()[0] == edge["kind"],
                "native transition source changed")
        status, detail = verdict(route)
        counts[status] += 1
        proof = dict(status=status, evidence=f"R2 route {i}, {u} to {v}. {detail}",
                     state="Windows field survey and staged follow-up", route=i)
        r.update(proof)
        if edge["kind"] == "exit":
            name = route["paths"][0]["source_layout"]
            objects = json.loads(layers.winner(f"maps/{name}/objects.json").read_bytes())
            area = next(a for a in objects["areas"] if a["key"] == u)
            obj = area["objects"][edge["object_index"]]
            seq = obj["list"]
            k = f"{u}.{seq['list']}.{seq['index']}"
            require(obj["type"] == "exit" and k not in exits and obj["to"]["key"] == v,
                    "duplicate or mismatched native exit")
            rows["exit",k].update(proof)
            exits.add(k)
        if status in (PLAY, ADAPTED):
            branch = route.get("branch")
            if branch:
                touched[u].add(branch["case"]["source"][2])
                touched[v].add(branch["arrival"][2])
            else:
                for obs in route["observations"]:
                    if obs["status"] == "cleared":
                        touched[u].add(obs["variant"])
                        touched[v].add(obs["area"][2])

    def record(row, entries):
        observed = [f"{u}.{v}" for u,v in entries if v in touched.get(u,())]
        row["loads"] = [loads[u,v] for u,v in entries]
        row.update(state="Native field load, before scripted entry", status=PLAY if observed else ALT,
                   evidence=f"R2 mounted {len(entries)} room/variant pairs with matching camera limits, "
                            "prop count and collision layer. " +
                            ("Travel observed for " + ", ".join(observed) + "." if observed else
                             "Load-only evidence. No independent walk claimed for this scene or alternate."))
        if all(u == "7-4" for u,v in entries):
            row.update(status=UNUSED, evidence="Isolated layout loaded. See collision proofs 262, 265 and 266.")

    for key, m in layouts.items():
        r = rows["map",key]
        require(sorted(r["links"]) == sorted(u for u,_ in m["owners"]), "layout ownership changed")
        record(r, m["owners"])
    areas = defaultdict(list)
    for u,v in sorted(loads):
        areas[u].append((u,v))
    for u, entries in areas.items():
        r = rows["area",u]
        require(r["links"][:len(entries)] == [loads[t]["map"] for t in entries],
                "area variant order changed")
        record(r, entries)
    require((len(loads),len(areas),len(layouts),len(exits),sum(counts.values())) ==
            (458,452,427,99,950), "incomplete native field coverage")
    return dict(loads=len(loads), areas=len(areas), layouts=len(layouts), exits=len(exits),
                transition_status=dict(counts), travel_areas=len(touched),
                observed_variants=sum(len(v) for v in touched.values()))
