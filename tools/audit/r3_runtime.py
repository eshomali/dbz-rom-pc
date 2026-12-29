"""Join private source observations to the installed actor and quest inventories."""
from collections import Counter, defaultdict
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


def _quests(delivery, quests):
    trials = delivery["runs"]
    payments = Counter((name.split()[0], rows[-1]["xp"]) for name, rows in trials.items() if rows)
    require(len(trials) == 86 and sum(map(len, trials.values())) == 629 and payments == {
        ("bridge", 0): 10, ("bridge", 350): 6, ("escort", 900): 10, ("carried", 900): 52,
        ("lab", 1500): 2, ("combat", 504900): 6,
    }, "incomplete delivery branches or wrong awards")
    orders = [v["order"] for v in quests["deliveries"]]
    require(orders == [[29, 28, 27, 31], [31, 27, 28, 29]]
            and quests["summary"]["gate_y"] == [[728, 759], [728, 759]]
            and quests["defeat"]["progress"][-1]["xp"] == 503900
            and quests["defeat"]["repeat"] == 0, "wrong gate or defeat outcome")
    return dict(deliveries=len(trials), checkpoints=sum(map(len, trials.values())), orders=orders)


def _optional(optional):
    runs = optional["runs"]
    require(optional["staged"] is True and set(runs) == {"egg", "14-15", "15-14", "lesson"},
            "incomplete optional cases")
    for name, expected in {
        "egg": [(62, 0, 0), (62, 6, 0), (62, 8, 350), (62, 10, 350)],
        "14-15": [(79, 0, 500), (79, 10, 500), (63, 0, 1000), (63, 7, 1000)],
        "15-14": [(63, 0, 500), (63, 7, 500), (79, 0, 1000), (79, 10, 1000)],
    }.items():
        trace = [(r["messages"][0]["group"], r["messages"][0]["entry"], r["changes"][-1][3])
                 for r in runs[name]]
        require(trace == expected, f"incorrect optional conversation or payout for {name}")
    lesson = runs["lesson"]["dialogue"]["messages"][0]
    require((lesson["room"], lesson["group"], lesson["entry"]) == (6, 78, 28)
            and optional["summary"]["skill_slots"] == [0, 2, 0], "missing flight lesson")
    return optional["summary"]


def _carry(report):
    rows = report["rows"]
    require(report["mode"] == "single-staged-landing" and len(rows) == 23
            and rows[-1]["frame"] - rows[0]["frame"] == report["controller_frames"] == 9136
            and all(a["frame"] < b["frame"] for a, b in zip(rows, rows[1:])), "incomplete carry run")
    for row in rows:
        require(row["hp"] == 85 and row["leader"] == 0, "changed carrier or health")
    require(rows[0]["area"] == 252 and rows[0]["flags"] == [0, 1, 113], "wrong starting cargo")
    for i in range(3):
        carried = sorted([0, 1, 113, 114 + i, *range(117, 117 + i)])
        installed = sorted([0, 1, 113, *range(117, 118 + i)] + ([93] if i == 2 else []))
        leg = rows[1 + i * 8:9 + i * 8]
        require([r["area"] for r in leg] == [252, 246, 246, 253, 253, 253] + ([246, 252] if i < 2 else [])
                and all(r["flags"] == carried and r["control"] == 0 for r in leg[:4])
                and all(r["flags"] == installed for r in leg[4:]) and leg[5]["control"] == 1,
                f"wrong cargo state on leg {i + 1}")
    return report["controller_frames"]


def _controls(controls, extra):
    rows = controls["scenes"]
    outcomes = {s["room"]: (s["area"], s["changes"][-1][1][2]) for s in rows if s["changes"]}
    require(len(rows) == 11 and outcomes == {
        1: (19, 0), 10: (10, 0), 12: (176, 0), 54: (54, 0), 65: (65, 0), 126: (126, 0),
        215: (215, 0), 256: (258, 0), 263: (263, 1), 266: (17, 3), 295: (293, 0),
    }, "incorrect scripted leader or destination")
    forms = controls["forms"]
    require(len(forms) == 9 and {(r["slot"], r["initial"], r["samples"][-1][1]) for r in forms} == {
        (0, 2, 5), (0, 5, 5), (1, 6, 7), (1, 7, 7), (2, 8, 11), (2, 11, 11), (3, 18, 18),
        (4, 19, 20), (4, 20, 20),
    }, "incorrect form coverage")
    duel = controls["duel"]
    require(duel["full_hp"] == 125 and duel["area"] == 19 and duel["flags"] == [0, 1, 9, 10]
            and controls["effects"]["flags"] == [0, 1, 124, 125, 126]
            and extra["beam"]["duration"] == 140 and extra["parts"]["after_break"] == [0, 1, 113]
            and extra["transformation"]["final_form"] == 8, "incorrect staged outcome")
    return dict(scenes=len(rows), forms=len(forms), fight_frames=duel["fight_frames"])


def join(folder, first, second, one, events):
    from . import r3_source_ii
    evidence, hashes, cores = {}, {}, set()
    for stem, image in [("source_one", first), ("source_cast_one", first), ("source_scenes_one", first),
                        ("source_delivery_one", first), ("source_quests_one", first), ("source_optional_one", first),
                        ("source_cast_two", second), ("extra", second), ("carry", second), ("controls", second),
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
    i["quests"] = _quests(evidence["source_delivery_one"], evidence["source_quests_one"])
    i["optional"] = _optional(evidence["source_optional_one"])
    return dict(core=cores.pop(), reports=hashes, first=i, second=ii, second_cast=actors,
                carry_frames=_carry(evidence["carry"]), controls=_controls(evidence["controls"], evidence["extra"]))
