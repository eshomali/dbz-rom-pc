"""Read-only ALFE event, object and scene audit. See docs/R3_EVENTS.md."""
from collections import Counter, defaultdict
import json
import struct

from tools.inventory import events, legacy2
from tools.inventory.rom import BUS, require
from . import r2_variants, r3_source_ii, route, second, story_second

SPECIAL = 0x3B8140
# Categories describe what needs review. The original name table is tentative
# for a subset of these. No flag or actor name implies that an effect fired.
EFFECTS = {
    "party": {11, 22, 70, 73, 79, 80, 81, 82, 83, 91, 98, 115, 116, 126},
    "story": {19, 20, 21, 23, 26, 27, 28, 76, 77, 97, 113, 114, 125, 128, 129, 141, 139},
    "world": {8, 9, 10, 29, 30, 34, 35, 36, 37, 38, 39, 71, 72, 74, 101, 102, 103, 117, 118, 122, 123, 124},
    "control": {51, 52, 60, 62, 63, 64, 67, 84, 85, 86, 87, 88, 90, 92, 104, 109, 110, 127, 130, 137, 138, 140, 142},
}
FOCUS = set.union(*EFFECTS.values()) | events.TENTATIVE

# ALFE VM stack effects, by number of inputs. Only function returns used in
# control flow are propagated. A change to an unreviewed operation fails here.
ARGS = (
    {*range(17), 34, 37, 45, 48, 50, 63, 64, 67, 74, 75, 88, 97,
     113, 114, 116, 119, 122, 123, 125, 126, 129, 130, 131, 132, 133, 138},
    {*range(17, 23), *range(24, 31), 33, *range(40, 45), 46, 47, 49, 52,
     60, 68, 69, 70, 76, 79, 80, 81, 82, 84, 85, 86, 87, 91, 92, 93, 95, *range(105, 109),
     115, 127, 139, 141, 143},
    {23, 32, 55, 56, 57, 58, 65, 73, 77, 78, 83, 98, 101, 102, 104, 109, 110,
     111, 112, 121, 128, 137, 140, 144},
    {31, 51, 53, 54, 62, 90, 94, 96, 100, 124, 134, 142},
    {71, 72, 89, 99, 103, 117, 118, 136},
    {35, 36, 38, 39, 135},
)
WIDTH = {native: n for n, group in enumerate(ARGS) for native in group}
RESULT = {*range(24), 75, 105, 106, 107, 108, 126, 129, 131, 132, 133, 143}


def _program(image, start):
    """Index by absolute offset so jumping over another call cannot attach its arguments."""
    counts = events.code_calls(image, start)
    code, pos, end = {}, start, start
    while True:
        at, op = pos, image.byte(pos)
        pos += 1
        arg = None
        if op in (1, 29):
            n = image.byte(pos) if op == 29 else 1
            pos += int(op == 29)
            vals = []
            for _ in range(n):
                val, pos = story_second._number(image, pos)
                vals.append(val)
            arg = tuple(vals)
        elif op in (0, 2, 3, 18, 19, 28) or 21 <= op <= 26:
            arg = image.byte(pos)
            pos += 1
            if op in (18, 19, 28):
                arg = pos + (-arg if op == 28 else arg)
                end = max(end, arg)
        code[at] = (op, arg, pos)
        if op == 17 and pos > end:
            require(Counter(k for op, k, _ in code.values() if op == 2) == counts,
                    "inconsistent ALFE instruction boundaries")
            return code


