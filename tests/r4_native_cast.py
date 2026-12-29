"""Private III controller branches and source evidence for non-roster motion selectors."""
import argparse
from collections import defaultdict
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if __package__:
    sys.path.insert(0, str(ROOT/"tests"))
from tools.audit import third
from tools.inventory.rom import require


def digest(p):
    with p.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def private(path):
    root = (ROOT / "checks").resolve()
    p = path.resolve()
    require(p != root and p.is_relative_to(root), "Keep proof files under checks")
    return p


def visits(source, output):
    """Index first controlled frames at near, medium and far distance by room and enemy type."""
    for stream in sorted(private(source).glob("run*/trace.jsonl")):
        directory = stream.parent
        proof = json.loads((directory/"verified.json").read_bytes())
        require(proof["verified"] and digest(stream) == proof["trace"], "Check route trace")
        rooms, encounters = {}, {}
        with stream.open("rb") as trace:
            for tick, line in enumerate(trace, 1):
                if (b'"busy":false,"running":false' not in line or b'"menu":null' not in line
                        or b'"fade":"Normal"' not in line or b'"player":[' not in line):
                    continue
                raw = line.split(b'"area":[', 1)[1].split(b']', 1)[0]
                if raw not in rooms:
                    rooms[raw] = tick
                if b'"enemies":[[' not in line or tick % 4:
                    continue
                player = line.split(b'"player":[', 1)[1].split(b']', 1)[0].split(b',')
                x, y, hp = map(int, player[:3])
                if hp <= 0:
                    continue
                block = line.split(b'"enemies":[[', 1)[1].split(b']]', 1)[0]
                for actor in block.split(b'],['):
                    _, ty, ex, ey, ehp = map(int, actor.split(b','))
                    if ehp <= 0:
                        continue
                    distance = max(abs(ex-x), abs(ey-y))
                    band = 0 if distance <= 22 else 1 if distance <= 56 else 2 if distance <= 96 else 3
                    key = raw, ty, band
                    if key not in encounters:
                        encounters[key] = [tick, x, y, hp, ex, ey, ehp]
        require(tick == proof["frames"], "Truncated encounter trace")
        out = private(output / f"{directory.name}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        data = dict(trace=proof["trace"], rooms={name.decode(): f for name, f in rooms.items()},
                    encounters=[[name.decode(), ty, band, *v] for (name, ty, band), v in encounters.items()])
        out.write_text(json.dumps(data), encoding="utf8")


def inventory(data):
    """Return only the outstanding, non-form motions at the start of the pass."""
    for key, cast in data["native"]["sheets"].items():
        sheet = data["sheets"][key]
        if cast["forms"]:
            continue
        seen = data["pixels"]["samples"].get(sheet["image"], {})
        for name, track in sheet["animations"].items():
            if name not in seen:
                yield int(key), name, track, cast


def plans(data, index):
    # Include shielded bodies and the split boss even if only a swapped sheet is absent.
    targets = {k for k, _, _, _ in inventory(data)}
    targets.update((77, 167, 248, 291))
    rooms = defaultdict(set)
    for k in targets:
        for p in data["native"]["sheets"][str(k)]["placements"]:
            if p["kind"] == "enemy":
                rooms[p["enemy_class"]].add(p["room"])
    trials = defaultdict(list)
    for path in sorted(private(index).glob("run*.json")):
        for room, ty, distance, at, x, y, hp, ex, ey, _ in json.loads(path.read_bytes())["encounters"]:
            if distance > 2 or "-".join(room.split(",")[:2]) not in rooms[ty]:
                continue
            facing = (16 if ex > x else 32) if abs(ex-x) > abs(ey-y) else (128 if ey > y else 64)
            trials[ty, distance].append((at, -hp, path.stem, facing))
    result = defaultdict(list)
    for (ty, dist), visits_at_range in sorted(trials.items()):
        at, _, run, face = min(visits_at_range)
        branches = {"wait": [[0, 600]], "block": [[face, 2], [256, 400]]}
        if dist == 0:
            branches["combo"] = [[face, 2], [0, 2]] + [[1, 3], [0, 4]]*20 + [[0, 40]]
        else:
            branches["shot"] = [[face, 2], [0, 2], [2, 64], [0, 100]]
        for label, steps in branches.items():
            result[run].append(dict(at=at, label=f"type{ty}_band{dist}_{label}", steps=steps))
    for run in result:
        result[run].sort(key=lambda x: x["at"])
    return result


