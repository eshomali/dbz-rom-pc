"""Join III trigger identities to isolated dispatch and cross-room evidence."""
from collections import Counter, defaultdict
from functools import lru_cache
import json
import re

from tools.inventory.rom import require
from . import third
from .readiness_cases import ALT, OPEN, PLAY, UNUSED
from .readiness_layers import Layers

CLASSES = {"script_trigger": 271, "event_trigger": 166, "message_trigger": 16,
           "region": 2, "trigger_unknown": 1}
CALLERS = {"script_trigger", "event_trigger", "message_trigger"}
FACINGS = {"down": 0, "up": 1, "left": 2, "right": 3}


def inputs(a):
    mode = a["mode"]
    if mode == "button":
        require(a["button"] == "A", "unknown action")
        return 1, FACINGS[a["facing"]] if a.get("facing") else 0, 0
    if mode == "touch_altitude":
        return 0, 0, (a["z_min"] + a["z_max"]) // 2
    if mode == "unknown":
        by_fn = {"0x08007791": (0, 0, 32), "0x080071A7": (64, 1, 0), "0x0802266F": (1, 0, 0)}
        require(a["fn"] in by_fn, "unrecognized activation function")
        return by_fn[a["fn"]]
    require(mode in ("touch", "touch_once"), "unrecognized activation")
    return 0, 0, 32


def callback(o):
    if o["type"] == "message_trigger":
        require(o["message"]["id"] == 23, "unexpected field label")
        return "label:23:" + str(o["message"]["value"])
    return o["script" if o["type"] == "script_trigger" else "event"]


def records(lines, tag, fields):
    result = {}
    for line in lines:
        if line.startswith(tag):
            row = json.loads(line[len(tag):])
            key = tuple(row[f] for f in fields)
            require(key not in result, f"duplicate {tag}receipt {key}")
            result[key] = row
    return result


def dispatch(obj, probe):
    r = obj["rect"]
    x, y = r["x"], r["y"]
    xx, yy = x+r["w"], y+r["h"]
    a = obj["activation"]
    key, face, z = inputs(a)
    require(probe["callback"] == callback(obj) and probe["rect"] == [x, y, xx, yy]
            and (probe["key"], probe["dir"], probe["altitude"]) == (key, face, z),
            "dispatcher input or callback mismatch")
    condition = obj["condition"]
    require(probe.get("constructed", False) == condition.get("never", False),
            "script creation and ordinary spawn confused")
    if "flag_set" in condition or "flag_clear" in condition:
        bit = condition.get("flag_set", 0) - condition.get("flag_clear", 0)
        require(probe.get("flags") == [bit] and probe.get("negative_flags") == [-bit],
                "incorrect story switch")
    if "negative_flags" in probe:
        require(probe.get("absent") is True, "trigger appeared in negative case")
    if not condition.get("always"):
        require(probe.get("absent") is True and "negative_flags" in probe, "missing negative case")
    if probe["id"] == "2-47.0.0":
        require(probe.get("negative_supplies") == [40], "missing ownership check")
    supply = {"8-44.0.1": 37, "8-47.0.2": 37, "8-65.0.1": 37, "14-2.0.1": 39}.get(probe["id"])
    if supply:
        require(probe.get("supplies") == [supply], "missing quest item")
    if probe["id"] in ("1-17.0.2", "9-15.0.1"):
        require(probe.get("retired") == 0, "preceding one-shot was not retired")
    if not probe["activated"]:
        return False
    u, v = probe["point"]
    require(probe["present"] and x <= u < xx and y <= v < yy and probe["outside_rejected"],
            "activation outside source rectangle")
    if key:
        require(probe["key_required"], "activated without the necessary input")
    if a.get("facing"):
        require(probe["facing_required"], "activated while facing away")
    if a["mode"] == "touch_altitude":
        require(probe["bounds_rejected"] and a["z_min"] < z < a["z_max"],
                "altitude boundary was not respected")
    return True


def operations(text):
    # Ignore dialogue and extraction comments. Only literal nested calls
    # provide an independently identifiable event reference.
    code = re.sub(r'//[^\n]*|"(?:\\.|[^"\\])*"', '', text)
    ops = sorted(set(re.findall(r"(?<!fn )\b(\w+)\(", code)))
    calls = sorted({f"s{int(n):03}" for n in re.findall(r"\brun_(?:event|script)\((\d+)\b", code)})
    return code, ops, calls