def _paths(code):
    """Over-approximate branches. None means data from runtime, never assume its truth."""
    pending = [(min(code), ())]
    seen, returns, operands = set(), set(), defaultdict(set)
    while pending:
        pc, incoming = pending.pop()
        if (pc, incoming) in seen:
            continue
        require(len(seen) < 16384 and len(incoming) <= 16, "unbounded ALFE stack analysis")
        seen.add((pc, incoming))
        stack = list(incoming)
        op, arg, after = code[pc]
        if op == 0:
            stack.append(arg)
        elif op in (1, 29):
            stack.extend(arg)
        elif op == 2:
            require(arg in WIDTH and len(stack) >= WIDTH[arg], f"unsupported ALFE native stack at {pc:x}")
            values = tuple(stack.pop() for _ in range(WIDTH[arg]))[::-1]
            if arg in FOCUS:
                operands[pc].add(values)
            if arg == 17 and values[0] is not None and 0 < values[0] <= 32:
                pending.extend((after, (*stack, n)) for n in range(values[0]))
                continue
            if arg in RESULT:
                stack.append(None)
        elif op in (3, 20, 27, 19):
            require(stack, "missing ALFE branch or variable operand")
            stack.pop()
            if op == 19:
                pending.append((arg, tuple(stack)))
        elif op in (18, 28):
            pending.append((arg, tuple(stack)))
            if op == 18:
                continue
        elif op in (22, 23, 25, 26):
            stack.append(None)
        elif op == 6:
            require(stack, "missing ALFE unary operand")
            stack[-1] = None
        elif op in (4, 5) or 7 <= op <= 16:
            require(len(stack) >= 2, "missing ALFE binary operands")
            right, left = stack.pop(), stack.pop()
            # Small additions to a random index select dialogue branches.
            if op in (7, 9) and None not in (left, right):
                value = left + right if op == 7 else left * right
                stack.append(value if 0 <= value <= 65535 else None)
            else:
                stack.append(None)
        elif op == 17:
            returns.add(tuple(stack))
            continue
        else:
            require(op in (21, 24), "unhandled ALFE opcode")
        pending.append((after, tuple(stack)))
    return returns, operands


def _script(image, start, cursor=None):
    code = _program(image, start)
    returns, operands = _paths(code)
    row = dict(address=start, calls=[])
    for at, (op, native, _) in code.items():
        if op != 2:
            continue
        site = dict(at=at, native=native)
        if native in FOCUS:
            site["operands"] = sorted(operands[at], key=str)
        row["calls"].append(site)
    if cursor is not None:
        # ALFE 0xB1D2 only overrides the already installed header if one
        # value is left on the stack. Multi-value returns keep the header.
        indexes = {stack[0] if len(stack) == 1 else cursor for stack in returns}
        row["next"] = sorted(v for v in indexes if v is not None)
        if None in indexes:
            row["dynamic"] = True
    return row


def _step(image, at):
    kind, totals = events.step(image, at)
    row = dict(header=at, kind=kind, cursor=image.half(at))
    if kind == "redirect":
        row["redirect"] = image.pointer(at + 4)
    else:
        row["next"] = [row["cursor"]]
        if kind in ("code", "format", "compressed_format"):
            pos = at + 3 if kind == "code" else at + 8 if kind == "format" else image.pointer(at + 4)
            row.update(_script(image, pos, row["cursor"] if kind == "code" else None))
            require(Counter(c["native"] for c in row["calls"]) == totals, "ALFE step totals changed")
    return row


def _trace(image, base):
    """Follow the dispatcher at ALFE 0xB558. Never linearly scan past a pause."""
    steps, pauses, todo = {}, {}, [0]
    while todo:
        i = todo.pop()
        if i in steps or i in pauses:
            continue
        require(0 <= i < 1024, "out-of-range ALFE event cursor")
        slot = base + 4 * i
        raw = image.word(slot)
        if raw < 65536:
            pauses[i] = raw
            todo.append(raw)
            continue
        row = _step(image, image.pointer(slot))
        steps[i] = row
        todo.extend(row.get("next", []))
    return steps, pauses


def _condition(image, position):
    raw = image.word(position)
    if raw <= 1:
        return {"constant": raw == 0}
    mode = raw >> 16
    if mode in (1, 2, 3):
        return {("set", "clear", "consume")[mode - 1]: raw & 65535}
    return {"script": image.pointer(position)}