def execute(source, out, data, binary, capture):
    import r4_branches
    all_plans = plans(data, out/"index")
    for run, actions in sorted(all_plans.items(), key=lambda row: row[1][-1]["at"]):
        dest = private(out/"results"/run)
        if (dest/"proof.json").exists():
            require(json.loads((dest/"plan.json").read_bytes())["branches"] == actions, "Plan drift")
            continue
        r4_branches.run(source/run, actions, dest, binary=binary, inventory=capture,
                        stop=max(1, actions[-1]["at"]))


def flight():
    """Take four flights from three earned positions toward live 0-50 patrols."""
    # The controllers hold A for one frame out of four during the launch cutscene.
    launch = "U2,N3,A2,N60," + "A,N3,"*33
    west = "N130,U156,R179," + launch + "A,N3,"
    village = "N130,L54,D23," + launch
    cave = "N130,U8,R32," + launch
    return {
        "run003": {"drone": west + "RB52,R26,RU31,U14,LU4,U17,LU,U3,LU,U5,LU,U,LU,U11,LU,U,LU,U,"
                                   "LU,U7,LU2,U2,LU,U6,LU2,U2,LU2,U5,LU,U,LU5,U,LU,U,LU2,U2,LU,U,LU3,RA24"},
        "run012": {"lantern": village + "LB10,L42,LU32,U15,RU2,U116,RU,U90,RU,U69,RU,U48,RU,U39,"
                                         "RU,U35,RU,U20,RU,U16,RU,U16,RU2,U14,LB12"},
        "run023": {"pod": cave + "LUB10,LU6,U59,RU,U45,RU,U34,RU,U31,RU,U24,RU2,U33,RU2,U18,"
                                 "RU,U,RU,U7,RU,U,RU,U4,RU,U2,RB2",
                   "crystal": cave + "RB10,R74,RU32,U27,LU,U92,LU,U39,LU,U24,LU2,U20,N40"},
    }


def fly(source, out, binary, capture):
    import r4_branches
    require(binary, "Use --special-exe with the Mode 7 observer")
    for run, clips in flight().items():
        actions = [dict(at=0, label=name, steps=list(r4_branches.commands(keys))) for name, keys in clips.items()]
        r4_branches.run(source/run, actions, private(out/"special"/run), binary=binary,
                        inventory=capture, stop=1, special=True)


def bosses(source, out, binary, capture):
    """Interrupt sustained combos at successive health thresholds to let the AI act."""
    import r4_branches
    # Each tick is a prefix length in the specified original controller trace.
    for run, points in (
        ("run001", (43652, 44155, 44355, 44495, 44578)),  # Yakon
        ("run002", (82768, 82986, 83061, 83109)),         # Dabura
        ("run019", (12356, 12436, 12521, 12581)),         # Super Buu
        ("run013", (302504, 302540, 302580, 302620)),     # Janemba
    ):
        branches = []
        for at in points:
            for label, text in (("pause", "N1850"), ("guard", "r1850"),
                                ("retreat", "D22,L29,N1200"), ("release", "U2,N2,B27,N900")):
                branches.append(dict(at=at, label=f"boss_{at}_{label}",
                                     steps=list(r4_branches.commands(text))))
        r4_branches.run(source/run, branches, private(out/"bosses"/run),
                        binary=binary, inventory=capture, stop=points[-1])


