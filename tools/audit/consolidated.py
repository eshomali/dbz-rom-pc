"""Join the private R1–R8 inventories. Never infer a playthrough from a source record."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import tempfile

from tools.inventory.rom import Invalid, read_image, require
from . import readiness, readiness_rewards, route, r5_sources, r6_items, r7_first, r7_second

ROOT = Path(__file__).resolve().parents[2]
COUNTS = dict(R2=3756, R3=6255, R4=789, R5=2845, R6=645, R7=70, R8=43)
GUIDES = dict(R2="R2", R3="R3", R4="R4_INVENTORY", R5="R5_SOURCES",
              R6="R6_ITEMS", R7="R7", R8="R8_PADS")


def index(rows, *fields):
    out = {}
    for row in rows:
        key = tuple(row[k] for k in fields)
        require(key not in out, f"Duplicate {fields} key {key}")
        out[key] = row
    return out


def compare(current, field):
    a, b = [index(r["active"], "game", "category", "id") for r in (current, field)]
    require(a.keys() == b.keys() and all(r["owner"] == b[k]["owner"] for k, r in a.items()),
            "Field report covers a different source register")
    require(Counter(r["owner"] for r in a.values()) == COUNTS, "Review changed register")
    # The on-disk JSON uses strings for numeric sheet and route keys.
    require(not current["edits"] and not field["edits"] and current["art"]["enabled"] and
            all(json.loads(json.dumps(current[k])) == field[k] for k in ("layers", "art", "travel", "optional")),
            "Run both inventories on the same unmodified installation")
    return a, b


def gates(rows, entries):
    expected = index(entries, "Key")
    actual = index((r for r in rows if r["category"] == "gate"), "register")
    require(expected.keys() == actual.keys() and
            Counter(r["game"] for r in actual.values()) == {"legacy2": 22, "buu": 26}, "Gate keys changed")
    for key, r in actual.items():
        entry = expected[key]
        if r["game"] == "legacy2":
            visits = r["first_visits"]
            if key == ("Label2",):
                # A second label on one threshold must not count as a new crossing.
                paired = actual["II14",]
                require(r["id"] == "250.001" and paired["id"] == "250.000"
                        and visits == {"shared_with": "II14"}, "Wrong shared sign in 250")
                visits = paired["first_visits"]
            require(entry["Era"] == "II" and int(entry["Location"]) == int(r["id"].split(".")[0])
                    and all(visits.get(path) for path in ("Full", "Main")),
                    f"Missing first visit at {key}")
        else:
            place, _, stage = r["id"].split(".")
            require(r["game"] == "buu" and entry["Era"] == "III"
                    and entry["Location"] == f"{place}.{stage}", f"Wrong wall at {key}")
        require(entry["Result"] and (ROOT / "docs" / entry["Evidence link"].split("#")[0]).is_file(),
                f"Missing review at {key}")
    return {r["register"]: expected[k]["Result"] for k, r in actual.items()}


def pads(log, rows):
    locations = Counter(tuple(map(int, row)) for row in re.findall(
        r"^R8 pad (\d+) (\d+) (\d+) ([01])$", log, re.M))
    expected = Counter((99, i, 1, 1) for i in range(1, 103))
    expected.update([(7, 1, 2, 1), (6, 20, 1, 0), (18, 9, 1, 0)])
    for game, kind, label in rows:
        if game == "buu" and kind == "save_point":
            world, area = map(int, label.split(".")[0].split("-"))
            expected[world, area, 1, 1] += 1
    require("test result: ok. 1 passed" in log and locations == expected and len(expected) == 148,
            "Incomplete save-point evidence")
    return len(expected)


def museum(data, observer):
    require(observer == data["observer"] and set(data["runs"]) == {"museum", "cafe", "z", "flight", "vegeta"}
            and all(v["observer"] == observer for v in data["runs"].values()), "Mixed museum observers")
    require(set(data["pickups"]) == set(data["donations"]) == set(map(str, range(43, 83))),
            "Missing or extra exhibits")
    for item, pickup in data["pickups"].items():
        require(0 < pickup["frame"] < data["donations"][item], f"Donation before pickup {item}")
    for partner in ("flight", "vegeta"):
        require({15, 17} <= {r["raw"] for r in data["flights"][partner] if r["pixels"] > 0},
                "Missing visible flight")


def story_questions(current, story):
    questions = index(current["story"]["rows"], "kind", "id")
    answers = {(kind, name): row for kind, group in story["review"].items() for name, row in group.items()}
    require(len(questions) == 91 and questions.keys() == answers.keys()
            and all(r["scope"] and r["question"] for r in answers.values()), "Incomplete story review")
    return story["review"]


def campaign(folder, proof):
    branches = "0 1 2 8 9 10 11 12 13 14 17 19 999".split()
    require(proof.keys() == set(branches), "Missing campaign branch")
    rounds = {}
    for n in branches:
        part = proof[n]
        slot = (folder / f"{n}.sav").read_bytes()
        require(hashlib.sha256(slot).hexdigest() == part["save"], f"Release save mismatch at {n}")
        for phase, row in part["rounds"].items():
            require(phase not in rounds and row["in"][0] <= row["out"][0], f"Invalid phase {phase}")
            rounds[phase] = row["kind"]
    require(set(rounds) == set(map(str, range(56))) and
            sum(len(r["losses"]) for r in proof.values()) == 21 and
            sum(r["titles"] for r in proof.values()) == 22, "Review campaign recoveries")
    path = Path("saves/legacy-one/slot1.sav")
    slot = (folder / "return.sav").read_bytes()
    require(slot == (folder / "observer/return" / path).read_bytes(), "Return save mismatch")
    progress = json.loads(slot)["progress"]
    require("iii.credits" in progress["events"] and len(progress["quests"]) == 166 and
            set(progress["quests"].values()) == {"complete"} and
            len({r for r in progress["rewards"] if r.startswith("optional.")}) == 52,
            "Missing campaign or postgame progress")
    return Counter(rounds.values())


def patrols(sites, combat):
    live = index(sites, "game", "source", "slot")
    matches = {}
    for i in (1, 2):
        for row in combat[f"legacy{i}"]["placements"]:
            if row["role"] != "field":
                continue
            key = (i, row["room"], row["slot"])
            visit = live.pop(key, None)
            require(visit and visit["source_class"] == row["cls"] and visit["source_at"] == row["at"]
                    and visit["condition"] == row["when"] and (visit.get("probe") or visit.get("replay")),
                    f"Missing or mismatched patrol {key}")
            matches[key] = "patrol replay" if visit.get("replay") else "patrol probe"
    require(not live, "Unknown placement evidence")
    return matches


def report(current, field, story, art, exhibits, log, sources, sites, bosses):
    active, measured = compare(current, field)
    readiness.require_earned(field["fields"])
    observer = field["fields"]["earned"]["observer"]
    require(field["summary"]["tournament"] and not field["fields"]["earned"]["pending"]
            and any(r.get("recovery") and r.get("register") == "III01" for r in measured.values())
            and story["handoffs"]["replay"] == field["fields"]["earned"]["root"]
            and story["native"]["frames"] == field["fields"]["earned"]["frames"]
            and story["native"]["carry_verified"] and story["native"]["observer"] == observer,
            "Missing tournament, carry or matching observer")
    with (ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig", newline="") as handle:
        results = gates(measured.values(), csv.DictReader(handle))
    review = story_questions(current, story)
    count = pads(log, active)
    museum(exhibits, observer)
    visits = patrols(sites, sources["combat"])
    require(len(visits) == 836, "Review patrol census")
    rows = evidence(active, measured, results, story, art, current, sources, exhibits, visits, bosses)
    summary = dict(total=len(rows), scopes=dict(Counter(r["scope"] for r in rows.values())),
                   gates=len(results), questions=sum(map(len, review.values())), save_locations=count)
    return dict(summary=summary, review=review, gates=results, handoffs=story["handoffs"],
                rows=[rows[k] for k in sorted(rows)])


def evidence(active, measured, results, story, art, current, sources, exhibits, visits, bosses):
    rows = {}

    def add(key, scope, detail, guide=None):
        require(key in active and key not in rows and detail, f"Extra, repeated or empty evidence at {key}")
        r = active[key]
        guide = guide or GUIDES[r["owner"]]
        rows[key] = dict(game=key[0], category=key[1], id=key[2], owner=r["owner"],
                         initial=r["status"], scope=scope, evidence=detail, guide=guide + ".md")

    for key, r in measured.items():
        if r["owner"] != "R2":
            continue
        require(r["status"] in ("playable", "alternate", "unused with evidence", "intentionally adapted"),
                f"Pending field {key}")
        if r["category"] == "gate":
            add(key, "gate", results[r["register"]], "PRE_8H_REPAIR_PLAN")
        else:
            add(key, "field / " + r["status"], r["evidence"])

    for goal, branches in story["timeline"]["observed"].items():
        require(set(branches) == {"full", "direct"}, f"Missing route at {goal}")
        detail = " / ".join(f"{b['branch']} {b['order']}" for b in branches.values())
        add(("legacy1" if goal.startswith("i.") else "legacy2", "objective", goal), "guided", detail)
    first = story["first"]
    for group, kind in [("quests", "quest"), ("conversations", "conversation"), ("scenes", "scene")]:
        for row in first[group]:
            add(("legacy1", kind, row["id"]), "source", f"first.{group}", "R3_I")
    for q in first["quests"]:
        for kind in ("action", "task"):
            for row in q[kind + "s"]:
                key = ("legacy1", kind, row["id"])
                if kind == "action" and row["kind"] in ("add_warp", "warp", "edit_collision"):
                    require(key in rows and rows[key]["owner"] == "R2", f"Missing field action {key}")
                else:
                    add(key, "source", row["kind"], "R3_I")
    for row in first["actors"]:
        if not row["enemy"]:
            add(("legacy1", "npc", row["id"]), "source", "first.actors", "R3_I")
    for row in story["journal"]["topics"]:
        require(row["verified"] and sorted(row["observed"]) == ["direct", "full"] and row["objectives"]
                and all(("legacy2", "objective", key) in rows for key in row["objectives"]),
                f"Unconfirmed journal adaptation {row['id']}")
        add(("legacy2", "journal", f"{row['index']:02}"), "story adaptation",
            " / ".join(row["objectives"]), "R3_II")
    events = story["events"]
    for area in events["areas"]:
        room = f"{area['index']:03}"
        for slot in area["scripts"]:
            add(("legacy2", "area_script", f"{room}.{int(slot):02x}"), "source", "area script", "R3_EVENTS")
        for obj in area["objects"]:
            if obj["kind"] not in ("enemy", "pickup"):
                add(("legacy2", obj["kind"], f"{room}.{obj['index']:03}"), "source",
                    obj.get("role", obj["kind"]), "R3_EVENTS")
    for row in events["operations"]:
        add(("legacy2", "native", f"{row['native']:03}"), "source", "operation", "R3_EVENTS")
    for row in events["lists"]:
        if row["group"] != "death":  # additional R3 roots outside the original inventory
            kind = {"known": "event", "additional": "event_prefix", "unlabelled": "event_candidate"}[row["group"]]
            add(("legacy2", kind, f"{row['base']:06x}"), "source", row["group"], "R3_EVENTS")
    for row in events["excluded"]:
        kind = "event" if row["historical"] == "accepted" else "event_candidate"
        add(("legacy2", kind, f"{row['base']:06x}"), "excluded data", row["owner"], "R3_EVENTS")
    for key in active:
        if key[:2] == ("legacy2", "event_step"):
            parent = rows["legacy2", "event", key[2].split(".")[0]]
            add(key, parent["scope"], "parent " + parent["evidence"], "R3_EVENTS")

    for mode, markers in (("installed", 117), ("fallback", 115)):
        expected = dict(body=166, marker=markers, opponent=64)
        cover = art["summary"]["coverage"][mode]
        require(not cover["missing"] and cover["confirmed"] == expected
                and art["pixels"]["summary"]["room_matches"][mode] == expected,
                f"Missing {mode} route or rendered room matches")
    require(art["era"] == current["art"]["totals"], "Different mounted artwork")
    for row in art["register"]["rows"]:
        shared = row["shared_gameplay_cels"]
        require(set(shared) <= set(row["sheets"]), "Gameplay cel on unrelated sheet")
        scope = "shared cel" if shared else "art reference"
        if row["category"] == "fight_art":
            scope = "guided opponent"
        add((row["game"], row["category"], row["id"]), scope, row["evidence"])

    for game, data in sources["combat"].items():
        for number, row in data["definitions"].items():
            i = str(number)
            kind, key = {"legacy1": ("enemy_template", f"template{int(i):02}"),
                         "legacy2": ("enemy_class", f"{int(i):03}"), "buu": ("enemy_class", i)}[game]
            detail = f"{row['placements']} placements"
            add((game, kind, key), "source", detail)
            if game == "buu" and row["boss"]:
                n = bosses.get(int(i), 0)
                add((game, "boss", i), "campaign" if n else "source", f"{n} windows, {detail}")
        for r in data["placements"]:
            room, slot = r["room"], r["slot"]
            if game == "legacy1":
                key = f"a{room:02}.actor{slot:03}"
            elif game == "legacy2":
                key = f"{room:03}.{slot:03}"
                if r["role"] in ("round", "transit"):
                    add((game, "boss_phase", f"{room}.{slot}"), "source", r["role"])
            else:
                key = f"{room}.{slot[0]}.{slot[1]}"
            scope = "source"
            if game != "buu" and r["role"] == "field":
                scope = visits[int(game[-1]), room, slot]
            add((game, "enemy", key), scope, f"{r['role']}, class {r['cls']}")
        for r in data.get("boss_tasks", []):
            add((game, "boss_phase", r["key"]), "source", r["kind"])

    for r in sources["first"]["field"]:
        add(("legacy1", "pickup", f"a{r['room']:02}.pickup{r['index']:03}"),
            "pickup probe", f"item {r['item']}", "R7_FIRST")
    for i, family in r7_first.FAMILY.items():
        add(("legacy1", "item", f"item{i:03}"), "source", family, "R7_FIRST")
    second = sources["second"]["inventory"]
    for r in second["definitions"]:
        add(("legacy2", "item", f"{r['item']:02}"), "source", r["role"], "R7_SECOND")
    for r in second["pickups"]:
        scope = sources["claimed"].get((r["area"], r["slot"]), "source")
        detail = r["role"] if scope == "source" else f"{r['role']} optional.{r['flag']}"
        add(("legacy2", "pickup", f"{r['area']:03}.{r['slot']:03}"), scope, detail, "R7_SECOND")
    for r in sources["items"]["items"]:
        kind = ("item", "equipment")[r["category"]]
        add(("buu", kind, str(r["item"])), "source", r["availability"])
    for item, donor in exhibits["donations"].items():
        frame = exhibits["pickups"][item]["frame"]
        add(("buu", "collectible", item), "earned", f"pickup {frame}, donation {donor}", "R7_NATIVE")
    require(all(("buu", "boss", str(i)) in rows for i in bosses), "Unknown campaign boss")

    # Native scripts are still mounted. The register does not assume the
    # controller visited every fork in each script or used every skill.
    native = {"npc": 339, "quest": 40, "event": 522, "inline": 774, "skill": 23, "pickup": 13}
    require(Counter(k[1] for k in active if k[0] == "buu" and k[1] in native) == native,
            "Review revised native records")
    for key in active:
        if key[0] == "buu" and key[1] in native:
            guide = "R6_ITEMS" if key[1] in ("skill", "pickup") else "R3_NATIVE"
            add(key, "source", active[key]["source"], guide)
        if key[:2] == ("buu", "save_point"):
            add(key, "save probe", "two layouts" if key[2].startswith("7-1.") else "single layout")

    require(rows.keys() == active.keys(), f"Unmatched records {len(active.keys()-rows.keys())}")
    for name in {r["guide"] for r in rows.values()}:
        require((ROOT / "docs" / name).is_file(), f"Missing guide {name}")
    return rows


def collect(paths, content):
    one, two, three = (read_image(path)[2] for path in paths)
    routes = route.read_routes()
    return dict(combat=dict(legacy1=r5_sources.legacy_one(one, content / "legacy-one", routes["legacy1"]),
                            legacy2=r5_sources.legacy_two(two, content, routes["legacy2"]),
                            buu=r5_sources.buu(content / "base")),
                first=r7_first.audit(one, content), second=r7_second.audit(two, content),
                items=r6_items.audit(content / "base", three))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs=3)
    for option in ("fields", "story", "art", "museum", "pads", "sites", "campaign",
                   "forage", "contacts", "collection"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    checks = ROOT / "checks"
    content = ROOT / "userdata/content"
    try:
        files = dict(fields=args.fields, story=args.story, art=args.art, museum=args.museum, pads=args.pads,
                     sites=args.sites, campaign=args.campaign / "proof.json", **readiness_rewards.paths(args))
        require(checks.resolve() == checks and all(f.resolve().is_relative_to(checks) for f in files.values()),
                "Keep reports inside private checks")
        inputs = {k: p.read_bytes() for k, p in files.items()}
        current = readiness.reconcile(args.images, content)
        sources = collect(args.images, content)
        sources["claimed"] = readiness_rewards.check(inputs, sources, content)
        result = report(current, *(json.loads(inputs[k]) for k in ("fields", "story", "art", "museum")),
                        inputs["pads"].decode("utf8").replace("\r\n", "\n"), sources,
                        json.loads(inputs["sites"]), campaign(args.campaign, json.loads(inputs["campaign"])))
        result["sha256"] = {k: hashlib.sha256(data).hexdigest() for k, data in inputs.items()}
        dest = Path(tempfile.mkdtemp(dir=checks, prefix="consolidated-"))
        (dest / "review.json").write_text(json.dumps(result, indent=2), encoding="utf8")
        with (dest / "rows.csv").open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(result["rows"][0]))
            writer.writeheader()
            writer.writerows(result["rows"])
        print(json.dumps(result["summary"], sort_keys=True))
        print("Private review", dest.name)
    except (Invalid, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
