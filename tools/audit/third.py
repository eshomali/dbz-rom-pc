"""Buu's Fury structural inventory, using the verified installed base only.

Links are static references. A definition, spawn, branch or grant in these
tables is not evidence that the player can reach or complete it.
"""
from collections import defaultdict
import json
import re

from tools.inventory.rom import require

FIGHTERS = ("Goku", "Gohan", "Goten", "Kid Trunks", "Vegeta", "Gotenks")
GATE = re.compile(r"\brun_event\(\s*(51[78])\s*,\s*(\d+)\s*,\s*(\d+)\s*(?=[,)])")
TARGET = re.compile(r"\b(?:run_(?:event|script)\(\s*|jump:\s*)(\d+)\b")
GRANT = re.compile(r"\b(give|drop)_(item|equipment)\(\s*(\d+)\s*\)")
SHOP = re.compile(r"\bshop_add_item\(\s*([01])\s*,\s*(\d+)\s*,")
EXHIBIT = re.compile(r"\brun_event\(\s*(519|520)\s*,\s*(\d+)\s*\)")
FLAGS = re.compile(r"\b(?:get|not)_flag\((\d+)\)")
ACTIONS = re.compile(r"\b(set_form|set_char_form|join_party|leave_party|set_character|"
                     r"fuse_characters|give_equipment|give_item|warp|warp_fade|learn_skill)\(")


def read(base, name):
    return json.loads((base / name).read_bytes())


def token(value):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", value), "invalid Buu identifier")
    return value


def catalog(base, folder, key, field=None):
    for entry in read(base, f"{folder}/index.json")[field or folder]:
        ident = token(entry["id"])
        data = read(base, f"{folder}/{ident}.json")
        require(data["id"] == ident and data[key] == entry[key], "Buu definition index mismatch")
        yield int(data[key]), data


def scripts(base):
    table = read(base, "scripts/index.json")
    for group in ("events", "inline"):
        for entry in table[group]:
            key = token(entry["id"])
            path = f"scripts/{group}/{key}.rhai"
            require(path == entry["file"], "invalid Buu script reference")
            lines = (base / path).read_text(encoding="utf8").splitlines()
            code = "\n".join(line.split("//")[0] for line in lines if "say:" not in line)
            yield key, token(entry["purpose"]), code


def objects(base, area, layouts):
    # A map can belong to multiple rooms. Variants repeat the same source
    # object list, so index each original placement once, not once per copy.
    first = None
    for variant, name in enumerate(area["maps"], 1):
        require(name in layouts, "unknown Buu layout")
        layers = read(base, f"maps/{name}/objects.json")["areas"]
        matches = [o["objects"] for o in layers if o["key"] == area["key"] and o["variant"] == variant]
        require(len(matches) == 1 and len(matches[0]) == area["objects"], "Buu placement count mismatch")
        if first is None:
            first = matches[0]
        require(first == matches[0], "Buu object list differs across variants")
    require(first is not None, "Buu area missing layout")
    return first


def actions(obj):
    for action in (obj, obj.get("on_defeat"), obj.get("on_pickup"), obj.get("on_break"), obj.get("talk")):
        if action:
            for key in ("event", "script"):
                if action.get(key):
                    yield token(action[key])


def position(obj):
    if obj.get("rect"):
        r = obj["rect"]
        return f"rect={int(r['x'])},{int(r['y'])},{int(r['w'])},{int(r['h'])}"
    return "pos=" + ",".join(str(int(v)) for v in obj["pos"]) if obj.get("pos") else ""


def condition(obj):
    cond = obj.get("condition", {})
    if cond.get("never"):
        return "script spawn only"
    for field in ("flag_clear", "flag_set"):
        if field in cond:
            return f"{field}={int(cond[field])}"
    if "script" in cond:
        return "condition=" + token(cond["script"])
    return ""


def graphic(gfx, sprites):
    # fieldnpc::spawn and field.rs use the current character form for IDs
    # 1..8. Other graphics carry the offset in scene::SPRITE_BASE.
    if 1 <= gfx <= 8:
        return f"dynamic character={gfx - 1}", True
    if gfx - 9 in sprites:
        return f"sprite={gfx - 9}", True
    return f"unresolved gfx={gfx}", False


