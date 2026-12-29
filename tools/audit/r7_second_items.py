"""Classify the ALFE item table, physical pickups and addressed script references."""
from collections import Counter, defaultdict

from tools.inventory.rom import require
from . import r3_events, story_second

ITEMS = 0x6ADE24
NATIVES = 0x3B5D28
STATS = ("STR", "PWR", "END")
AMOUNTS = (1, 3, 5)
HANDLERS = (0xF45B, 0xF4C3, 0xF52B)
ROLES = (
    "restoration", "capsule reward",
    *(f"{stat} +{delta}" for stat in STATS for delta in AMOUNTS),
    *("health restoration",) * 3, *("energy restoration",) * 3,
    "capsule count", "music", "food", "paper", "restoration", "scouter", "order",
    "scouter part", "alternate part definition", "access card", "access card",
    "rescue group", *("Dragon Ball",) * 7, "key", "study", "rune", "city key",
    "access card", "access card", "autograph", "fish", "bait", "radar",
    *("trophy",) * 4,
)
ITEM_CALLS = {21: "count", 26: "give", 76: "consume", 77: "consume_many",
              87: "drop", 92: "drop"}


def _stat_use(rom, item, handler):
    """Check ALFE's three Q8 additions and upper clamps at the actual dispatch targets."""
    group, tier = divmod(item - 2, 3)
    require(0 <= group < 3 and handler == HANDLERS[group], "different stat use callback")
    first = 2 + 3 * group
    base = handler - 1
    # r5 = 25 << 10 = 100 << 8. r4 reads the selected fighter's stat.
    require(rom.half(base + 6) == 0x2519 and rom.half(base + 10) == 0x02AD and
            rom.half(base + 22) == 0x895C + 64 * group, "stat cap or field changed")
    # Compare each ID, take the matching immediate, shift by 8, add, store
    # and overwrite with the cap above the limit. Check the branch targets too.
    checks = {34: 0x2800 + first, 36: 0xD01C, 38: 0x2801 + first, 40: 0xD01C,
              42: 0x2802 + first, 44: 0xD100, 46: 0x2205, 48: 0x0210, 50: 0x1820,
              56: 0x8158 + 64 * group, 58: 0x42A8, 60: 0xD900, 62: 0x815D + 64 * group,
              96: 0x2201, 98: 0xE7E5, 100: 0x2203, 102: 0xE7E3}
    require(all(rom.half(base + offset) == value for offset, value in checks.items()),
            "stat item amount or clamp changed")
    return dict(stat=STATS[group], amount=AMOUNTS[tier], cap=100)


def _definitions(rom):
    # ALFE native 26 looks up a 56-byte record in the same table.
    require(rom.pointer(NATIVES + 26 * 4) == 0x96AB and rom.half(0x96AE) == 0x4A62
            and rom.pointer(0x9838) == ITEMS, "changed item lookup")
    text = rom.pointer(0x4C98)
    result = []
    for item, pos in enumerate(rom.records(ITEMS, 50, 56)):
        use = rom.pointer(pos + 48) if rom.word(pos + 48) else None
        field = rom.pointer(pos + 52)
        require(field == (0xF441 if item >= 46 else 0xF3F1), "unexpected field callback")
        capacity = rom.byte(pos + 3)
        maximum = {0: 3, 17: 25, 21: 99, 28: 7, 43: 3}.get(item, 99 if 2 <= item <= 16 else 1)
        require(maximum == capacity, "changed inventory capacity")
        row = dict(item=item, role=ROLES[item], capacity=capacity, use=use, field=field,
                   pickups=[], sites=[])
        if item < 46:
            for offset in (4, 6):
                rom.text_ref(text + 4 * rom.half(pos + offset))
        if 2 <= item <= 10:
            row["effect"] = _stat_use(rom, item, use)
            label = rom.pointer(text + 4 * rom.half(pos + 4))
            require(row["effect"]["stat"].encode() in rom.data[label:label+11].upper(),
                    "wrong attribute family")
        else:
            callback = {0: 0xF6E9, 1: 0xF73D, 18: 0xF72D, 21: 0xF593}.get(item)
            require(use == (0xF593 if 11 <= item <= 13 else 0xF639 if 14 <= item <= 16 else callback),
                    "unexpected use handler")
        result.append(row)
    return result


