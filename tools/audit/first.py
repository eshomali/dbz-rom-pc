"""Legacy I structural crosswalk. See docs/INVENTORY.md for the US layouts.

An actor or quest task anchor supplies a position. It does not import the
conversation, conditions, enemy behavior, items or rewards at that position.
"""
from collections import Counter, defaultdict
import json
import struct

from tools.inventory import legacy1
from tools.inventory.rom import require
from .encounters import rounds


# Flight remaps these four rooms only for the visit-history check in legacy.rs.
REVISITS = {19: 17, 21: 17, 38: 36, 39: 36}
# The private converter and inventory reader give these operations different names.
KINDS = {
    "spawn_item": "item", "deliver_item": "deliver", "place_item": "place",
    "spawn_actor": "actor", "enter_zone": "zone", "after_quest": "after",
    "after_talk": "talk", "give_item": "item", "change_speed": "speed",
    "remove_actor": "leave", "set_entry": "entry", "change_actor": "actor",
    "edit_collision": "open", "award_xp": "xp", "add_warp": "exit",
    "add_scene_zone": "trigger",
}


def _load(file):
    return json.loads(file.read_bytes())


def _links(steps):
    return " ".join(dict.fromkeys(step["id"] for step in steps))


def _anchor_row(category, key, detail, matched):
    return category, key, "linked" if matched else "installed", detail, _links(matched)


def _validate_anchors(areas, quests, steps):
    for step in steps:
        room, args, kind = step["room"], step["args"], step["anchor"]
        require(0 <= room < len(areas), "Legacy I route outside area index")
        if kind == "Actor":
            require(len(args) == 1 and 0 <= args[0] < len(areas[room]["actors"]),
                    "Missing Legacy I actor anchor")
        elif kind == "Task":
            require(len(args) == 2 and 0 <= args[0] < len(quests), "Bad Legacy I quest anchor")
            tasks = quests[args[0]]["tasks"]
            require(0 <= args[1] < len(tasks), "Missing Legacy I task anchor")
            task = tasks[args[1]]
            require(task["area"] == room and ("rect" in task["args"] or "at" in task["args"]),
                    "Legacy I task has no location in that room")
        else:
            require(kind == "Approach" and not args, "Unknown Legacy I anchor")


def _zone(rom, ptr):
    # Mirrors the fields preserved in source.json, without loading messages.
    op = legacy1.TRIGGERS.get(rom.pointer(ptr), "unknown")
    require(op != "unknown", "Unexpected Legacy I trigger")
    rect = list(struct.unpack_from("<4h", rom.data, rom.span(ptr + 4, 8)))
    zone = {"rect": rect, "mode": rom.byte(ptr + 12)}
    if op == "warp":
        zone["to"] = [rom.half(ptr + k) for k in (14, 16, 18)]
    elif op == "event":
        zone["talk"] = [rom.byte(ptr + k) for k in (13, 14)]
    elif op == "hp_zone":
        zone["hp"], = struct.unpack_from("<i", rom.data, rom.span(ptr + 16, 4))
    else:
        zone["message"] = True
    return op, zone


