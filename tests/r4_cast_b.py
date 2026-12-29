"""Second pass over outstanding campaign cast motions on sheet 228 and later."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if __package__:
    sys.path.insert(0, str(ROOT/"tests"))
import r4_branches as runner
from r4_native_cast import cold_proof
from r4_script_variants import prefix
from tools.audit import third
from tools.inventory.rom import require

CHECKS = ROOT / "checks"
SLOTS = CHECKS / "r4close/stable"
PILOTS = CHECKS / "r4next/cast"
BASE = ROOT / "userdata/content/base"
DEFAULT = CHECKS / "r4finish/cast_b"
MOTIONS = CHECKS / "r4next/review/motions.json"


def targets(data):
    return {(r["sheet"], r["raw"]) for r in data["rows"]
            if r["group"] == "Cast" and r["status"] == "open" and r["sheet"] >= 228}


def pilot(folder, name, frames, expected):
    """Replay only the known travel controls from the same starting slot."""
    for trace in sorted(folder.glob(name+"-*/trial/buttons.txt")):
        if runner.digest(trace.parent/"start.sav") != runner.digest(SLOTS/"run023/start.sav"):
            continue
        text = trace.read_text(encoding="ascii").strip()
        if sum(n for _, n in runner.commands(text)) < frames:
            continue
        text = prefix(text, frames)
        if hashlib.sha256(text.encode("ascii")).hexdigest() == expected:
            return text + ","
    raise ValueError(f"Missing original run023 controls for {name} up to {frames}")


def plans(folder):
    # Deliberately leave gaps between presses. A held direction does not
    # increment the vampire's escape counter twice.
    return {
        "run010": [(664, "escape", "N186," + "L,R,"*5 + "N8,R2,N,B2,N90")],
        "run011": [(3207, "shinobi_melee", "N42,U2,A2,N64"),
                   (3443, "shinobi_block", "L,N2,A2,N72")],
        "run017": [(3184, "soldier", "R8,U94,N2,B40,N120")],
        "run020": [(4740, "colossus", "l,N2,"*3 + "N2,R2,N2,B65,N100")],
        # Switch at the 20-1 pad and interrupt the rolling opponent in 20-2.
        # Holding up without the timed punches loses the remaining health.
        "postgame/run020": [(0, "burning",
            "N140,U2,N4,A3,N40,D2,N6,A2,N65,R2,N6,R2,N6,R2,N6,A2,N90,"
            "U19,L15,U5,L11,U6,L27,U49,L38,U11,L5,U5,L5,U5,L5,U33,L5,U47,N40,"
            "U4,R5,U113,RU25,U9,RU23,U8,R5,U5,R5,U6,R5,U3," + "A,N2,"*8 +
            "A,U140,R5,U103,R16,U45,N44,l,N,l,N,U42,R37,U2,N2,B3,N123")],
        "run023": [
            (0, "war_machine", pilot(folder, "mech", 2100,
                "8e1c9c0abf6b9a621f546393fe334628b6bd1ff48a5495cb7180c23ab7dbabae") + "D16,N620"),
            (0, "bio_mech", pilot(folder, "cave", 1547,
                "bed2f87343f51cf2a2e2d7fa6227bbd3ae3af9c69189b3d31233c711d14e1cad") + "D20,N520"),
            (0, "shadow", pilot(folder, "shogun", 4820,
                "e1e87fe50204c2ac138e9d314cce5d7419e0d9e684fffe4fa0b28e697954c2ee") + "U2,N2,r500"),
        ],
        "run001": [(44155, "mini_yakon", "N735,L2,N2,l,N2,l,N2,B3,N92")],
    }


def routes(folder, output, binary):
    samples, runs = {}, []
    for name, test in plans(folder).items():
        branches = [dict(at=t, label=label, steps=[list(s) for s in runner.commands(keys)])
                    for t, label, keys in test]
        src, dest = SLOTS/Path(name).name, runner.private(output/"paired"/name)
        if not (dest/"proof.json").exists():
            runner.run(src, branches, dest, binary=binary, stop=max(1, branches[-1]["at"]))
        plan = json.loads((dest/"plan.json").read_bytes())
        require(branches == plan["branches"] and not ({"battle", "special"} & plan.keys()),
                "Unexpected controller branch or mode")
        verified = cold_proof(src, dest, runner.digest(binary), runner.digest(runner.INVENTORY), samples)
        runs.append(verified["path"])
    return samples, runs


def nodes(tree):
    if isinstance(tree, dict):
        yield tree
        for value in tree.values():
            yield from nodes(value)
    elif isinstance(tree, list):
        for value in tree:
            yield from nodes(value)


def links(tree):
    return [d["raw"] for d in nodes(tree) if d.get("unit") == "state"]


def names(tree):
    return [d["name"] for d in nodes(tree) if "name" in d]


def closure(start, load):
    states, pending = {}, [start]
    while pending:
        key = pending.pop()
        if key not in states:
            row = load(key)
            require(row["state"] == key, "AI state index mismatch")
            states[key] = row
            pending.extend(links(row))
    return states


SWORDS = {(228, 98): 21, (229, 99): 41, (235, 106): 63}
SWORD_NODES = set("""
    ApplyDamage Chance FacePlayer GotoState Idle IfAttack IfAxisAligned IfCooldownOver
    IfPlayerInMeleeRange IfPlayerWithin IfPlayerWithin2 KnockbackSlide LungeStep MarkTime
    MeleeAttack PopState PushState RunMotionController Selector SelfMessage11 Sequence
    StunHold SubState Succeed VolleyballLaunch VolleyballRestore VolleyballTransform Wait