def encounters(source, out, binary, capture):
    """Allow alternate AI states to continue, strike, or take a second hit."""
    import r4_branches
    for run, points in (
        ("run010", ((664, "R"), (696, "R"))),  # Pilaf Castle vampires
        ("run000", ((10196, "D"),)),  # next tournament matchup
        ("run020", ((4252, "R"), (4744, "R"), (4768, "R"))),
        ("run019", ((2128, "U"),)),
        ("run011", ((968, "L"), (1508, "L"), (13924, "R"))),
        ("run013", ((27688, "R"), (28668, "R"), (29508, "L"), (32788, "R"))),
    ):
        branches = []
        for at, f in points:
            for label, text in (("rest", "N1500"), ("block", "r600"),
                                ("poke", f"{f}2,N2,A2,N200"), ("rush", f"{f}21,N2,A2,N140"),
                                ("range", f"{f}2,N3,B2,N240"), ("return", f"{f}4,N60,A2,N170")):
                branches.append(dict(at=at, label=f"alternate_{at}_{label}",
                                     steps=list(r4_branches.commands(text))))
        r4_branches.run(source/run, branches, private(out/"encounters"/run),
                        binary=binary, inventory=capture, stop=points[-1][0])


# Definitions outside generic room, script, form and enemy-type loading. These
# use the runtime's graphics IDs, minus SPRITE_BASE (9) for the atlas index.
ALTERNATES = {
    125: "enemy::swap_gfx 0x85 <-> 0x86",
    141: "enemy portal effect 0x96",
    143: "content::resolve_enemy_gfx type 0x37 -> 0x98",
    148: "shots::GHOST_SPRITE for Kamikaze skill 13",
    163: "nodes::RaiseShield 0x56 -> 0xAC",
    166: "nodes::RaiseShield 0xB0 -> 0xAF",
    169: "nodes::RaiseShield 0x101 -> 0xB2",
    222: "enemy::swap_gfx 0xE6 <-> 0xE7",
    267: "enemy::swap_gfx 0x112 <-> 0x114",
    281: "view::VOLLEYBALL_SPRITE on enemies with volleyball set",
}


def auxiliary_nodes(base, starts):
    """Follow typed state references, including the separate on-hit and reaction trees."""
    visited, pending, names = set(), list(starts), set()
    while pending:
        state = pending.pop()
        if state in visited:
            continue
        visited.add(state)
        data = third.read(base, f"ai/state_{state:03x}.json")
        require(data["state"] == state, "Enemy state index drift")
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if "name" in node:
                    names.add(node["name"])
                if node.get("unit") == "state":
                    pending.append(node["raw"])
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return names


def selected_by(base):
    """Build separate gameplay and database domains, plus positive script selectors."""
    types, db, selectors, field = (defaultdict(list) for _ in range(4))
    for index, info in enumerate(third.read(base, "ui/menu/scouter.json")["db"]):
        db[info["def"]-9].append([info["stats"], index])
    for ty, enemy in third.catalog(base, "enemies", "type"):
        for gfx in enemy.get("gfx_ids", []):
            types[gfx-9].append([ty, enemy["ai_state"]])
        for info in enemy.get("database", []):
            require([ty, info["index"]] in db[info["gfx_id"]-9], "Scouter catalog disagrees with enemy")
    nodes = defaultdict(set)
    for node in third.read(base, "ai/index.json")["node_types"]:
        for ty in node["enemy_types"]:
            nodes[ty].add(node["name"])
    # Some opponents block only on hit. The top-level node index misses that
    # branch (for example the Lich), so also traverse the actual state graphs.
    for k in (159, 200, 202, 204, 206, 228, 229, 235):
        for ty, initial in types[k]:
            nodes[ty].update(auxiliary_nodes(base, [initial]))
    require("Block" in nodes[65], "Lost the auxiliary Lich block")
    for event, _, code in third.scripts(base):
        for call in re.finditer(r"\b(play_anim_frames|set_pose|play_anim|set_anim|walk_to_speed|walk_to|"
                                r"move_to|glide_to|jump_to|hit_flash)\((\d+)(?:,\s*([^\n;]+))?", code):
            op, tag, arg = call.groups()
            target = int(tag)-9
            value = arg.split(",")[0].rstrip(")") if arg and op in (
                "set_pose", "play_anim", "play_anim_frames", "set_anim") else ""
            item = [event, op, value]
            if item not in selectors[target]:
                selectors[target].append(item)
    layouts = {m["id"]: m for m in third.read(base, "maps/index.json")["maps"]}
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            if obj["type"] == "npc":
                field[obj["sprite_index"]-9].append(
                    [area["key"], [step["op"] for step in obj["behaviour"]]])
            elif obj.get("enemy_type") == 141:
                field[obj["sprite_index"]-9].append(
                    [area["key"], [step["rom"]["fn"] for step in obj["behaviour"]]])
    return types, db, selectors, field, nodes


