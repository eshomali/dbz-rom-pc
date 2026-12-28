"""Match native prop combat messages to every mounted map and source definition."""
from collections import defaultdict
import json

from tools.inventory.rom import Invalid, require
from .readiness_cases import OPEN, PLAY
from .readiness_layers import Layers


# The three 21-11 callbacks re-block the upper boundary at the broken prop.
BOUNDARIES = {
    "inline_0x0808DB74": (140, 80),
    "inline_0x0808DB98": (141, 176),
    "inline_0x0808DBBC": (142, 272),
}


FIELDS = ("injured prop durability mask callback calls flag set item69 removed open "
          "reloaded busy solid before after switch").split()


def observations(lines):
    results = {}
    for line in lines:
        if not line.startswith(("R2 propIII ", "R2 missIII ")):
            continue
        pieces = line.split()
        missing = pieces[1] == "missIII"
        require(len(pieces) == (4 if missing else 3 + len(FIELDS)), "Wrong III prop record size")
        try:
            state = int(pieces[3])
            trial = {} if missing else {
                k: (v if k == "callback" else int(v))
                for k, v in zip(FIELDS, pieces[3:])
            }
        except ValueError as exc:
            raise Invalid("Malformed III prop measurement") from exc
        key = pieces[2], state
        require(state in (0, 1) and key not in results, f"Invalid or duplicate III prop {key}")
        if trial:
            require(all(trial[k] in (0, 1) for k in ("set", "removed", "reloaded", "open", "busy", "solid"))
                    and 0 <= trial["item69"] <= 255 and 0 <= trial["switch"] <= 3,
                    f"Invalid III prop flags {key}")
        results[key] = trial
    return results


def source(obj):
    cond = obj["condition"]
    if cond == {"always": True}:
        flag = 0
    elif "flag_clear" in cond:
        flag = cond["flag_clear"]
    else:
        require(cond == {"script": "inline_0x080829F8"}, "Unknown III prop condition")
        flag = 243
    cb = obj["on_break"] or {}
    return dict(prop=obj["prop"], durability=obj["param_a"], mask=obj["hits"], flag=flag,
                callback=cb.get("script") or cb.get("event") or "-")


def check_pair(label, obj, trials):
    expected = source(obj)
    callback = expected["callback"]
    flag = expected["flag"]
    issues = []
    for injured, record in enumerate(trials):
        if not record:
            issues.append("no object on load")
            continue
        require(record["injured"] == injured and all(record[k] == v for k, v in expected.items()),
                f"III prop placement mismatch {label}")
        if record["calls"] != int(callback != "-") or record["busy"]:
            issues.append("callback count or completion")
        if not record["removed"] or record["open"] != int(callback not in BOUNDARIES):
            issues.append("removal or walk collision")
        if record["before"] <= 0 or record["before"] != record["after"]:
            issues.append("leader HP changed")
        if record["set"] != int(flag not in (0, 243) and callback != "-"):
            issues.append("persistence flag")
        if callback in ("s413", "s418") and record["switch"] != 2:
            issues.append("switch state")
        present = not record["set"] and not (flag == 243 and record["item69"])
        if record["reloaded"] != int(present):
            issues.append("unexpected reload")
    full, injured = trials
    if full and injured:
        if full["before"] != injured["before"] + 1:
            issues.append("HP fixtures")
        if any(full[k] != injured[k] for k in ("solid", "reloaded", "switch", "set")):
            issues.append("injury-dependent result")
    return sorted(set(issues))


def integrate(active, content, lines):
    layers = Layers(content)
    world = {area["key"]: area for area in
             json.loads(layers.winner("world/areas.json").read_bytes())["areas"]}
    rows = {r["id"]: r for r in active if r["game"] == "buu" and r["category"] == "breakable"}
    require(len(rows) == 125, "Expected 125 III prop IDs")
    logs = observations(lines)
    layouts = {}
    issues = defaultdict(list)
    passed = 0
    for key, row in rows.items():
        area, group, number = key.split(".")
        require(group == "2", f"Bad III prop list {key}")
        details = []
        for variant, map_id in enumerate(world[area]["maps"], 1):
            if map_id not in layouts:
                path = layers.winner(f"maps/{map_id}/objects.json")
                layouts[map_id] = json.loads(path.read_bytes())["areas"]
            matches = [obj for layout in layouts[map_id] if layout["key"] == area and layout["variant"] == variant
                       for obj in layout["objects"] if obj["type"] == "breakable"
                       and obj["list"] == dict(list=2, index=int(number))]
            require(len(matches) == 1, f"Missing or ambiguous III prop {key} on {map_id}")
            obj = matches[0]
            callback = source(obj)["callback"]
            if callback in BOUNDARIES:
                bit, x = BOUNDARIES[callback]
                script = layers.winner(f"scripts/inline/{callback}.rhai").read_text(encoding="utf-8")
                require(area == "21-11" and obj["condition"] == {"flag_clear": bit}
                        and f"set_flag({bit});" in script and f"block_area({x}, 0, {x+64}, 56);" in script,
                        f"Unexpected boundary script for {key}")
            if callback in ("s413", "s418"):
                script = layers.winner("scripts/inline/inline_0x08088154.rhai").read_text(encoding="utf-8")
                require(world[area]["on_enter"]["script"] == "inline_0x08088154"
                        and "set_flag(271);" in script and "clear_flag(272);" in script,
                        f"Unexpected switch initial state for {key}")
            label = f"{key}@{variant}"
            require((label, 0) in logs and (label, 1) in logs, f"Incomplete III prop evidence {label}")
            trials = [logs.pop((label, i)) for i in (0, 1)]
            issues_here = check_pair(label, obj, trials)
            if issues_here:
                issues[key].append((map_id, issues_here))
            details.append(dict(map=map_id, definition=source(obj), trials=trials))
        if layers.edits:
            issues[key].append(("custom stack", ["review correspondence"]))
        if key in issues:
            status, evidence = OPEN, f"III prop review required {issues[key]}"
        else:
            status = PLAY
            passed += 1
            definition = details[0]["definition"]
            return_state = "returns at full durability" if details[0]["trials"][0]["reloaded"] else "stays absent"
            rule = ""
            if definition["callback"] in BOUNDARIES:
                rule = " The script re-blocked the boundary as expected."
            if definition["callback"] in ("s413", "s418"):
                rule = " Staged entry flag 271, callback switched to 272."
            evidence = (f"Mounted combat test on {len(details)} layout(s), {definition['durability']} hits, "
                        f"attack mask {definition['mask']}. Full and injured leader HP unchanged. "
                        f"Deferred removal, walk collision, callback {definition['callback']} and flag checked. "
                        f"On fresh area load the prop {return_state}.{rule} Direct hit messages, no approach or aim test.")
        row.update(status=status, owner="R2", evidence=evidence, props=details,
                   state="staged native combat, full and injured, immediate repeat and area reload")
    placements = sum(len(r["props"]) for r in rows.values())
    require(not logs and len(layouts) == 42 and placements == 129, "Unexpected III prop trace or layout count")
    return dict(records=len(rows), maps=len(layouts), passed=passed, issues=dict(issues),
                placements=placements, trials=2 * placements)