def _room(rom, pack, area, number, steps, flags, items, calls):
    key = f"a{number:02}"
    folder = pack / "maps" / f"l1_{number:02}"
    require(all((folder / f).is_file() for f in ("objects.json", "collision.json", "tiles.tsj", "tiles.png")),
            "Legacy I room missing runtime files")
    scene = _load(folder / "map.json")
    source = legacy1.room(rom, number, set())
    require(area["game"] == 1 and area["index"] == number
            and [scene["width"], scene["height"]] == source["size_tiles"],
            "Legacy I area or map dimensions changed")
    goals = [s for s in steps if s["room"] == number]
    note = f"layout=l1_{number:02} objectives={len({s['id'] for s in goals})}"
    if number in REVISITS:
        note += f" revisit unlocked by area {REVISITS[number]}"
    yield _anchor_row("area", key, note, goals)
    block = rom.pointer(rom.pointer(0x1CA09C + 4 * number) + 20, 44)

    def entries(name, offset, stride):
        records = rom.indirect(block + offset + 4, rom.word(block + offset), stride)
        return enumerate(zip(records, area[name], strict=True))

    def xy(pos):
        return [rom.half(pos), rom.half(pos + 2)]

    require(area["spawn"] == xy(block + 40), "Legacy I approach anchor changed")
    for i, (pos, actor) in entries("actors", 8, 12):
        sprite, show, flag = rom.byte(pos + 4), rom.byte(pos + 5), rom.half(pos + 6)
        kind, talk, entry = [rom.byte(pos + j) for j in (8, 9, 10)]
        require(actor == dict(at=xy(pos), sprite=sprite, condition=show, flag=flag,
                              kind=kind, conversation=talk, entry=entry),
                "Legacy I actor differs from input")
        label = "enemy" if kind == 2 else "npc"
        info = f"sprite={sprite} kind={kind} xy={actor['at'][0]},{actor['at'][1]}"
        if show:
            require(flag < len(flags), "Bad Legacy I actor flag")
            condition = {1: "before", 2: "after"}.get(show, "unknown")
            info += f" show={condition} flag={flag} quest={flags[flag]}"
        if kind == 2:
            info += f" template={rom.byte(0x15A69C + sprite)}"
        else:
            calls[talk] += 1
            info += f" conversation={talk} entry={entry}"
        matched = [s for s in goals if s["anchor"] == "Actor" and s["args"] == (i,)]
        if matched:
            info += " position only"
        yield _anchor_row(label, f"{key}.actor{i:03}", info, matched)

    for i, (pos, pickup) in entries("pickups", 16, 8):
        item = rom.word(pos + 4)
        require(pickup == dict(at=xy(pos), item=item), "Legacy I pickup changed")
        items[item]["static"] += 1
        info = f"item={item} xy={pickup['at'][0]},{pickup['at'][1]} no field pickup binding"
        yield "pickup", f"{key}.pickup{i:03}", "gap", info, ""

    for i, (pos, obstacle) in entries("obstacles", 32, 8):
        kind, group = rom.half(pos), rom.half(pos + 2)
        require(obstacle == dict(at=xy(pos + 4), group=group, kind=kind), "Legacy I obstacle changed")
        yield "obstacle", f"{key}.object{i:03}", "gap", f"kind={kind} group={group} no live object", ""

    for i, (pos, installed) in entries("zones", 24, 4):
        op, zone = _zone(rom, rom.pointer(pos, 16))
        require(zone == installed, "Legacy I trigger changed")
        mode = {1: "walk", 2: "fly", 3: "both"}.get(zone["mode"], "unknown")
        info = f"mode={mode} no live zone"
        if op == "warp":
            dest, x, y = zone["to"]
            info += f" destination={dest} arrival={x},{y}"
        if op == "event":
            talk, entry = zone["talk"]
            calls[talk] += 1
            info += f" conversation={talk} entry={entry}"
        yield op, f"{key}.zone{i:03}", "gap", info, ""


def _arguments(rom, obj, op):
    """Check converter fields against the input before using them for links."""
    def fields(offset, fmt):
        fmt = "<" + fmt
        pos = rom.span(obj + offset, struct.calcsize(fmt))
        return list(struct.unpack_from(fmt, rom.data, pos))

    def u(offset):
        return rom.byte(obj + offset)

    if op == "spawn_item":
        return dict(item=u(6), at=fields(8, "2H"))
    if op == "obstacle":
        return dict(item=rom.half(obj + 6), rect=fields(8, "4h"))
    if op in ("deliver_item", "deliver_kind"):
        return dict(item=u(6), actor=u(7), talk=fields(8, "2B"))
    if op == "place_item":
        return dict(group=u(6), slot=u(7), rect=fields(8, "4h"))
    if op == "spawn_actor":
        return dict(actor=u(6), talk=fields(7, "3B"), at=fields(10, "2H"))
    if op == "enter_zone":
        return dict(rect=fields(12, "4h"), mode=u(20))
    if op in ("defeat", "activate"):
        return dict(actor=u(6))
    if op == "after_quest":
        require(u(6) < 75, "Bad Legacy I prerequisite")
        return dict(quest=u(6))
    if op == "after_talk":
        return dict(talk=fields(6, "2B"))
    if op == "escort":
        return dict(follower=u(6), actor=u(7), at=fields(12, "2H"))
    if op in ("talk", "set_entry", "remove_actor"):
        return fields(4, "2B")
    if op in ("give_item", "scene", "change_speed", "learn"):
        return u(4)
    if op == "warp":
        return fields(4, "I2H")
    if op == "change_actor":
        return fields(4, "3B")
    if op == "edit_collision":
        return dict(area=u(12), rect=fields(4, "4h"))
    if op == "award_xp":
        return fields(4, "i")[0]
    if op == "add_warp":
        return dict(area=u(4), item=u(5), rect=fields(12, "4h"), mode=u(20), to=fields(22, "3H"))
    if op == "add_scene_zone":
        return dict(area=u(4), rect=fields(12, "4h"), mode=u(20), scene=u(21))
    require(op in ("end", "music_cue"), "Unexpected Legacy I operation")
    return None