def _actor(image, obj, installed, training):
    p, w = image.pointer, image.word
    role = legacy2.FACTORIES[p(obj)]
    sprite = w(obj + (12 if role == "walking_npc" else 16))
    at = second._xy(image, obj + (12 if role == "enemy" else 8))
    expected = "walker" if role == "walking_npc" else role
    require(installed["sprite"] == sprite and installed["at"] == at
            and installed.get("kind") == (None if training else expected),
            "installed ALFE actor differs")
    row = dict(kind=role, sprite=sprite, at=at)
    if role == "npc" and w(obj + 12):
        row["event_pointer"] = obj + 12
    if role == "enemy":
        require(installed["class"] == w(obj + 8), "wrong ALFE class")
        node = p(obj + 20)
        handler = p(node)
        row.update(enemy_class=w(obj + 8), death_handler=handler)
        if handler == 0x106B3:
            row["event_pointer"] = node + 4
        elif handler == 0x1069B:
            row["script"] = p(node + 4)
        else:
            require(handler == 0x10699 and image.half(handler - 1) == 0x4770,
                    "unreviewed ALFE death callback")
    return row


def _object(image, field, obj):
    p = image.pointer
    if field == 16:
        factory = p(obj)
        role = {0xC233: "door", 0xD9C3: "edge", 0xD7E1: "sequence", 0xC2C3: "inline",
                0x10AC7: "save_control", 0x191CB: "modal_control", 0x1A6B3: "flight"}[factory]
        row = dict(kind="conditional", factory=factory, role=role, handler=p(obj + 4),
                   rect=struct.unpack_from("<4h", image.data, obj + 8))
        if role in ("door", "edge"):
            row.update(zone=(image.byte(obj + 17), image.byte(obj + 18)),
                       arrival=image.byte(obj + 19), landing=second._xy(image, obj + 20))
        elif role == "sequence":
            row["event_pointer"] = obj + 16
        elif role == "inline":
            row["script"] = p(obj + 16)
        return row
    if field == 24:
        handler = p(obj + 8)
        row = dict(kind="auxiliary", local=image.byte(obj + 4), handler=handler)
        if handler == 0xF9A3:
            row["script"] = p(obj + 12)
        elif handler == 0xF9C7:
            row["event_pointer"] = obj + 12
        else:
            require(handler == 0xF9A1 and image.half(handler - 1) == 0x4770,
                    "unreviewed ALFE auxiliary handler")
        return row
    handler = p(obj + 16)
    row = dict(kind="pickup", item=image.word(obj + 4), handler=handler)
    if handler == 0xFFE7:
        row["event_pointer"] = obj + 20
    else:
        require(handler == 0xFFC1 and image.half(handler - 1) == 0x4770,
                "unreviewed ALFE pickup callback")
    return row


