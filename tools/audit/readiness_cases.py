"""Scope each verdict to one interaction. Imported records alone stay open."""
from collections import defaultdict
import csv
import re

from tools.inventory import events
from tools.inventory.rom import require
from .__main__ import ROOT


OPEN = "unresolved"
ADAPTED = "intentionally adapted"
PLAY = "playable"
ALT = "alternate"
UNUSED = "unused with evidence"
STATES = (PLAY, ADAPTED, ALT, UNUSED, OPEN)

# An owner is the work package in PRE_8H_REPAIR_PLAN.md. The trace runs
# against the exact source key and evidence attached to the row.
CASES = {
    "R2": {
        "area map": "Enter through each adjacent threshold. Compare the loaded variant, approach and safe return.",
        "exit transition warp": "Walk both directions. Compare arrival, facing, camera, collision and a reload.",
        "event_trigger script_trigger region trigger_unknown message_trigger message event_zone":
            "Cross each side of the rectangle with the flag clear and set. Log dispatch, facing and return.",
        "obstacle breakable hp_zone": "Interact while injured and at full health. Re-enter and compare HP and flags.",
        "gate": "Check wrong, absent and reserve leaders, reference level -1/0/+1, crossing, reload and later states.",
    },
    "R3": {
        "objective quest journal": "Compare the prerequisite and hand-in flags before, after and on a repeat visit.",
        "task action": "Observe the task, action order, first reward and duplicate attempt before and after saving.",
        "npc walking_npc conversation scene":
            "Approach this actor or caller before, during and after the quest. Capture branch, speaker and result.",
        "event event_step native inline event_prefix event_candidate area_script auxiliary conditional":
            "Break at this source ID. Record caller, operands, branch targets, party, flag writes and return.",
    },
    "R4": {
        "fighter character sprite form sprite_sheet map_sprite fight_art":
            "Capture all four directions in field, menu and after reload. Check identity, foot anchor and contact.",
    },
    "R5": {
        "enemy enemy_template enemy_class boss boss_phase":
            "Trigger this encounter normally. Record spawn, leader, action order, defeat flags, XP and retry.",
    },
    "R6": {
        "pickup item equipment skill":
            "Acquire with space and at capacity. Check effect, quantities, XP, re-entry and duplicate prevention.",
    },
    "R7": {"collectible": "Earn normally, donate, inspect and reload. Retry both orders and reject duplicate awards."},
    "R8": {"save_point": "Walk onto the pad. Save and Continue twice. Check spawn, variant, flags and destination."},
}
ACTIONS = {kind: (owner, action) for owner, entries in CASES.items()
           for kinds, action in entries.items() for kind in kinds.split()}


def register():
    with (ROOT / "docs/PRE_8H_GATES.csv").open(encoding="utf-8-sig", newline="") as src:
        records = list(csv.DictReader(src))
    result = {}
    for row in records:
        loc = row["Location"]
        if row["Era"] == "III":
            key = ("buu", loc)
        else:
            index = int(row["Key"] in ("II01", "Label2"))
            key = ("legacy2", f"{int(loc):03}.{index:03}")
        require(key not in result, "duplicate gate location")
        result[key] = row
    require(len(result) == 48, "gate register changed")
    return result


def native_index(rows):
    """Never infer VM execution from a static reference, including named calls."""
    sites = defaultdict(list)
    uncertain = {}
    for game, category, key, _, text, _ in rows:
        if game != "legacy2" or category != "event_step":
            continue
        calls = [(int(op), int(count)) for op, count in re.findall(r"\b(\d+)x(\d+)\b", text)]
        require(sum(n for _, n in calls) == int(re.search(r"calls=(\d+)", text)[1]),
                "incomplete event call references")
        unknown = []
        for op, n in calls:
            require(0 <= op < 145 and n > 0, "unknown event native index")
            sites[op].append(key)
            if op in events.UNNAMED | events.TENTATIVE | {98}:
                unknown.append(op)
        if unknown:
            uncertain[key] = unknown
    return sites, uncertain