def _operations(rom, record, quest, task):
    offset, types, group = (4, legacy1.TASKS, "tasks") if task else (12, legacy1.ACTIONS, "actions")
    links = rom.indirect(record + offset + 4, rom.word(record + offset), 4)
    for i, (link, row) in enumerate(zip(links, quest[group], strict=True)):
        obj = rom.pointer(link, 4)
        op = types.get(rom.pointer(obj) - 0x166000)
        require(op is not None and row["kind"] == KINDS.get(op, op), "Legacy I quest operation changed")
        if task:
            require(row["id"] == rom.byte(obj + 4) and row["area"] == rom.byte(obj + 5),
                    "Legacy I task reference changed")
        require(row["args"] == _arguments(rom, obj, op), "Legacy I quest parameters changed")
        yield i, op, row, obj


def _quests(rom, quests, steps, items, calls, scenes):
    table = rom.records(0x5439E0, 75, 4)
    for q, (slot, quest) in enumerate(zip(table, quests, strict=True)):
        key = f"q{q:02}"
        record = rom.pointer(slot, 20)
        require(quest["id"] == q and quest["named"] == bool(rom.word(record)),
                "Legacy I quest index changed")
        matches = [s for s in steps if s["anchor"] == "Task" and s["args"][0] == q]
        summary = f"named={int(quest['named'])} tasks={len(quest['tasks'])} actions={len(quest['actions'])}"
        if matches:
            summary += " position links only"
        yield _anchor_row("quest", key, summary, matches)
        for i, op, task, obj in _operations(rom, record, quest, True):
            args = task["args"]
            area = task["area"] if task["area"] != 255 else "global"
            details = f"{op} bit={task['id']} area={area}"
            if op == "spawn_item":
                items[args["item"]]["spawn"] += 1
            if op == "deliver_item":
                items[args["item"]]["deliver"] += 1
            if "talk" in args:
                calls[args["talk"][0]] += 1
                details += f" conversation={args['talk'][0]}"
            if op == "escort":
                before, after = rom.byte(obj + 8), rom.byte(obj + 10)
                calls.update([before, after])
                details += f" conversation={before} after={after}"
            for field in ("item", "actor", "follower", "quest", "group", "mode"):
                if field in args:
                    label = {"deliver_kind": "kind", "obstacle": "param"}.get(op, field) if field == "item" else field
                    details += f" {label}={args[field]}"
            targets = [s for s in matches if s["args"][1] == i]
            yield _anchor_row("task", f"{key}.task{i:02}", details, targets)
        for i, op, row, _ in _operations(rom, record, quest, False):
            args = row["args"]
            status, detail = "installed", op
            if op in ("talk", "set_entry"):
                calls[args[0]] += 1
                detail += f" conversation={args[0]} entry={args[1]}"
            elif op == "give_item":
                items[args]["reward"] += 1
                detail += f" item={args}"
            elif op == "scene":
                scenes[args].append(key)
                detail += f" scene={args}"
            elif op == "add_scene_zone":
                scenes[args["scene"]].append(key)
                detail += f" area={args['area']} scene={args['scene']}"
                status = "gap"
            elif op == "warp":
                status, detail = "gap", f"warp destination={args[0]}"
            elif op == "add_warp":
                status = "gap"
                detail += f" area={args['area']} destination={args['to'][0]} mode={args['mode']} object={args['item']}"
            elif op == "edit_collision":
                detail += f" area={args['area']}"
                status = "gap"
            elif op in ("change_actor", "remove_actor"):
                detail += f" area={args[0]} sprite={args[1]}"
                if op == "change_actor":
                    detail += f" parameter={args[2]}"
            elif op in ("learn", "award_xp", "change_speed"):
                detail += f" value={args}"
            yield "action", f"{key}.action{i:02}", status, detail, ""