def cold_proof(source, folder, binary, checksum, samples):
    """Reject mutated plans, fixtures, observations, screenshots and unpaired runs."""
    import r4_branches
    folder = private(folder)
    result = json.loads((folder/"proof.json").read_bytes())
    require(result["schema"] == 1 and result["repeated"] is True and result["inventory"] == checksum
            and result["observer"] == binary, f"Different or incomplete proof in {folder}")
    slot, buttons = source/"start.sav", source/"buttons.txt"
    require(result["buttons"] == digest(buttons) and result["slot"] == digest(slot)
            and result["slot"] == digest(folder/"start.sav") == digest(folder/"repeat/start.sav"),
            f"Changed earned slot or buttons in {folder}")
    verified = json.loads((source/"verified.json").read_bytes())
    require(verified["verified"] and verified["buttons"] == result["buttons"], "Unverified controller run")
    for name, key in (("plan.json", "plan"), ("pixels.jsonl", "samples"), ("results.jsonl", "results")):
        require(digest(folder/name) == result[key] == digest(folder/"repeat"/name), f"Changed {name} in {folder}")
    plan = json.loads((folder/"plan.json").read_bytes())
    total = result["base"]
    remain = total
    expected = []
    for key, length in r4_branches.commands(buttons.read_text(encoding="ascii").strip()):
        expected.append([key, min(remain, length)])
        remain -= expected[-1][1]
        if not remain:
            break
    require(not remain and total > 0 and expected == plan["base"], "Plan diverges from recorded input")
    labels = r4_branches.validate(plan["branches"], total)
    observed = list(map(json.loads, (folder/"results.jsonl").read_bytes().splitlines()))
    require(labels == {r["label"] for r in observed} and len(labels) == len(observed)
            and len(labels)-1 == result["branches"], "Incomplete input replay")
    endpoints = {"base": total}
    starts = {"base": 0}
    for branch in plan["branches"]:
        starts[branch["label"]] = branch["at"]
        endpoints[branch["label"]] = branch["at"] + sum(n for _, n in branch["steps"])
    require(all(r["tick"] == endpoints[r["label"]] for r in observed), "Incomplete branch")
    rows = list(map(json.loads, (folder/"pixels.jsonl").read_bytes().splitlines()))
    require(result["records"] == len(rows), "Missing observed pixels")
    path = folder.relative_to(ROOT).as_posix()
    for row in rows:
        key = row["sheet"], row["raw"]
        label = row["label"]
        require(row["pixels"] > 0 and starts[label] < row["tick"] <= endpoints[label],
                "Invalid draw observation")
        if row["file"]:
            image = private(folder/row["file"])
            require(image.is_relative_to(folder) and digest(image) == digest(private(folder/"repeat"/row["file"])),
                    "Missing or divergent action image")
            samples.setdefault(key, dict(path=path, sample=row))
    return dict(path=path, frames=result["frames"], branches=result["branches"], records=len(rows), observer=binary,
                plan=result["plan"], pixels=result["samples"], slot=result["slot"], buttons=result["buttons"])


def rerun(source, recorded, out, binary, capture):
    """Replay a private pilot's controller plan from its original earned slot."""
    import r4_branches
    recorded = private(recorded)
    src = private(source/recorded.name)
    require(src.parent == private(source), "Invalid fixture path")
    cold_proof(src, recorded, digest(binary), digest(capture), {})
    plan = json.loads((recorded/"plan.json").read_bytes())
    target = private(out/"rerun"/recorded.parent.name/recorded.name)
    r4_branches.run(src, plan["branches"], target, binary=binary,
                    stop=sum(n for _, n in plan["base"]), inventory=capture,
                    special=plan.get("special", False))
    for filename in ("pixels.jsonl", "results.jsonl"):
        require(digest(target/filename) == digest(recorded/filename), f"Changed {filename}")