def world(base, sites, sources, spawns, refs):
    layouts = {token(m["id"]): m for m in read(base, "maps/index.json")["maps"]}
    areas = {token(a["key"]): a for a in read(base, "world/areas.json")["areas"]}
    sprites = {r["sprite_index"] for r in read(base, "sprites/index.json")}
    owners = defaultdict(list)
    for key, area in areas.items():
        entries = objects(base, area, layouts)
        for name in area["maps"]:
            owners[name].append(key)
        hooks = [h["script"] for h in (area["on_enter"], area["on_leave"]) if h]
        refs.update(hooks)
        info = f"objects={len(entries)} variants={len(area['maps'])}"
        yield "area", key, "linked", info, " ".join(area["maps"] + hooks)
        for obj in entries:
            kind = token(obj["type"])
            seq = obj["list"]
            where = f"{key}.{int(seq['list'])}.{int(seq['index'])}"
            links = list(actions(obj))
            for script in links:
                sites[script].append((where, obj))
            test = obj.get("condition", {}).get("script")
            if test:
                links.append(test)
            refs.update(links)
            detail = [position(obj), condition(obj)]
            state = "review" if kind in ("region", "trigger_unknown") else "linked"
            if "sprite_index" in obj:
                label, resolved = graphic(int(obj["sprite_index"]), sprites)
                detail.append(label)
                if not resolved:
                    state = "review"
            if kind == "enemy":
                enemy = int(obj["enemy_type"])
                spawns[enemy].append(where)
                detail.append(f"class={enemy}")
            elif kind == "exit":
                dest = obj["to"]["key"]
                require(dest in areas, "unknown Buu exit destination")
                detail.append(f"to={dest}")
            elif kind == "breakable":
                detail.append(f"prop={int(obj['prop'])} hits={int(obj['hits'])}")
            elif kind == "item":
                kind = "pickup"
                item = int(obj["item"])
                require(obj["item_kind"] == "supply", "unknown Buu pickup type")
                sources["item", item].add(("pickup", where))
                detail.append(f"item={item}")
            if obj.get("gives_items"):
                detail.append("gives=" + ",".join(str(int(i)) for i in obj["gives_items"]))
            yield kind, where, state, " ".join(filter(None, detail)), " ".join(links)

    for name, layout in layouts.items():
        status = "linked" if owners[name] else "installed"
        w, h = layout["size_px"]
        yield "map", name, status, f"{int(w)}x{int(h)}", " ".join(owners[name])
    for i, edge in enumerate(read(base, "world/graph.json")["edges"]):
        start, end = edge["from"], edge["to"]
        require(start in areas and end in areas, "Buu map link outside area registry")
        kind = token(edge["kind"])
        variant = edge.get("from_variant")
        detail = [kind, position(edge)]
        if variant is not None:
            detail.append(f"from_variant={int(variant)}")
        if edge.get("conditional"):
            detail.append("conditional")
        yield "transition", f"{start}.{i}", "linked", " ".join(filter(None, detail)), f"{start} {end}"


def gate_row(script, match, sites, code):
    target, slot, level = map(int, match.groups())
    require(slot < len(FIGHTERS) and 1 <= level <= 200, "invalid gate requirement")
    placements = sites.get(script, [])
    require(len(placements) == 1, "Buu gate must resolve to one object")
    where, obj = placements[0]
    require(obj["type"] == "script_trigger" and obj["activation"]["mode"] == "button",
            "unexpected Buu gate activation")
    detail = f"{FIGHTERS[slot]} level={level} {position(obj)} {condition(obj)}"
    # Flags are inputs to the object's condition, not an inferred truth table.
    test = obj.get("condition", {}).get("script")
    if test:
        flags = sorted(set(map(int, FLAGS.findall(code[test]))))
        if flags:
            detail += " reads=" + ",".join(map(str, flags))
    return "gate", where, "linked", detail.strip(), f"{script} s{target}"


def story(base, sites, sources, refs):
    for i, quest in enumerate(read(base, "ui/menu/opts.json")["quests"]):
        links = [quest[k] for k in ("hidden", "done", "goal")]
        refs.update(links)
        yield "quest", str(i), "linked", f"star={int(quest['star'])} hidden/done/goal", " ".join(links)

    entries = list(scripts(base))
    by_id = {key: code for key, _, code in entries}
    for _, _, code in entries:
        refs.update(f"s{int(n):03}" for n in TARGET.findall(code))
    require(refs <= by_id.keys(), "unresolved Buu script link")
    gates = set()
    for key, purpose, code in entries:
        targets = sorted({f"s{int(n):03}" for n in TARGET.findall(code)})
        operations = sorted(set(ACTIONS.findall(code)))
        state = "linked" if key in refs else "installed"
        kind = "inline" if key.startswith("inline_") else "event"
        detail = [purpose, f"object_refs={len(sites.get(key, []))}", *operations]
        yield kind, key, state, " ".join(detail), " ".join(targets)
        for action, category, item in GRANT.findall(code):
            sources[category, int(item)].add((action, key))
        for kind_id, item in SHOP.findall(code):
            category = "item" if kind_id == "0" else "equipment"
            sources[category, int(item)].add(("shop", key))
        for event, item in EXHIBIT.findall(code):
            require(sites.get(key), "unplaced Buu exhibit display")
            sources["exhibit", int(item)].add((event, key))
        for match in GATE.finditer(code):
            gate = gate_row(key, match, sites, by_id)
            require(gate[1] not in gates, "duplicate Buu gate")
            gates.add(gate[1])
            yield gate
    require(len(gates) == 26, "review Buu gate count")