def consequences(obj, code):
    if obj["type"] == "message_trigger":
        return dict(scope="world map label")
    name = callback(obj)
    _, ops, links = operations(code(name))
    source = set(ops)
    for link in links:
        source.update(operations(code(link))[1])
    # Each script/event has a separate unresolved R3 record. Keep narrower
    # ownership for combat and reward checks without marking those complete.
    follow = {"R3": ["callback branch and return"]}
    if source & {"show_boss_bar", "become_map_object", "spawn_enemy", "start_battle"}:
        follow["R5"] = sorted(source & {"show_boss_bar", "become_map_object", "spawn_enemy", "start_battle"})
    rewards = source & {"give_item", "take_item", "give_equipment", "give_skill",
                        "open_shop_buy", "give_money", "give_xp"}
    if rewards or obj.get("gives_items"):
        follow["R6"] = sorted(rewards) or ["supply award"]
    field = sorted(source & {"open_area", "block_area", "prop_move_to", "refresh_map_triggers",
                             "spawn_trigger_force", "respawn_breakables", "warp", "warp_fade"})
    return dict(scope="queued " + ("event" if obj["type"] == "event_trigger" else "inline script"),
                script=name, operations=ops, calls=links, field_effects=field, follow_up=follow)


def constructors(room, entries, read_code):
    refs = {link for obj in entries for link in third.actions(obj)}
    # These events first change rooms, then append the triggers within
    # the new room. The placement list itself is empty on normal load.
    target = {"0-52": "s509", "0-55": "s508"}.get(room)
    if target:
        refs.add(target)
    result = defaultdict(list)
    for script in sorted(refs):
        code = operations(read_code(script))[0]
        if script == target:
            prefix = "warp(" + room.replace("-", ", ") + ","
            require(prefix in code, "script-created room changed")
            code = code.split(prefix, 1)[1]
        for value in re.findall(r"\bspawn_trigger_force\((\d+)\)", code):
            result[int(value)].append(script)
    return result


def bind_routes(native, objects):
    grouped = defaultdict(list)
    for route in native["routes"]:
        edge = route["edge"]
        if edge["kind"] not in ("script_trigger_warp", "event_trigger_warp"):
            continue
        branch = route["branch"]
        case = branch["case"]
        room = edge["from"]
        obj = objects[room][edge["object_index"]]
        seq = obj["list"]
        name = f"{room}.{seq['list']}.{seq['index']}"
        require(case["id"] == route["id"] and case["object"] == [seq["list"], seq["index"]]
                and case["source"][:2] == list(map(int, room.split("-")))
                and edge["kind"] == obj["type"] + "_warp" and edge["rect"] == obj["rect"]
                and edge["condition"] == obj["condition"] and edge["activation"] == obj["activation"],
                "flight or script source mismatched")
        if route.get("exception"):
            require(route["exception"] == "disabled at load and refresh" and obj["condition"].get("never")
                    and branch["status"] == "untriggered" and branch["absent_after_refresh"]
                    and not branch.get("activation"), "unexpected script exclusion")
        else:
            require(branch["status"] == "cleared" and branch.get("activation") and branch.get("load"),
                    "missing activated script route")
        grouped[name].append(route)
    require(len(grouped) == 92 and sum(map(len, grouped.values())) == 107, "script edge scope changed")
    return grouped