def isolated_template(base):
    """The zombie is a disabled table entry in a room outside the III map graph."""
    layouts = {m["id"]: m for m in third.read(base, "maps/index.json")["maps"]}
    area = next(a for a in third.read(base, "world/areas.json")["areas"] if a["key"] == "0-99")
    if area["on_enter"] or area["on_leave"]:
        return False
    if any("0-99" in (e["from"], e["to"]) for e in third.read(base, "world/graph.json")["edges"]):
        return False
    literal = re.compile(r"\b(?:warp(?:_fade)?\(\s*0,\s*99\b|spawn_actor\(\s*306\b|spawn_map_object\(\s*31\b)")
    if any(literal.search(code) for _, _, code in third.scripts(base)):
        return False
    return any(o.get("enemy_type") == 149 and o["sprite_index"] == 306
               and o["list"] == {"list": 1, "index": 31} and o["condition"].get("never") is True
               for o in third.objects(base, area, layouts))


def classify(k, raw, track, actor, sheet, sample, context, indirect, isolated=False):
    types, db, selectors, field, nodes = context
    ai = {ty: sorted(nodes[ty]) for ty, _ in types[k]}
    refs = dict(placements=len(actor["placements"]), rooms=sorted({p["room"] for p in actor["placements"]}),
                scripts=sorted({s["script"] for s in actor["scripts"]}), types=types[k],
                database=db[k], indirect=k in indirect, swap=ALTERNATES.get(k),
                commands=selectors[k], field=field[k], nodes=ai)
    if sample:
        return "route", "Visible on both controller replays", dict(**refs, **sample)
    frames = {f["frame"] for track_steps in track["directions"].values() for f in track_steps}
    if frames and frames <= set(sheet["blanks"]):
        return "hidden", "Every direction references only transparent cels", dict(**refs, cels=sorted(frames))
    if not any(refs.values()):
        return "unbound", "No III form, room, script, enemy, database or alternate graphics binding", refs
    if k == 281:
        if raw != 1:
            return "not_selected", "Volleyball forces the first step of raw 1, facing 3", refs
        return "pending", "Volleyball needs a player special against a visible opponent", refs
    if k in (92, 137, 180, 245) and not (types[k] or actor["placements"] or actor["scripts"] or k in indirect):
        if k == 92:
            reason = "Scouter entry 88. No room, script or form supplies its NPC graphic"
        elif k == 137:
            reason = "Scouter entry. Type 51 uses sheet 140, with separate part and hand definitions"
        else:
            reason = "Scouter entry. resolve_enemy_gfx uses graphics 173 for this unplaced type"
        if raw != 1:
            # menu/scouter.rs::Info::set_sprite resets the animation to raw 1
            # even when the walk timer is selected.
            return "not_selected", reason + ". The database shows raw 1 only", refs
        return "not_selected", (reason + ". Scout::new requires the exact field sprite "
                                "before Info can add the corresponding database bit"), refs
    if k in (4, 5, 6, 66):
        return "not_selected", "s456 faces the cast and flashes hit actors without selecting this pose", refs
    if k in (51, 52, 53, 54, 82):
        return "not_selected", "s101 commands ID 9 for the victim. The attacker has a different tag", refs
    if k in (28, 39, 60, 68, 71, 130, 184, 185, 214, 249, 253, 295) and raw > 2:
        return "not_selected", "Field NPC behaviour selects idle/walk only. No matching scene pose for this tag", refs
    if k in (223, 237) and raw == 2:
        return "not_selected", ("s438 uses ID 12 on a stationary priest" if k == 223 else
                                "s024 glides the gunman without walking and selects ID 17"), refs
    if k in (1, 2, 218, 244):
        patrols = {fn for _, steps in field[k] for fn in steps}
        if (raw == 2 and patrols and patrols <= {"0x0800A26F", "0x08039F09", "0x0803A053"}
                and set(ai) == {141} and set(ai[141]) == {"Selector", "RunMotionController",
                                                          "IfPlayerOnTop", "TriggerSelf"}):
            return "not_selected", ("Flight uses stand, altitude movement or ring projection. "
                                    "These fieldpatrol steps do not enter the walk animation"), refs
        return "pending", "Flight projection in 0-50 needs separate Mode 7 pixel evidence", refs
    if (raw == 8 and k in (200, 202, 204, 206, 228, 229, 235) and ai and
            all(entries and "Block" not in entries for entries in ai.values()) and
            all(op == "walk_to" for _, op, _ in selectors[k])):
        return "not_selected", ("No Block node for any type using this sheet. "
                                "The knockback guard pose requires an active block"), refs
    if k == 297:
        if (isolated and refs["rooms"] == ["0-99"] and refs["placements"] == 1
                and not (actor["scripts"] or selectors[k] or k in indirect) and set(ai) == {149}):
            return "not_selected", ("Type 149 is disabled in isolated room 0-99. No campaign transition, "
                                    "spawn of slot 31 or AI summon supplies this graphic for a scan"), refs
        return "pending", "Only the 0-99 spawn template. No verified zombie encounter", refs
    return "pending", "No repeated visible input sample for this action", refs