def rows(rom, content, steps):
    steps = [*steps, *rounds(steps)]
    pack = content / "legacy-one"
    index = _load(pack / "objectives.json")
    areas = [_load(pack / "maps" / f"l1_{n:02}" / "source.json") for n in range(42)]
    _validate_anchors(areas, index["quests"], steps)
    require(len(set(index["actors"])) == len(index["actors"]) == 32
            and all(0 <= n < 109 for n in index["actors"]), "Legacy I sprite index changed")
    flags = index["actor_flags"]
    require(flags == list(rom.data[0x543988:0x5439E0]), "Legacy I actor conditions changed")
    calls, items, scenes = Counter(), defaultdict(Counter), defaultdict(list)
    for n, area in enumerate(areas):
        yield from _room(rom, pack, area, n, steps, flags, items, calls)
    yield from _quests(rom, index["quests"], steps, items, calls, scenes)
    for item, counts in sorted(items.items()):
        detail = " ".join(f"{kind}={count}" for kind, count in sorted(counts.items()))
        yield "item", f"item{item:03}", "review", detail, ""

    require(all(i < 80 for i in calls), "Unknown Legacy I conversation set")
    for i, slot in enumerate(rom.records(0x15BF28, 80, 4)):
        rom.pointer(slot, 8)
        yield "conversation", f"set{i:02}", "gap", f"known set references={calls[i]} authored prompts only", ""

    # Scene table follows the player descriptor map. Validate command links
    # without decoding the instructions, including scenes outside quest calls.
    require(all(i < 22 for i in scenes), "Unknown Legacy I scene")
    for i, slot in enumerate(rom.records(0x15A778, 22, 8)):
        count = rom.word(slot)
        for link in rom.indirect(slot + 4, count, 4):
            rom.pointer(link)
        info = f"operations={count} quest_calls={','.join(scenes[i]) or 'none'}"
        yield "scene", f"scene{i:02}", "gap", info + " no scene interpreter", ""

    templates = Counter()
    for sprite, slot in enumerate(rom.records(0x109F0, 109, 4)):
        rom.text_ref(slot)
        template = rom.byte(0x15A69C + sprite)
        require(template < 34, "Unknown Legacy I template")
        templates[template] += 1
        targets = [s for s in steps if s["icon"] == 400 + sprite]
        has_sheet = sprite in index["actors"]
        require(not targets or has_sheet, "Missing Legacy I sheet binding")
        if has_sheet:
            folder = pack / "sprites" / f"{400 + sprite}_legacy_{sprite:03}"
            require((folder / "sprite.json").is_file() and (folder / "sheet.png").is_file(),
                    "Missing Legacy I sheet")
        status = "linked" if targets else "installed" if has_sheet else "review"
        yield "sprite", f"sprite{sprite:03}", status, f"template_index={template} converted={has_sheet}", _links(targets)
    for i, _ in enumerate(rom.records(0x6B6094, 34, 64)):
        info = f"sprite table refs={templates[i]} guided combat uses authored tactics"
        yield "enemy_template", f"template{i:02}", "gap", info, ""
    for sprite in (52, 53, 98):
        descriptor = rom.byte(0x15A709 + sprite)
        rom.pointer(0x5C0C80 + 4 * descriptor, 44)
        yield "form", f"form{sprite:03}", "review", f"sprite={sprite} descriptor={descriptor} verify appearance", ""
