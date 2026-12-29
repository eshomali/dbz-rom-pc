"""Join private source observations to the installed actor and quest inventories."""
from collections import defaultdict
import hashlib
import json

from tools.inventory.rom import require


def _first(cold, cast, first):
    runs = cold["runs"]
    require(set(runs) == {"north-first", "east-first", "river", "reminder"}, "missing cold input route")
    require(sum(r["frames"] for r in runs.values()) == 53114 and
            len({(m["group"], m["entry"]) for r in runs.values() for m in r["messages"]}) == 62,
            "incomplete speaker playback")
    for name, order in (("north-first", [11, 13, 15]), ("east-first", [13, 11, 15])):
        rows = [m for m in runs[name]["messages"] if m["group"] == 66 and m["entry"] in order]
        require([m["entry"] for m in rows] == order and all(m["speaker"] == 89 for m in rows),
                "wrong source delivery order or speaker")
    actors = defaultdict(dict)
    for row in first["actors"]:
        actors[row["room"]][row["id"]] = row
    require(len(cast["runs"]) == 327 and len(cast["hostility"]) == 12, "missing cast checks")
    seen, cases = defaultdict(set), set()
    for run in cast["runs"]:
        area, flags = run["area"], run["enabled"]
        members = actors[area]
        key = (area, tuple(flags))
        require(key not in cases and run["returned_via"] != area, "duplicate or missing re-entry")
        cases.add(key)
        active = {a["id"] for a in run["active"]}
        missing = set(run["hidden"])
        require(len(active) == len(run["active"]) and not active & missing
                and active | missing == members.keys(), "partial cast list")
        for name, a in members.items():
            if a["quest"]:
                complete = int(a["quest"][1:]) in flags
                require((name in active) == (complete == (a["visibility"] == "after")), "wrong quest visibility")
            seen[name].add(name in active)
    require(len(seen) == 283 and sum(len(v) == 2 for v in seen.values()) == 16, "missing Legacy I toggles")
    return dict(cold=cold["summary"], cast=cast["summary"])


def _second(cast, events):
    require(len(cast["runs"]) == 1024, "missing Legacy II trials")
    want = {}
    for area in events["areas"]:
        for obj in area["objects"]:
            if obj["kind"] == "pickup":
                continue
            value = obj["condition"].get("constant")
            want[area["index"], obj["kind"], obj["index"]] = {value} if value is not None else {True, False}
    visible = defaultdict(set)
    pool = defaultdict(set)
    for key in want:
        pool[key[0]].add(key[1:])
    active_count = 0
    for run in cast["runs"]:
        area = run["area"]
        keys = {tuple(v) for v in run["active"]}
        require(0 <= area < 327 and len(keys) == len(run["active"]) and keys <= pool[area], "unknown placement")
        active_count += len(keys)
        for kind, n in pool[area]:
            visible[area, kind, n].add((kind, n) in keys)
    expected = {(a["index"], v, v+1) for a in events["areas"] if len(a["layouts"]) == 2 for v in (0, 1)}
    require(len(want) == 1903 and visible == want and active_count == 5490, "wrong ALFE cast presence")
    variants = cast["variants"]
    require(len(variants) == 18 and sum(v["exits"] for v in variants) == 38
            and {(v["area"], v["flag68"], v["selected"]) for v in variants} == expected,
            "wrong automatic layout")
    return cast["summary"]


def join(folder, first, second, one, events):
    from . import r3_source_ii
    evidence, hashes, cores = {}, {}, set()
    for stem, image in [("source_one", first), ("source_cast_one", first), ("source_scenes_one", first),
                        ("source_cast_two", second),
                        ("cold", second), ("staged", second)]:
        raw = (folder / (stem + ".json")).read_bytes()
        data = json.loads(raw)
        require(data.get("image", data.get("source")) == hashlib.sha1(image.data, usedforsecurity=False).hexdigest(),
                f"wrong source image at {stem}")
        cores.add(data["core"])
        hashes[stem] = hashlib.sha256(raw).hexdigest()
        evidence[stem] = data
    require(len(cores) == 1 and len(next(iter(cores))) == 64, "different mGBA core builds")
    i = _first(evidence["source_one"], evidence["source_cast_one"], one)
    scenes = evidence["source_scenes_one"]
    runs = scenes["runs"]
    active = set(one["source_search"]["quest_scenes"]) | set(one["source_search"]["zone_scenes"])
    require(scenes["staged"] is True and scenes["summary"]["repeated"] == 18
            and set(map(int, runs)) == active - {0, 2} and active == set(range(22)) - {1, 13},
            "incomplete staged scenes")
    for k, row in runs.items():
        require(int(k) == row["scene"] and row["operations"] == one["scenes"][int(k)]["operations"]
                and row["frames"] > 0 and row["camera"], "wrong original scene")
    require(sum(r["frames"] for r in runs.values()) == 39466
            and sum(len(r["messages"]) for r in runs.values()) == 60, "missing scene playback")
    i["staged_scenes"] = scenes["summary"]
    actors = _second(evidence["source_cast_two"], events)
    ii = r3_source_ii.audit(second, evidence["cold"], evidence["staged"])
    return dict(core=cores.pop(), reports=hashes, first=i, second=ii, second_cast=actors)