def items(optional, story):
    index = {}

    def add(source, item, alternate=False):
        key = (source["area"], item, *source["xy"])
        require(key not in index, "ambiguous item identity")
        index[key] = (source["flag"], alternate)

    for row in optional["capsules"]["awards"]:
        if row["kind"] == "field":
            add(row, 17)
            for variant in row["alternatives"]:
                add(variant, 17, True)
    for row in optional["trophies"]["sources"]:
        if row["item"] is not None:
            add(row, row["item"])
    return index, {(r["area"], r["item"]): r for r in story["legacy2"]["balls"]}


class Cases:
    def __init__(self, original, travel, art, optional, story, prompts, custom):
        self.travel = travel
        self.art = art
        self.optional = optional
        self.steps = {r["id"]: r for g in ("legacy1", "legacy2") for r in story[g]["steps"]}
        self.topics = {r["index"]: r for r in story["legacy2"]["journal"]}
        self.prompts = {r["id"]: r for r in prompts["rows"]}
        self.quests = {r["id"]: r for r in story["legacy1"]["quests"]}
        self.scenes = {r["id"]: r for r in story["legacy1"]["scenes"]}
        self.items, self.balls = items(optional, story)
        self.gates = register()
        self.doors = {f'{e["from"]:03}.{e["gate"]["local"]:03}': e for e in travel["second"]
                      if e["mounted"] and e["gate"] and e["from"] in (55, 98, 173, 184, 317)}
        self.sites, self.uncertain = native_index(original)
        self.custom = custom
        self.callers = defaultdict(list)
        for game, category, key, _, detail, _ in original:
            if game == "legacy2" and (ref := re.search(r"event ref=([0-9a-f]+)", detail)):
                self.callers[ref[1]].append(f"{category}.{key}")
        self.variants = {r[2]: r[5] for r in original if r[0] == "buu" and r[1] == "area"}

    def classify(self, row):
        game, kind, key, previous, text, links = row
        scope = "event_zone" if game == "legacy1" and kind == "event" else kind
        require(scope in ACTIONS, "unclassified source category " + kind)
        owner, trace = ACTIONS[scope]
        result = dict(game=game, category=kind, id=key, status=OPEN, owner=owner, links=links.split(),
                      previous=previous, source=text, variant=key, state="first use / repeat / reload",
                      evidence="Static source reference. No separate runtime proof.")
        if game == "buu":
            site = key.split(".")[0]
            if site in self.variants:
                result["variant"] = self.variants[site] or site
            if kind == "form" and key in ("45", "47"):
                result["evidence"] = "Dynamic guest 45 and Hercule 47 require independent traces. " + self.art["guest"]
            elif kind == "collectible":
                result.update(status=PLAY, state="staged donation and display in both orders",
                              evidence="8G exhibit tests. Ordinary acquisition remains open.")
        elif game == "legacy2" and re.match(r"^\d{3}\.", key) and kind != "boss_phase":
            area = int(key[:3])
            info = self.travel["rooms"][area]
            result["variant"] = f"II {area} / {info['layer']} / {', '.join(info['roles']) or 'no field binding'}"
        if kind == "gate":
            case = self.gates[game, key if game == "legacy2" else key.split(".")[0] + "." + key.split(".")[-1]]
            result.update(register=case["Key"], state=f"{case['Fighter']} / {case['Reference level'] or 'label only'}")
            trace = case["Repair or test focus"] + ". " + trace
            if game == "buu":
                require("level=" + case["Reference level"] in text, "III gate mismatch")
                result.update(status=PLAY, evidence="8F staged button, collision, flag, departure and return only.")
            elif key == "067.000":
                ending = self.optional["trophies"]["ending"]
                result.update(status=ADAPTED, evidence=f"8G source guest predicate, guided drills and finale receipt "
                              f"{ending['completion']}. The original physical opening is unproven.")
            elif key in self.doors:
                edge = self.doors[key]
                fighter = ("Gohan", "Piccolo", "Vegeta", "Future Trunks", "Goku")[edge["gate"]["slot"]]
                require(edge["gate"]["level"] == int(case["Reference level"]) and case["Fighter"] == fighter,
                        "II gate mismatch")
                result.update(status=PLAY, evidence=f"8F local threshold only. {edge['id']} to {edge['to']}.")
            else:
                result["evidence"] = ("Shared location with II14. No separate handler." if case["Key"] == "Label2"
                                      else "R2 field binding. Supply --r2 with the matching Windows log to verify.")
        elif kind == "objective":
            step = self.steps[key]
            result.update(status=PLAY, variant=f"{step['location']} / {step['path']}",
                          state="after " + (step["after"] or "New Game"),
                          evidence=f"8E–8G guided interaction. Source link {step['classification']}. "
                                   f"Selected icon {self.art['goals'][key]['sheet']}.")
            result["links"].extend(step["links"])
        elif kind == "fight_art":
            rounds = self.art["fights"][key]
            result.update(rounds=rounds, state="all guided rounds",
                          evidence=" / ".join(f"round {r['stage']} sheet {r['sheet']} ({r['style']})" for r in rounds)
                          + ". Structural binding only. Visual review pending.")
        elif kind == "sprite_sheet" and game != "buu":
            uses = self.art["uses"].get(int(key), [])
            if self.art["enabled"] and not uses:
                result.update(status=ALT, state="fallback without era pack",
                              evidence="Not selected by the active objective / round icon resolver. Check other callers.")
            else:
                result["evidence"] = "Legacy baseline sheet. Check fallback warning against active pixels."
        elif kind == "sprite" and game != "buu":
            actor = int(key[6:])
            source = "ALGE" if game == "legacy1" else "ALFE"
            matches = [i for i, s in self.art["sheets"].items()
                       if s["source"]["game"] == source and s["source"]["actor"] == actor]
            result["evidence"] = f"Era sheet references {matches}. Verify drawing at the source placement."
        elif game == "legacy1":
            self.first(result)
        elif game == "legacy2":
            self.second(result)
        ref = "journal." + key if kind == "journal" else key
        if game != "buu" and ref in self.prompts and kind in ("objective", "quest", "conversation", "scene", "journal"):
            prompt = self.prompts[ref]
            result.update(status=prompt["classification"], evidence=prompt["evidence"], prompt=ref)
            result["links"].extend(prompt["links"])
            trace = prompt["trace"]
        if game == "legacy2" and kind in ("event", "event_step", "event_prefix", "event_candidate"):
            callers = self.callers.get(key.split(".")[0], [])
            result["links"].extend(callers)
            result["state"] = " / ".join(callers) or "find indirect caller and first dispatch"
        if game == "legacy1" and kind == "action" and result["owner"] == "R2":
            trace = "Check the threshold before and after the required outcome. Compare destination and return."
        if self.custom and result["status"] in (PLAY, ADAPTED) and game != "buu":
            result.update(status=OPEN, evidence="Custom assets require replay. Reference only. " + result["evidence"])
        result["trace"] = f"{game} {kind} {key}. " + trace
        result["links"] = list(dict.fromkeys(result["links"]))
        return result

    def first(self, result):
        kind, key = result["category"], result["id"]
        if kind in ("warp", "action") and key in self.travel["first"]:
            entry = self.travel["first"][key]
            result.update(owner="R2", variant=entry["layer"], state="after " + entry["after"], binding=entry)
            if entry["kind"] == "inverted":
                result.update(status=ALT, evidence="Inverted rectangle. q33.action03 uses the same fruit destination.")
            elif kind == "warp":
                result.update(status=PLAY, evidence=f"travel/first.rs zone at {entry['rect']} to {entry['to']}. "
                              "8C threshold check only. Walk the approach separately.")
            else:
                result.update(status=ADAPTED, evidence="8C guided quest " + entry["kind"] + " bound to ledger outcome.")
        elif kind in ("quest", "task", "action"):
            quest = self.quests[key.split(".")[0]]
            result.update(state="requires " + str(quest["prerequisites"]),
                          evidence="8D quest links. Check equivalent consequences independently.")
            result["links"].extend(quest["steps"])
        elif kind == "scene":
            count = self.scenes[key]["unclassified_operations"]
            result["evidence"] = f"8D scene contains {count} unclassified operations. Trace each dispatch."
        elif kind == "area":
            result.update(variant="l1_" + key[1:], evidence="Guided field. Walkability and repeat visit remain open.")
        elif kind == "boss_phase":
            result["evidence"] = "Position link only. Compare the source trigger to the guided round."

    def second(self, result):
        kind, key, text = result["category"], result["id"], result["source"]
        if kind == "area":
            info = self.travel["rooms"][int(key)]
            result.update(variant=info["layer"] or "flight", state=f"roots {info['roots']}, Journal {info['receipts']}",
                          evidence=" / ".join(info["roles"]) or "No mounted guided field for this source area.")
        elif kind == "map":
            if text == "no area reference":
                result.update(status=ALT, state="secondary scene after training",
                              evidence="The historical scan read only primary slots. "
                                       "Use --r2 to match each second slot and check both loaded maps.")
            else:
                ids = [int(n) for n in re.findall(r"\d+", text)]
                result["variant"] = ", ".join(f"{i} {self.travel['rooms'][i]['layer'] or 'flight'}" for i in ids)
                result["evidence"] = "Layout table reference. Verify scrolling, masking, alpha and return."
        elif kind == "native":
            op = int(key)
            result["links"].extend(self.sites.get(op, []))
            result["evidence"] = "Static event-step callers only. Also inspect inline and conditional uses."
            if op in events.UNNAMED | events.TENTATIVE | {98}:
                result["evidence"] = "Unconfirmed native semantics. Capture arguments, return and side effects."
        elif kind == "event_step":
            result["links"].append(key.split(".")[0])
            if key in self.uncertain:
                result["evidence"] = f"Unconfirmed native calls {self.uncertain[key]}. Trace each branch."
        elif kind == "journal":
            topic = self.topics[int(key)]
            result.update(state=f"{topic['condition_a']} / {topic['condition_b']}",
                          evidence=f"8D {topic['topic']} linkage only. Verify original conditions and outcome.")
            result["links"].extend(topic["links"])
        elif kind == "boss_phase":
            if key == "297.0":
                result.update(status=ADAPTED, evidence="8E skips the automatic transit. Next two rounds take place in 298.")
            elif result["links"]:
                result.update(status=ADAPTED, evidence="8E source activation linked to a guided round. Verify AI and effects.")
        elif kind == "pickup":
            area = int(key[:3])
            item, x, y = map(int, re.search(r"item=(\d+) xy=(\d+),(\d+)", text).groups())
            if (area, item, x, y) in self.items:
                flag, alt = self.items[area, item, x, y]
                result.update(owner="R7", status=ALT if alt else ADAPTED, state=f"Journal receipt {flag}",
                              evidence="8G shared flag without award callback." if alt else
                              "8G Journal field and receipt. Continuous physical approach remains open.")
                result["links"].append(f"optional.{flag}")
            elif (area, item) in self.balls:
                ball = self.balls[area, item]
                result.update(status=ADAPTED, state=f"hunt / flag {ball['flag']}",
                              evidence="8D guided hunt. Verify the ordinary route and return.")
                result["links"].append(ball["id"])
        elif kind in ("npc", "walking_npc"):
            area = int(key[:3])
            xy = list(map(int, re.search(r"xy=(\d+),(\d+)", text).groups()))
            receipts = [flag for flag, stop in self.travel["journal"].items()
                        if not stop["adapted"] and stop["area"] == area and stop["xy"] == xy]
            if receipts:
                result["evidence"] = "8G matching Journal position. Verify actor identity and original dialogue."
                result["links"].extend(f"optional.{flag}" for flag in receipts)