def _areas(image, content, lines):
    p, b, w = image.pointer, image.byte, image.word
    variants = r2_variants.inspect(image)
    areas = image.records(legacy2.AREAS, 327, 56)
    zones = {(b(a), b(a + 1)): i for i, a in enumerate(areas)}
    travel = json.loads((content / "legacy-travel/travel.json").read_bytes())
    doors = Counter((d["from"], d["to"], tuple(d["rect"]), tuple(d["at"]), d["arrival"],
                     d["condition"]) for d in travel if d["condition"] is not None)
    sources = json.loads((content / "legacy-two/journey.json").read_bytes())["areas"]
    require(len(sources) == len(areas) == len(zones), "incomplete ALFE area index")
    result, scripts = [], set()
    for i, a in enumerate(areas):
        src = second._source(content, i)
        require((src is None) == (i == 176), "missing ALFE source metadata")
        require(sources[i] == dict(index=i, zone=b(a), area=b(a + 1), field=i != 176),
                "wrong ALFE field index")
        if src:
            require((src["zone"], src["area"]) == (b(a), b(a + 1))
                    and len(src["actors"]) == b(a + 4)
                    and (not i or src["conditional_count"] == b(a + 3)),
                    "wrong ALFE actor or conditional count")
        if i in variants:
            path = content / f"legacy-travel/maps/l2_{i:03}_late/source.json"
            require(json.loads(path.read_bytes()) == src, "ALFE secondary actor set differs")
        area_scripts = {str(f): p(a + f) for f in (12, 36, 40, 48, 52)
                        if events.LO <= w(a + f) - BUS < events.HI}
        scripts.update(area_scripts.values())
        rows = []
        for field in (16, 20, 24, 28):
            slots = image.indirect(a + field, b(a + field // 4 - 1), 8 if field == 16 else 4)
            for n, slot in enumerate(slots):
                obj = p(slot + 4 if field == 16 else slot)
                condition = _condition(image, slot if field == 16 else obj + (4 if field == 20 else 0))
                row = (_actor(image, obj, src["actors"][n], i == 0) if field == 20
                       else _object(image, field, obj))
                row.update(index=n, at_source=obj, condition=condition)
                if "event_pointer" in row:
                    row["event"] = p(row["event_pointer"])
                if "script" in condition:
                    scripts.add(condition["script"])
                if "script" in row:
                    scripts.add(row["script"])
                if "zone" in row:
                    dest = zones[row["zone"]]
                    key = (i, dest, row["rect"], tuple(row["landing"]), row["arrival"], w(slot))
                    require(doors[key] > 0, "ALFE conditional exit or landing differs")
                    doors[key] -= 1
                    row["destination"] = dest
                rows.append(row)
        if i == 0:
            require(src["entry_event"] == rows[0]["event"] and src["talk_event"] == rows[1]["event"],
                    "ALFE training callback changed")
        labels = []
        for slot in image.indirect(a + 32, b(a + 7), 8):
            key = b(slot + 4)
            label = dict(local=key, level=b(slot + 6), actor=b(slot + 7))
            for row in rows:
                if row.get("local") != key or "script" not in row["condition"]:
                    continue
                gate = second._level_condition(image, row["condition"]["script"])
                if gate:
                    require("auxiliary" not in label and gate[:2] == (label["actor"], label["level"]),
                            "ALFE door predicate mismatch")
                    label.update(auxiliary=row["index"], clear=gate[2])
            labels.append(label)
        result.append(dict(index=i, layouts=legacy2.scene_layouts(image, a), scripts=area_scripts,
                           objects=rows, labels=labels, objectives=[]))
    require(not any(doors.values()), "unmatched conditional doors")
    goals = {g["id"]: g for g in route.read_routes()["legacy2"]}
    for line in lines:
        if not line.startswith("R3 step "):
            continue
        visit = json.loads(line[8:])
        if visit["route"] not in ("full", "direct", "deferred") or not visit["id"].startswith("ii."):
            continue
        goal = goals.get(visit["id"])
        require(goal and (goal["room"], goal["icon"]) == (visit["room"], visit["icon"]),
                "wrong guided objective or icon in ALFE area")
        result[goal["room"]]["objectives"].append({k: visit[k] for k in ("id", "route", "leader")})
    return result, [_script(image, addr) for addr in sorted(scripts)]


# Matched ALFE Thumb literal loads. Four pass r1 to the event constructor
# directly. Two install the pointer into a local object first.
ENGINE = (0x32E8, 0x3DAA, 0x863A, 0x867C, 0xF744, 0x10A92)


def _origins(image, areas):
    links = defaultdict(list)
    for area in areas:
        for row in area["objects"]:
            if "event" in row:
                links[row["event"]].append(dict(kind=row["kind"], area=area["index"],
                                                index=row["index"], pointer=row["event_pointer"]))
    for pc in ENGINE:
        require(image.half(pc) >> 11 == 9, "expected ALFE literal load")
        literal = (pc & ~3) + 4 + 4 * image.byte(pc)
        links[image.pointer(literal)].append(dict(kind="engine", load=pc, pointer=literal))
    return links


def _historical(image):
    # The map-bit lookup at 0x41A6 indexes this directory. Its first member
    # is a compressed block pointer, sometimes followed by a zero word.
    require(image.pointer(0x4210) == 0x6F6D8C and image.word(0x6F6D8C) == 68,
            "changed ALFE map state directory")
    directory = {image.pointer(v): v for v in image.indirect(0x6F6D90, 68, 4)}
    icons = {item + 36 for item in image.records(0x6ADE24, 50, 56)}
    layer = image.pointer(legacy2.scene_layouts(image, legacy2.AREAS + 53 * 56)[0] + 36)
    known, excluded, counts, types = {}, [], Counter(), Counter()
    for base, kind, incoming, parsed in events.lists(image):
        if kind == "rejected":
            continue
        if kind == "accepted":
            for label, calls in parsed:
                types[label] += 1
                counts.update(calls)
            if base not in directory:
                known[base] = parsed
                continue
            source = "map_state_directory"
            require(incoming == 1 and image.word(base + 20) == 1, "unexpected ALFE map reference")
            image.pointer(base + 24)
        elif kind == "unlabelled":
            require(base == SPECIAL and len(parsed) == 26 and incoming == 2, "new ALFE candidate")
            continue
        elif base in icons:
            source = "item_descriptor"
        else:
            require(base == layer + 24, "unknown ALFE candidate")
            source = "area_53_background"
        block = image.pointer(base)
        require(len(parsed) == 1 and image.word(block) == 1 and image.half(block + 10) == 0x2000
                and image.word(block + 4) % 32 == 0, "unrecognized ALFE compressed data")
        excluded.append(dict(base=base, historical=kind, owner=source, directory_slot=directory.get(base),
                             block=block, apparent_calls=dict(parsed[0][1])))
    return known, excluded, counts, types


def _events(image, known, excluded, areas):
    links = _origins(image, areas)
    lists, totals = [], defaultdict(Counter)
    bases = set(known) | set(links) | {SPECIAL}
    for base in sorted(bases):
        seq, pauses = _trace(image, base)
        require(seq and not any(t.get("dynamic") for t in seq.values()), "unresolved ALFE cursor")
        prefix = 0
        while prefix in seq and seq[prefix]["cursor"] == prefix + 1:
            prefix += 1
        if base in known:
            group = "known"
            require(prefix == len(known[base]), "incorrect ALFE historical prefix")
            for i, (label, sites) in enumerate(known[base]):
                require(seq[i]["kind"] == label and
                        Counter(c["native"] for c in seq[i].get("calls", [])) == sites,
                        "wrong ALFE historical step")
        elif base == SPECIAL:
            group = "unlabelled"
        elif all(origin["kind"] == "enemy" for origin in links[base]):
            group = "death"
        else:
            group = "additional"
        # A typed slot within the span is evidence even when no static edge
        # from cursor zero targets it. Keep these apart from traced calls.
        detached = []
        for i in sorted(set(range(max(seq.keys() | pauses.keys()))) - seq.keys() - pauses.keys()):
            slot = base + i * 4
            if image.word(slot) >= 65536:
                detached.append(dict(slot=i, **_step(image, image.pointer(slot))))
        for i, step in seq.items():
            if "redirect" in step:
                dest = step["redirect"]
                require(dest in bases, "unaccounted ALFE redirection")
                links[dest].append(dict(kind="redirect", source=base, index=i, pointer=step["header"] + 4))
        totals[group].update(lists=1, steps=len(seq), prefix=prefix, pauses=len(pauses),
                             detached=len(detached), calls=sum(len(t.get("calls", [])) for t in seq.values()))
        lists.append(dict(base=base, group=group, prefix=prefix, origins=links[base],
                          steps=[dict(slot=i, **seq[i]) for i in sorted(seq)],
                          pauses=sorted(pauses.items()), detached=detached))
    # Verify each incoming pointer, including ones outside the area tables.
    aligned = defaultdict(set)
    targets = bases | {x["base"] for x in excluded}
    for i, (raw,) in enumerate(struct.iter_unpack("<I", image.data)):
        if raw - BUS in targets:
            aligned[raw - BUS].add(4 * i)
    for base in bases:
        require(links[base] and aligned[base] == {o["pointer"] for o in links[base]},
                "unbound ALFE list reference")
    for x in excluded:
        ptr = x["directory_slot"]
        require(aligned[x["base"]] == ({ptr} if ptr is not None else set()),
                "additional ALFE candidate reference")
    require({(o["source"], o["index"]) for o in links[SPECIAL]} == {(0x3C4E98, 29), (0x3DD044, 88)},
            "unverified ALFE redirect caller")
    return lists, dict(totals)

def _branch(image, pc):
    """Resolve the signed displacement of a pair of Thumb BL halfwords."""
    high, low = image.half(pc), image.half(pc + 2)
    require((high >> 11, low >> 11) == (30, 31), "unexpected ALFE call")
    displacement = ((high & 2047) << 12) | ((low & 2047) << 1)
    if displacement & (1 << 22):
        displacement -= 1 << 23
    return image.span(pc + 4 + displacement, 2)


def _controls(image, areas):
    """Follow factories through the virtual entry, save path and confirmation."""
    for literal, table, handler in ((0x10AE8, 0x23BCC, 0x109EC), (0x191EC, 0x2517C, 0x1915C)):
        offset = struct.unpack_from("<i", image.data, table + 4)[0]
        require(image.pointer(literal) == table and table + offset == handler + 1,
                "unexpected ALFE field control")
    calls = {0x109F8: 0x3E00, 0x10A0C: 0x112C0, 0x10A7C: 0x4030,
             0x4096: 0x214C4, 0x10A94: 0xB4AE, 0x1919C: 0x19204}
    require(all(_branch(image, pc) == target for pc, target in calls.items())
            and image.pointer(0x10AF8) == 0x3B6428, "wrong ALFE save path")
    pads, modal = [], []
    for area in areas:
        for item in area["objects"]:
            if item.get("role") == "save_control":
                condition = item["condition"]
                if area["index"] == 252:
                    predicate = list(story_second.instructions_at(image, condition["script"]))
                    require(predicate == [(0, 114), (2, 20), (0, 115), (2, 20), (4, None),
                                          (0, 116), (2, 20), (4, None), (17, None)],
                            "wrong ALFE save condition")
                    item["requires_clear"] = [114, 115, 116]
                else:
                    require(condition == {"constant": True}, "unexpected conditional ALFE save")
                item.update(callback=0x109EC, confirmation=0x3B6428)
                pads.append(area["index"])
            elif item.get("role") == "modal_control":
                item.update(callback=0x1915C)
                modal.append(area["index"])
    require(len(set(pads)) == len(pads) == 30 and 252 in pads and modal == [150],
            "incomplete ALFE field controls")
    return dict(save_areas=pads, conditional_save=252, modal_areas=modal)


# Low-level descriptions. The visible intention of the operation stays
# tentative even when a bit write or queue target is unambiguous.
REVIEW = {
    29: (0x9740, "message 4 with odd payload"),
    30: (0x975E, "message 4 with even payload"),
    45: (0x9BE4, "object palette copy"),
    54: (0x9E30, "actor movement queue 24864"),
    60: (0xA09A, "actor queue 25258"),
    78: (0x9688, "layer adjustment via 62C0"),
    80: (0xAA10, "set character mask 2"),
    81: (0xAA34, "clear character mask 2"),
    82: (0xAA58, "set character mask 32"),
    85: (0xAB1A, "controller 104C0 with defaults"),
    86: (0xAB82, "state byte 1 mask 2 via 40AA"),
    88: (0xAC00, "broadcast message 16"),
    89: (0x9D94, "actor pair via 1094C"),
    90: (0xAB44, "controller 104C0 with operands"),
    93: (0xA49A, "actor effect queue 24BF0"),
    94: (0xA526, "offset actor effect queue 24BF0"),
    95: (0xA572, "actor queue 24DD0"),
    96: (0xA158, "two-actor queue 25514"),
    97: (0xA3E8, "scene teardown"),
    99: (0xA210, "coordinate queue 24A50"),
    100: (0xA4DA, "coordinate effect queue 25230"),
    123: (0xAEE4, "write 1 to map state +12"),
    126: (0xAF72, "read bit zero of current form"),
    137: (0xA3A2, "timed actor queue 2521C"),
}


def _operations(image, historical, lists, inline):
    require(REVIEW.keys() == (historical.keys() & events.TENTATIVE) | events.UNNAMED,
            "changed ALFE review set")
    operations = []
    for native, slot in enumerate(image.records(0x3B5D28, 145, 4)):
        entry = image.pointer(slot) - 1
        item = dict(native=native, handler=entry, historical=historical[native], counts=Counter(),
                    focus=next((k for k, ids in EFFECTS.items() if native in ids), None))
        if native in REVIEW:
            require(REVIEW[native][0] == entry, "ALFE review points at a different function")
            item.update(effect=REVIEW[native][1], sites=[])
        operations.append(item)

    def count(group, step, base=None):
        for site in step.get("calls", []):
            op = operations[site["native"]]
            op["counts"][group] += 1
            if "sites" in op:
                op["sites"].append(dict(base=base, group=group, slot=step.get("slot"), at=site["at"],
                                        operands=site.get("operands")))

    for event in lists:
        for step in event["steps"]:
            count(event["group"], step, event["base"])
        for step in event["detached"]:
            count("detached", step, event["base"])
    for script in inline:
        count("inline", script)
    require(operations[122]["handler"] == 0xAED8 and operations[122]["counts"] == {"inline": 6},
            "wrong ALFE paired map toggle")
    for native, expected in ((82, [(0,), (1,), (2,), (3,), (3,), (4,)]),
                             (123, [()] * 5), (137, [(0, 140), (28, 140)])):
        sites = operations[native]["sites"]
        require(len(sites) == len(expected) and
                Counter(v for site in sites for v in site["operands"]) == Counter(expected),
                "unaccounted ALFE character, map or actor operation")
    return operations


def audit(image, content, lines):
    """Produce a private, JSON-serializable ledger. No gameplay parity claim."""
    areas, inline = _areas(image, content, lines)
    controls = _controls(image, areas)
    known, excluded, calls, types = _historical(image)
    lists, cohorts = _events(image, known, excluded, areas)
    dialogue = r3_source_ii.dialogue(image, lists)
    operations = _operations(image, calls, lists, inline)
    objects = Counter(o["kind"] for a in areas for o in a["objects"])
    require(objects == dict(npc=245, walking_npc=197, conditional=447, auxiliary=348,
                            enemy=666, pickup=81), "incomplete ALFE object ledger")
    labels = [gate for a in areas for gate in a["labels"]]
    gates = sum("auxiliary" in gate for gate in labels)
    require(len(labels) == 22 and gates == 19, "changed ALFE gate evidence")
    require({name: (c["lists"], c["prefix"], c["steps"], c["calls"]) for name, c in cohorts.items()} == {
        "known": (250, 1770, 2013, 4386), "additional": (121, 522, 1193, 1449),
        "death": (4, 83, 89, 455), "unlabelled": (1, 26, 26, 146),
    }, "incomplete ALFE event graph")
    discarded = Counter(x["owner"] for x in excluded)
    require(discarded == {"map_state_directory": 41, "item_descriptor": 6, "area_53_background": 1}
            and types.total() == 1811 and calls.total() == 4155 and len(calls) == 96,
            "missing historical ALFE evidence")
    historical = dict(lists=len(known) + discarded["map_state_directory"], steps=types.total(),
                      kinds=types, calls=calls.total(), tentative=sum(calls[i] for i in events.TENTATIVE),
                      unnamed=sum(calls[i] for i in events.UNNAMED))
    return dict(historical=historical, cohorts=cohorts, objects=objects, labels=len(labels), predicates=gates,
                original_execution=False, dialogue=dialogue, excluded=excluded, operations=operations,
                lists=lists, areas=areas,
                inline=inline, controls=controls, objective_visits=sum(len(a["objectives"]) for a in areas))