def _calls(definitions, lists, inline, areas):
    """The argument to 127 indexes a room's *list*, never an item ID."""
    counts, slots = Counter(), {}
    owners = defaultdict(list)
    for room in areas:
        for offset, script in room["scripts"].items():
            owners[script].append(dict(area=room["index"], field=int(offset)))
        for obj in room["objects"]:
            origin = dict(area=room["index"], kind=obj["kind"], slot=obj["index"])
            if "script" in obj:
                owners[obj["script"]].append(origin)
            if "script" in obj["condition"]:
                owners[obj["condition"]["script"]].append(dict(origin, predicate=True))

    def collect(script, location):
        for op in script["calls"]:
            native = op["native"]
            if native not in ITEM_CALLS and native != 127:
                continue
            require(len(op["operands"]) == 1, "ambiguous item operand")
            args, = op["operands"]
            require(len(args) == (2 if native == 77 else 1) and all(type(v) is int for v in args),
                    "nonliteral item operand")
            counts[native] += 1
            if native == 127:
                require("script" in location and location["script"] not in slots,
                        "new indexed drop path")
                slots[location["script"]] = args[0]
            else:
                require(0 <= args[0] < len(definitions), "unknown item ID")
                definitions[args[0]]["sites"].append(dict(location, native=native, at=op["at"],
                    operation=ITEM_CALLS[native], count=args[1] if native == 77 else 1))

    for event in lists:
        for step in event["steps"]:
            if "calls" in step:
                collect(step, dict(event=event["base"], step=step["slot"] + 1, origins=event["origins"]))
    for script in inline:
        addr = script["address"]
        require(owners[addr], "unowned ALFE inline script")
        collect(script, dict(script=addr))
    require(counts == {21: 77, 26: 37, 76: 20, 77: 2, 87: 179, 92: 14, 127: 5},
            "changed ALFE inventory sites")
    used = {site["script"] for row in definitions for site in row["sites"] if "script" in site}
    return slots, counts, {key: owners[key] for key in sorted(used)}


def _fixed(rom, obj):
    cond = obj["condition"]
    if "script" in cond:
        ops = list(story_second.instructions_at(rom, cond["script"]))
        require(len(ops) in (3, 6), "unreviewed placement predicate")
        flag = ops[-3 if len(ops) == 3 else -4][1]
        gate = [] if len(ops) == 3 else [(0, 158), (2, 19)]
        require(ops == gate + [(0, flag), (2, 20)] + ([(4, None)] if gate else []) + [(17, None)],
                "unexpected placement gate")
    else:
        require("clear" in cond, "unknown pickup flag")
        flag = cond["clear"]
    if "event" not in obj:
        require(obj["item"] == 17 and obj["handler"] == 0xFFC1, "unexpected pickup without event")
        return flag, "alias"
    event = obj["event"]
    first = rom.pointer(event)
    step = 1 if rom.byte(first + 2) == 0 else 2
    require((flag,) in story_second._arguments(rom, event, step, 27), "pickup never writes its own flag")
    return flag, ("stat" if 2 <= obj["item"] <= 10 else
                  "ball" if 29 <= obj["item"] <= 35 else "trophy" if 46 <= obj["item"] <= 49 else
                  {17: "capsule", 37: "book"}[obj["item"]])


def link_drop(rows, slot):
    """Keep an out-of-bounds index distinct from a fish or a duplicate capsule."""
    if slot >= len(rows):
        return None
    require(slot >= 0 and rows[slot]["slot"] == slot, "bad local drop index")
    return rows[slot]