""".split())


def sword(rows, graph, count):
    return (len(rows) == count and all([step["op"] for step in obj["behaviour"]] == ["stand"]
                                       for _, obj in rows)
            and {n for tree in graph.values() for n in names(tree)} == SWORD_NODES)


def shield(graph):
    # Sheet 248 is active on the protected side. Verify all reachable paths
    # until the very first graphics change, including hits on transition ticks.
    changes = {
        0x1ef: ("RaiseShield", 0x1e0),
        0x1f0: ("ShieldBreak", 0x153),
    }
    safe = {0x2e1, 0x1df, 0x1ed, 0x1ee, *range(0x1e6, 0x1ec)}
    for key in safe:
        main = graph[key]["tree"]
        aux = graph[key]["aux"]
        if set(links(main)) - safe - changes.keys():
            return False
        if set(names(main)) - {
            "GotoState", "IfPlayerWithin2", "RunMotionController", "StandStill", "FacePlayer",
            "Selector", "Sequence", "IfPlayerWithin", "IfPlayerFarther", "Chance", "SubState",
            "Succeed", "StepTowardPlayer", "ChasePlayer", "StepAwayFromPlayer", "AlignWithPlayer",
            "SoldierThrow", "IfCounterEq", "LowerShield",
        }:
            return False
        if key == 0x2e1:
            if names(aux) != ["Idle"]:
                return False
        elif key == 0x1ed:
            if names(aux) != ["Sequence", "IfAttack", "IncCounter", "GotoState"] or links(aux) != [0x1e6]:
                return False
        elif key in (0x1df, 0x1e9, 0x1ea):
            # hit_node evaluates the whole sequence. The temporary GotoState
            # is superseded by the last GotoState in the nested SubState.
            if names(aux) != ["Sequence", "GotoState", "SubState"] or links(aux)[-1:] != [0x1ed]:
                return False
        elif names(aux) != ["SubState"] or links(aux) != [0x1ed]:
            return False
    for key, (op, dest) in changes.items():
        row = graph[key]
        if (names(row["tree"]) != ["Sequence", op, "GotoState"] or
                links(row["tree"]) != [dest] or names(row["aux"]) != ["Idle"]):
            return False
    # Only the dedicated LowerShield transition may lead back to 248.
    for key, row in graph.items():
        if key not in safe and set(links(row)) & (safe - {0x1ee}):
            return False
    return True


def uub(scripts, placements):
    if len(placements) != 1:
        return False
    room, obj = placements[0]
    if (room != "7-6" or obj["condition"].get("never") is not True or
            obj["list"] != {"list": 1, "index": 10}):
        return False
    both = scripts["s311"] + "\n" + scripts["s312"]
    if ("spawn_actor(273," not in scripts["s311"] or "node: 48, jump: 312" not in scripts["s311"]
            or "spawn_map_object(" in both or "become_map_object(" in both):
        return False
    calls = re.findall(r"\b(\w+)\(\s*273\s*,\s*([^;\n]+)\);", both)
    permitted = {"spawn_actor", "face", "face_actor", "set_pos", "emote", "emote_wait",
                 "glide_to", "walk_to", "walk_to_speed", "screen_flash"}
    animated = {(op, value) for op, value in calls if op not in permitted}
    return animated == {
        ("play_anim", "9"), ("play_anim", "16"), ("play_anim", "0"), ("play_anim", "12"),
        ("set_anim", "4 + rand(3)"), ("set_anim", "9"), ("set_anim", "4"),
        ("set_pose", "4, 0"), ("set_pose", "4, 1"),
    }


def selectors(base):
    layouts = {m["id"]: m for m in third.read(base, "maps/index.json")["maps"]}
    placements = defaultdict(list)
    for area in third.read(base, "world/areas.json")["areas"]:
        for obj in third.objects(base, area, layouts):
            if obj["type"] == "enemy":
                placements[obj["enemy_type"]].append((area["key"], obj))
    scripts = {name: code for name, _, code in third.scripts(base)}
    enemies = dict(third.catalog(base, "enemies", "type"))
    reasons = {}

    def graph(ty):
        return closure(enemies[ty]["ai_state"], lambda k: third.read(base, f"ai/state_{k:03x}.json"))

    def only(sheet, ty, allowed=()):
        pattern = re.compile(r"\b(?:spawn_actor|set_anim|play_anim|set_pose|play_anim_frames|"
                             r"move_to|walk_to|walk_to_speed|glide_to)\(\s*" + str(sheet+9) + r"\s*,")
        return (enemies[ty]["gfx_ids"] == [sheet+9]
                and all(o["sprite_index"] == sheet+9 for _, o in placements[ty])
                and all(not pattern.search(code) for name, code in scripts.items() if name not in allowed))

    for (sheet, ty), count in SWORDS.items():
        if only(sheet, ty) and sword(placements[ty], graph(ty), count):
            reasons[sheet, 2] = (f"Type {ty} has {count} stand-only placements. LungeStep holds raw 5 "
                                 "while moving. Neither AI, reaction nor scene selects walk.")
    if (only(248, 125) and len(placements[125]) == 14 and enemies[125]["ai_state"] == 0x2e1
            and shield(graph(125))):
        reasons[248, 10] = ("The protected sheet routes hits to 0x1ED, which counts melee and returns to "
                            "0x1E6 without recoil. RaiseShield and ShieldBreak switch to 169 or 247 "
                            "before the damage reactions can select hurt.")
    if only(264, 132, ("s311", "s312")) and uub(scripts, placements[132]):
        for raw in (3, 4, 8, 14):
            reasons[264, raw] = ("Campaign only. The 7-6 AI slot is disabled. s311 creates scene actor 273 "
                                 f"and jumps to s312. Neither script selects raw {raw} for that actor.")
    return reasons


def classify(keys, samples, excluded):
    rows = []
    for key in sorted(keys):
        if key in samples:
            r = samples[key]["sample"]
            require(r["pixels"] > 0 and r["file"], "Missing rendered evidence")
            status, reason = "visible", f"Repeated {r['label']} at tick {r['tick']} in {samples[key]['path']}"
        elif key in excluded:
            status, reason = "excluded", excluded[key]
        else:
            status, reason = "open", "No confirmed visible sample or selector exclusion"
        rows.append(dict(sheet=key[0], raw=key[1], status=status, reason=reason))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT)
    ap.add_argument("--exe", type=Path, default=CHECKS/"r4next/actions5.exe")
    ap.add_argument("--pilots", type=Path, default=PILOTS)
    args = ap.parse_args()
    out = runner.private(args.out)
    data = json.loads(MOTIONS.read_bytes())
    require(data["inventory"] == runner.digest(runner.INVENTORY), "Different discovery inventory")
    samples, runs = routes(runner.private(args.pilots), out, args.exe)
    report = dict(rows=classify(targets(data), samples, selectors(BASE)), runs=runs)
    (out/"report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print([(r["sheet"], r["raw"], r["status"]) for r in report["rows"]])


if __name__ == "__main__":
    main()