def audit(data, base, source, out, capture, binary, extra, special=None):
    samples, evidence = {}, []
    checksum, observer = digest(capture), digest(binary)
    folders = (out/"results", out/"explore", out/"extra", out/"follow", out/"town", out/"encounters",
               out/"bosses", out/"special", out/"hits", out/"hunts", out/"bats", *extra)
    for directory in folders:
        if directory == out/"special" and not special:
            continue
        exe = digest(special) if directory == out/"special" else observer
        for item in sorted(private(directory).glob("run*/proof.json")):
            src = private(source/item.parent.name)
            evidence.append(cold_proof(src, item.parent, exe, checksum, samples))
    context = selected_by(base)
    isolated = isolated_template(base)
    indirect = {k for script in data["native"]["resolved_scripts"] for k in script["sheets"]}
    motions, counts = [], defaultdict(int)
    for k, name, track, actor in inventory(data):
        raw = track["raw_index"]
        status, reason, refs = classify(k, raw, track, actor, data["sheets"][str(k)],
                                         samples.get((k, raw)), context, indirect, isolated)
        motions.append(dict(sheet=k, action=name, raw=raw, status=status, reason=reason, evidence=refs))
        counts[status] += 1
    require(len(motions) == len({(m["sheet"], m["raw"]) for m in motions}) == 426,
            "Unexpected III non-form inventory")
    return dict(schema=1, inventory=checksum, observer=observer, counts=dict(counts),
                runs=evidence, motions=motions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("index", "run", "flight", "bosses", "encounters", "rerun", "audit"))
    parser.add_argument("--source", type=Path, default=ROOT/"checks/r4close/stable")
    parser.add_argument("--out", type=Path, default=ROOT/"checks/r4next/cast")
    parser.add_argument("--inventory", type=Path, default=ROOT/"checks/r4/inventory/shots.json")
    parser.add_argument("--exe", type=Path, default=ROOT/"checks/r4next/actions.exe")
    parser.add_argument("--base", type=Path, default=ROOT/"userdata/content/base")
    parser.add_argument("--also", type=Path, action="append", default=[])
    parser.add_argument("--special-exe", type=Path)
    parser.add_argument("--recorded", type=Path, help="Private controller proof directory to repeat")
    args = parser.parse_args()
    if args.action == "index":
        visits(args.source, args.out/"index")
    elif args.action == "run":
        execute(args.source, args.out, json.loads(args.inventory.read_bytes()), args.exe, args.inventory)
    elif args.action == "flight":
        fly(args.source, args.out, args.special_exe, args.inventory)
    elif args.action == "bosses":
        bosses(args.source, args.out, args.exe, args.inventory)
    elif args.action == "encounters":
        encounters(args.source, args.out, args.exe, args.inventory)
    elif args.action == "rerun":
        require(args.recorded is not None, "Use --recorded with the private controller folder")
        rerun(args.source, args.recorded, args.out, args.exe, args.inventory)
    else:
        result = audit(json.loads(args.inventory.read_bytes()), args.base, args.source, args.out,
                       args.inventory, args.exe, args.also, args.special_exe)
        private(args.out/"proof.json").write_text(json.dumps(result, indent=2), encoding="utf8")
        print(result["counts"], "replays", len(result["runs"]))