def special(lines, objects):
    # Source records called regions share bounds and a switch with the
    # adjacent event. Their own activation is a no-op in wf-core.
    special = {}
    for room, flag, event in (("8-17", 75, "s324"), ("14-6", 101, "s412")):
        trigger, region = objects[room][:2]
        require(region["type"] == "region" and trigger["type"] == "event_trigger"
                and trigger["event"] == event and region["rect"] == trigger["rect"]
                and region["condition"] == trigger["condition"] == {"flag_clear": flag},
                "lost region companion")
        special[room+".0.0"] = f"Native paired-event check for {event} and flag {flag}."
        special[room+".0.1"] = f"Paired with {event} on the same rectangle. Flag {flag} controls both entries."
    expected = [f"R2 pyramid 14-6 flag 101 before {v}, after true" for v in ("false", "true")]
    expected += [f"R2 ship 8-17 flag 75 {set_}, slot {slot} level {level}, raised {raised}"
                 for set_, slot, level, raised in (("false", 0, 86, "false"), ("false", 1, 84, "false"),
                                                   ("false", 1, 85, "true"), ("false", 1, 86, "true"),
                                                   ("true", 1, 85, "false"))]
    computer = objects["4-22"][0]
    require(computer["type"] == "trigger_unknown" and computer["vtable_ctor"] == "0x08007543"
            and computer["activation"] == {"mode":"button", "button":"A", "facing":"up"},
            "unexpected computer constructor")
    expected.append("R2 computer 4-22 facing up opens and closes the database")
    require(all(lines.count(s) == 1 for s in expected), "missing or repeated native special case")
    special["4-22.0.0"] = "Computer Room database opened with A facing up and closed again."
    return special

def same_activation(first, second):
    """Require identical dispatcher inputs, precondition, callback and ordering."""
    return (first["list"] == dict(list=0, index=0) and second["list"] == dict(list=0, index=15)
            and first["type"] == "script_trigger" and first["activation"]["mode"] == "button"
            and all(first[k] == second[k] for k in ("type", "rect", "activation", "condition", "script")))