def _pickups(rom, areas, definitions, slots):
    # Native 127 passes its sole operand as r1 to 0xC718, which compares
    # against area+6 and indexes the array at area+28 in four-byte steps.
    require(rom.pointer(NATIVES + 127 * 4) == 0xABD7 and
            (rom.half(0xABFA), rom.half(0xABFC)) == (0xF001, 0xFD8D) and
            all(rom.half(0xC71C + 2*i) == word for i, word in enumerate(
                (0x7983, 0x428B, 0xDD0A, 0x69C0, 0x0089, 0x5841))), "changed indexed drop dispatch")
    pickups, resolved = [], []
    for room in areas:
        area = room["index"]
        rows = []
        for obj in room["objects"]:
            if obj["kind"] != "pickup":
                continue
            pos, slot, item = obj["at_source"], obj["index"], obj["item"]
            xy = [rom.word(pos + 8), rom.word(pos + 12)]
            require(slot == len(rows) and 0 <= item < len(definitions), "invalid pickup reference")
            if obj["condition"] == {"constant": False}:
                require(xy == [0, 0] and (item == 43 or (area, item) in ((172, 7), (322, 4))),
                        "unknown hidden pickup")
                flag = 190 if area == 322 else None
                if flag:
                    require((190,) in story_second._arguments(rom, obj["event"], 2, 27),
                            "hidden strength reward lost its flag")
                role = "fish" if item == 43 else "enemy_stat"
            else:
                require(xy != [0, 0], "missing physical pickup position")
                flag, role = _fixed(rom, obj)
            rows.append(dict(area=area, slot=slot, item=item, flag=flag, role=role, xy=xy,
                             condition=obj["condition"], event=obj.get("event")))
            definitions[item]["pickups"].append([area, slot])
        pickups.extend(rows)
        for obj in room["objects"]:
            if obj.get("script") not in slots:
                continue
            require(obj["kind"] == "enemy", "new indexed pickup caller")
            slot = slots[obj["script"]]
            target = link_drop(rows, slot)
            resolved.append(dict(area=area, enemy_slot=obj["index"], enemy_class=obj["enemy_class"],
                                 script=obj["script"], slot=slot, item=target["item"] if target else None))
    require(Counter(p["role"] for p in pickups) ==
            dict(stat=26, capsule=22, alias=4, ball=6, book=1, trophy=4, fish=16, enemy_stat=2),
            "unexpected physical pickup groups")
    require(Counter((p["area"], p["item"]) for p in resolved if p["item"] != 43) ==
            {(102, 17): 1, (172, 7): 1, (316, None): 3, (322, 4): 1} and len(resolved) == 117,
            "changed hidden pickup dispatch")
    return pickups, resolved


def _stat_locations(rom, areas, pickups):
    rows = [dict(flag=p["flag"], area=p["area"], xy=p["xy"], item=p["item"], kind="field")
            for p in pickups if p["role"] == "stat"]
    for area, index, item, flag in ((103, 5, 2, 265), (119, 1, 9, 263)):
        trigger, = [o for o in areas[area]["objects"] if o["kind"] == "conditional" and o["index"] == index]
        event = trigger["event"]
        require(trigger["condition"] == {"clear": flag} and
                story_second._arguments(rom, event, 1, 26) == [(item,)] and
                story_second._arguments(rom, event, 3, 27) == [(flag,)], "stat trigger changed")
        x, y, r, b = trigger["rect"]
        rows.append(dict(flag=flag, area=area, xy=[(x+r)//2, (y+b)//2], item=item,
                         kind="trigger", rect=trigger["rect"]))
    require(sorted(r["flag"] for r in rows) == list(range(244, 272)), "incomplete stat pickup flags")
    return sorted(rows, key=lambda r: r["flag"])


def inventory(rom, areas, inline):
    known, excluded, _, _ = r3_events._historical(rom)
    events, _ = r3_events._events(rom, known, excluded, areas)
    require(len(events) == 376 and len(inline) == 477, "changed script coverage")
    definitions = _definitions(rom)
    slots, counts, owners = _calls(definitions, events, inline, areas)
    pickups, resolved = _pickups(rom, areas, definitions, slots)
    require([d["item"] for d in definitions if not d["pickups"] and not d["sites"]] == [25, 28, 38],
            "changed unreferenced definitions")
    return dict(definitions=definitions, pickups=pickups, indexed_drops=resolved, call_sites=counts,
                inline_owners=owners,
                stat_locations=_stat_locations(rom, areas, pickups))