def definitions(base, spawns, sources):
    enemies = dict(catalog(base, "enemies", "type"))
    require(spawns.keys() <= enemies.keys(), "unknown Buu enemy class")
    for n, enemy in enemies.items():
        count = len(spawns.get(n, []))
        detail = f"placements={count} level_byte={int(enemy['level_byte'])} xp={int(enemy['exp'])}"
        yield "enemy_class", str(n), "linked" if count else "installed", detail, ""
    bosses = dict(catalog(base, "bosses", "type"))
    require(bosses.keys() == {n for n, e in enemies.items() if e["boss"]}, "Buu boss class mismatch")
    for n, boss in bosses.items():
        require(enemies[n]["boss"] == boss["id"] and boss["enemy"] == enemies[n]["id"],
                "Buu boss class link mismatch")
        detail = f"class={n} field_placements={len(spawns.get(n, []))}"
        yield "boss", str(n), "linked", detail, f"enemy_class.{n}"
    actors = dict(catalog(base, "characters", "index"))
    forms = dict(catalog(base, "forms", "index"))
    for n, actor in actors.items():
        template = actor["new_game"]
        expected = {i for i, f in forms.items() if f["char_index"] == n}
        require(set(actor["forms"]) == expected and template["form"] in expected, "Buu form ownership mismatch")
        skills = ",".join(str(int(s)) for s in template["skills"])
        detail = f"template_level={int(template['level'])} form={int(template['form'])} skills={skills}"
        yield "character", str(n), "linked", detail, " ".join(f"form.{int(f)}" for f in actor["forms"])
    sprites = {r["sprite_index"] for r in read(base, "sprites/index.json")}
    for n, form in forms.items():
        require(form["char_index"] in actors, "unknown Buu form owner")
        label, resolved = graphic(int(form["gfx_id"]), sprites)
        detail = [f"character={int(form['char_index'])}", label]
        for key in ("transform_up", "transform_down"):
            target = int(form[key])
            if target != 255:
                require(target in forms, "invalid Buu transformation target")
                detail.append(f"{key}={target}")
        yield "form", str(n), "linked" if resolved else "review", " ".join(detail), f"character.{int(form['char_index'])}"
    for n, skill in catalog(base, "skills", "skill"):
        level = skill["max_level"]
        detail = f"max_level={int(level)}" if level is not None else "no explicit level cap"
        yield "skill", str(n), "installed", detail, ""

    yield from items(base, sources)


def items(base, sources):
    # Static shops, pickups, drops and grants are positive evidence only.
    # References via runtime-computed arguments can supply other items.
    for category, folder, field in (("item", "items", "supplies"), ("equipment", "equipment", "equipment")):
        for n, item in catalog(base, folder, "item", field):
            found = sorted(sources.pop((category, n), []))
            links = [key for _, key in found]
            if category == "equipment":
                desc = f"{token(item['slot'])} level={int(item['required_level'])}"
            elif 43 <= n <= 82:
                # Separate the display case from the acquisition path.
                display = list(sources.pop(("exhibit", n), []))
                require(len(display) == 1 and display[0][0] == ("519" if n < 68 else "520"),
                        "missing or ambiguous Buu exhibit display")
                event, trigger = display[0]
                desc = f"exhibit display={trigger} handler=s{event}"
                methods = ",".join(sorted({op for op, _ in found})) or "unknown"
                state = "linked" if links else "review"
                yield "collectible", str(n), state, f"{desc} source={methods}", " ".join(links)
            else:
                desc = "story" if item["story_item"] else "supply"
            yield category, str(n), "linked" if links else "installed", desc, " ".join(links)
    require(not sources, "unknown Buu grant or pickup")


def rows(rom, content, steps):
    """The caller verifies the image and installed pack fingerprint before use."""
    base = content / "base"
    sites, sources, spawns, refs = defaultdict(list), defaultdict(set), defaultdict(list), set()
    yield from world(base, sites, sources, spawns, refs)
    yield from story(base, sites, sources, refs)
    yield from definitions(base, spawns, sources)