def integrate(active, content, lines, native):
    layers = Layers(content)
    rooms = {r["key"]: r for r in json.loads(layers.winner("world/areas.json").read_bytes())["areas"]}
    source = {}
    needed = {}
    local = [r for r in active if r["game"] == "buu"]
    rows = {r["id"]: r for r in local if r["category"] in CLASSES}
    require(len(rows) == sum(CLASSES.values()) and Counter(r["category"] for r in rows.values()) == CLASSES,
            "missing or duplicate trigger record")
    registered = {r["id"] for r in local if r["category"] in ("inline", "event")}

    @lru_cache(maxsize=None)
    def code(name):
        require(name in registered, "unregistered target")
        folder = "events" if name.startswith("s") else "inline"
        return layers.winner(f"scripts/{folder}/{name}.rhai").read_text(encoding="utf8")

    @lru_cache(maxsize=None)
    def created(room):
        return constructors(room, source[room], code)

    layouts = records(lines, "R2 layoutIII ", ["area", "variant"])
    probes = records(lines, "R2 triggerIII ", ["id", "variant"])
    for room, area in rooms.items():
        for variant, name in enumerate(area["maps"], 1):
            listing = json.loads(layers.winner(f"maps/{name}/objects.json").read_bytes())["areas"]
            match = [item for item in listing if item["key"] == room and item["variant"] == variant]
            require(len(match) == 1 and match[0]["objects"] == source.setdefault(room, match[0]["objects"]),
                    "ambiguous or different trigger list")
            require(layouts[room, variant]["map"] == name, "unmounted layout")
        for obj in source[room]:
            if obj["type"] not in CLASSES:
                continue
            ref = obj["list"]
            key = f"{room}.{ref['list']}.{ref['index']}"
            require(ref["list"] == 0 and key not in needed, "duplicate trigger placement")
            needed[key] = obj
    require(set(needed) == set(rows), "unexpected mounted placement")
    routes = bind_routes(native, source)
    special_checks = special(lines, source)
    gates = {r["id"]: r for r in local if r["category"] == "gate"}
    gate_cases = defaultdict(list)
    for wall in native["gate_reference"]:
        gate_cases[wall["id"]].append(wall)
    require(len(gates) == len(gate_cases) == 26, "incomplete gate evidence")
    categories = Counter()
    owners = Counter()
    dispatch_count = Counter()
    for key, row in rows.items():
        obj = needed[key]
        room = key.split(".")[0]
        group = rooms[room]["maps"]
        index = obj["list"]["index"]
        kind = obj["type"]
        links = list(third.actions(obj))
        if "script" in obj["condition"]:
            links.append(obj["condition"]["script"])
        fields = [third.position(obj), third.condition(obj)]
        if obj.get("gives_items"):
            fields.append("gives=" + ",".join(map(str, obj["gives_items"])))
        require(row["category"] == kind and row["links"] == links
                and row["source"] == " ".join(filter(None, fields)), "source row changed")
        item = dict(condition=obj["condition"], activation=obj["activation"], layouts=group,
                    on_load=[i for i in range(1, len(group)+1) if index in layouts[room, i]["triggers"]])
        hits = []
        if kind in CALLERS:
            item.update(consequences(obj, code))
            owners.update(item.get("follow_up", {}).keys())
            item["probes"] = []
            for variant in range(1, len(group)+1):
                require((key, variant) in probes, f"missing dispatch {key} variant {variant}")
                probe = probes.pop((key, variant))
                fired = dispatch(obj, probe)
                hits.append(fired)
                item["probes"].append(probe)
                dispatch_count["dispatched" if fired else "not_dispatched"] += 1
            if obj["condition"].get("never"):
                item["constructors"] = created(room).get(index, [])
                require(not item["on_load"], "dormant trigger present on early load")
        state = PLAY
        if key in routes:
            linked = routes[key]
            item["edges"] = [r["id"] for r in linked]
            if all(r.get("exception") for r in linked):
                require(not item.get("constructors"), "new caller for disabled travel")
                state, scope = UNUSED, "disabled route"
                evidence = "No automatic placement or same-room literal constructor. Absent after refresh."
            else:
                require(all(not r.get("exception") for r in linked), "mixed travel proof")
                scope = "staged travel"
                evidence = (f"Native route checks {item['edges']} matched this trigger, target loads and "
                            "restored control. Scripted intermediate rooms were followed to their final stop.")
        elif key in gates:
            gate = gates[key]
            wall = gate_cases[gate["register"]]
            require(wall and all(v["gate"] == f"{room}.{index}" for v in wall)
                    and gate["links"][0] == callback(obj), "wall trigger mismatch")
            item["wall"] = gate["register"]
            scope = "staged wall"
            evidence = f"{gate['register']} tested leader, level, collision, departure and return."
        elif key in special_checks:
            scope = "companion" if kind == "region" else "special"
            evidence = special_checks[key]
            if kind == "region":
                state = ALT
        elif key == "4-26.0.15":
            first = rows["4-26.0.0"]
            require(same_activation(needed[first["id"]], obj) and not any(hits)
                    and all(p["present"] for p in item["probes"]), "duplicate condition changed")
            state, scope = ALT, "overlapping copy"
            item["paired"] = first["id"]
            evidence = ("Earlier 4-26.0.0 has the same action, facing, rectangle, switch and script. "
                        "Both loaded under flag 244. The native scan selected the earlier entry.")
        elif hits and all(hits):
            if obj["condition"].get("never"):
                require(item["constructors"], f"no script constructor for {key}")
                state, scope = ALT, "script-created"
                evidence = (f"Only constructed by scripts. Literal calls from {item['constructors']}. "
                            "Absent on normal load. Isolated constructor test queued the matching callback.")
            elif kind == "message_trigger":
                scope = "label"
                evidence = f"Observed field label {obj['message']['value']} inside its activation band."
            else:
                scope = "staged dispatcher"
                evidence = f"Native trigger scan queued {callback(obj)} at this object in every layout."
                if "retired" in item["probes"][0]:
                    evidence += " A preceding one-shot retired in an isolated event completion test."
        else:
            state, scope = OPEN, "dispatch pending"
            evidence = "No matching native activation in at least one layout. Inspect overlapping objects."
        categories[scope] += 1
        item["proof"] = scope
        row.update(status=state, trigger=item, evidence=evidence,
                   state=f"{scope} / isolated III snapshot",
                   trace=(f"{key} {kind}. Replay from ordinary entry with the matching party and switches. "
                          "Check repeat and reload. Queued scripts still need scene and outcome checks."))
    require(not probes, "unexpected dispatch records")
    first = rows["4-26.0.0"]["trigger"]
    require(all(p["activated"] and p["flags"] == [244] for p in first["probes"]),
            "missing earlier activation of duplicate")
    return dict(records=len(rows), by_proof=dict(categories), probes=dict(dispatch_count),
                follow_up=dict(owners), pending=[k for k, row in rows.items() if row["status"] == OPEN])
