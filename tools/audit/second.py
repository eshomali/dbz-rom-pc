"""Static ALFE sources vs. the installed guided route. See docs/INVENTORY.md.

The three lists at area+24/28/32 are structural hypotheses. Keep their
records separate from verified actor placements and from playable gates.
"""

import json
from collections import Counter, defaultdict

from tools.inventory import events, legacy2
from tools.inventory.rom import BUS, require

SLOTS = ("Gohan", "Piccolo", "Vegeta", "Trunks", "Goku", "Hercule")


def _source(content, index):
    # The runtime uses the training scene in pack one instead of l2_000.
    pack, folder = ("legacy-two", f"l2_{index:03}") if index else ("legacy-one", "legacy_training")
    files = ("map.json", "objects.json", "tiles.tsj", "tiles.png", "collision.json", "source.json")
    paths = [content / pack / "maps" / folder / name for name in files]
    if not all(path.is_file() for path in paths):
        return None
    source = json.loads(paths[-1].read_bytes())
    require(source.get("index") == index and source.get("game") == 2, "wrong Legacy II area metadata")
    return source


def _xy(rom, pos):
    return [rom.half(pos), rom.half(pos + 2)]


def _anchors(steps, actors):
    """Match the first class occurrence, as in legacy/install.rs::anchor."""
    bindings = defaultdict(list)
    for step in steps:
        if step["anchor"] == "Approach":
            continue
        arg, = step["args"]
        if step["anchor"] == "Actor":
            ordinal = arg
        else:
            require(step["anchor"] == "Enemy", "unsupported Legacy II anchor")
            ordinal = next((i for i, actor in enumerate(actors) if actor.get("class") == arg), None)
        require(ordinal is not None and 0 <= ordinal < len(actors), "missing Legacy II anchor")
        bindings[ordinal].append(step["id"])
    return bindings


def _placements(rom, index, area, source, steps, encounters, class_refs, refs):
    actors = source["actors"] if source else []
    if source:
        require(len(actors) == rom.byte(area + 4), "Legacy II spawn count changed")
    anchors = _anchors(steps, actors) if source else {}
    enemies = iter(encounters)
    for i, slot in enumerate(rom.indirect(area + 20, rom.byte(area + 4), 4)):
        obj = rom.pointer(slot)
        kind = legacy2.FACTORIES[rom.pointer(obj)]
        x, y = _xy(rom, obj + (12 if kind == "enemy" else 8))
        sprite = rom.word(obj + (12 if kind == "walking_npc" else 16))
        detail = f"xy={x},{y} actor={sprite}"
        actor = actors[i] if source else {}
        match = actor.get("at") == [x, y] and actor.get("sprite") == sprite
        links = anchors.get(i, [])
        if kind == "enemy":
            enemy = next(enemies)
            cls = enemy["class"]
            match = match and actor.get("class") == cls
            class_refs[cls].append(links if match else [])
            detail += f" class={cls} death={enemy['handler']}"
            if enemy["target"] is not None:
                detail += f" target={enemy['target']:06x}"
        elif kind == "npc" and rom.word(obj + 12):
            target = rom.pointer(obj + 12)
            refs[target] += 1
            detail += f" event ref={target:06x}"
        if not match:
            status = "review" if source else "gap"
            links = []
            detail += " source metadata differs" if source else " source metadata unavailable"
        elif links:
            status = "linked"
            detail += " position anchor only"
        else:
            status = "installed"
        yield kind, f"{index:03}.{i:03}", status, detail, " ".join(links)


def _inline(rom, addr):
    sites = events.code_calls(rom, addr)
    # These are possible operations on a branch, not proof of traversal.
    moves = sum(sites[i] for i in (35, 36, 38, 39))
    return f"inline={addr:06x} calls={sites.total()} scene or warp sites={moves}"


def _level_condition(rom, pos):
    """Read the short character/level predicates only. Never execute a script."""
    # Stack instructions and native IDs from docs/INVENTORY.md.
    calls = events.code_calls(rom, pos)
    if calls[0x16] == 0:
        return None

    def take():
        nonlocal pos
        value = rom.byte(pos)
        pos += 1
        return value

    def expect(op):
        require(take() == op, "unexpected Legacy II level predicate")

    def native(index):
        expect(2)
        expect(index)

    def literal():
        op = take()
        if op == 0:
            return take()
        require(op == 1, "expected gate literal")
        number = 0
        for _ in range(5):
            part = take()
            number = number * 128 + (part & 127)
            if part < 128:
                require(number % 2 == 0, "unexpected negative gate value")
                return number // 2
        raise ValueError("bad gate literal")

    native(0x0B)  # current character
    slot = literal()
    expect(0x0B)  # equal
    require(literal() == slot and slot < len(SLOTS), "mismatched Legacy II gate character")
    native(0x16)  # level of that character
    threshold = literal()
    comparison = take()
    require(comparison in (0x0D, 0x0E), "unrecognized level comparison")
    threshold += int(comparison == 0x0D)  # integer > n is equivalent to >= n+1
    expect(4)  # and
    clear = None
    if calls[0x14]:
        clear = literal()
        native(0x14)  # story flag clear
        expect(4)
    expect(0x11)
    return slot, threshold, clear


# Mounted pairs exercised by the Windows field tests. An isolated label or
# a one-way record in the travel pack cannot establish a playable entrance.
DOORS = {55: 56, 98: 107, 173: 174, 184: 196, 317: 318}


def _doors(content):
    path = content / "legacy-travel/travel.json"
    if not path.is_file():
        return set()
    candidates = [r for r in json.loads(path.read_bytes())
                  if not r["review"] and r["condition"] is None]
    pairs = {(r["from"], r["to"]) for r in candidates}
    result = set()
    for r in candidates:
        gate = r["gate"]
        a, b = r["from"], r["to"]
        if (DOORS.get(a) == b and (b, a) in pairs and gate
                and gate["matched"] and gate["clear"] is None):
            result.add((a, gate["local"], gate["slot"], gate["level"]))
    return result


def _auxiliary(rom, index, area, zones, refs, items, links, doors):
    """Keep interpretations tentative even when the referenced target exists."""
    for i, slot in enumerate(rom.indirect(area + 16, rom.byte(area + 3), 8)):
        obj = rom.pointer(slot + 4)
        factory = rom.pointer(obj)
        detail = f"factory={factory:x} handler={rom.pointer(obj + 4):x}"
        if factory in (0xC233, 0xD9C3):
            # Both use the same handler. All (world,area) byte pairs resolve.
            target = zones.get((rom.byte(obj + 17), rom.byte(obj + 18)))
            detail += f" possible exit to area={target} rect={_xy(rom, obj + 8)}..{_xy(rom, obj + 12)}"
        elif factory == 0xD7E1:
            target = rom.pointer(obj + 16)
            refs[target] += 1
            detail += f" event ref={target:06x}"
        elif factory == 0xC2C3:
            detail += " " + _inline(rom, rom.pointer(obj + 16))
        yield "conditional", f"{index:03}.{i:03}", "review", detail, ""

    conditions = {}
    for i, slot in enumerate(rom.indirect(area + 24, rom.byte(area + 5), 4)):
        obj = rom.pointer(slot)
        handler = rom.pointer(obj + 8)
        local_id = rom.byte(obj + 4)
        detail = f"list=0x18 id={local_id} handler={handler:x}"
        if BUS <= rom.word(obj) < BUS + len(rom.data):
            result = _level_condition(rom, rom.pointer(obj))
            if result:
                require(local_id not in conditions, "ambiguous Legacy II gate condition")
                conditions[local_id] = (i, result)
                detail += f" condition={rom.pointer(obj):06x}"
        if handler == 0xF9A3:
            detail += " " + _inline(rom, rom.pointer(obj + 12))
        elif handler == 0xF9C7:
            target = rom.pointer(obj + 12)
            refs[target] += 1
            detail += f" event ref={target:06x}"
        else:
            detail += " purpose unknown"
        yield "auxiliary", f"{index:03}.{i:03}", "review", detail, ""

    for i, slot in enumerate(rom.indirect(area + 28, rom.byte(area + 6), 4)):
        obj = rom.pointer(slot)
        item = rom.word(obj + 4)
        items[item] += 1
        target = rom.pointer(obj + 20)
        if rom.pointer(obj + 16) == 0xFFE7:
            refs[target] += 1
            ref = f"event ref={target:06x}"
        else:
            ref = "event unresolved"
        detail = (f"list=0x1c possible item={item} xy={rom.word(obj + 8)},{rom.word(obj + 12)} "
                  f"handler={rom.pointer(obj + 16):x} {ref}")
        yield "pickup", f"{index:03}.{i:03}", "review", detail, ""

    # ALFE 0x0800C44C dispatches these 8-byte records. The display path at
    # 0x08010304 can show the +6 number. This does not prove enforcement.
    # Treat the links as same-area objectives only. Keep coincident entries.
    for i, pos in enumerate(rom.indirect(area + 32, rom.byte(area + 7), 8)):
        x, y = _xy(rom, pos)
        actor = rom.byte(pos + 7)
        name = SLOTS[actor] if actor < len(SLOTS) else "alternate" if actor == 255 else "unknown"
        level = rom.byte(pos + 6)
        local_id = rom.byte(pos + 4)
        detail = f"area={index} xy={x},{y} {name} "
        state = "review"
        if local_id in conditions:
            ordinal, (required, minimum, clear) = conditions.pop(local_id)
            require((required, minimum) == (actor, level), "Legacy II label and condition differ")
            detail += f"level>={minimum} auxiliary={index:03}.{ordinal:03}"
            if clear is not None:
                detail += f" flag_clear={clear}"
            if (index, local_id, required, minimum) in doors and clear is None:
                detail += f" · guided field passage to {DOORS[index]}"
                state = "installed"
            else:
                detail += " · source condition absent from guided travel"
                state = "gap"
        else:
            detail += f"label={level} slot={actor} display={rom.byte(pos + 5)} · no matching level predicate"
        yield "gate", f"{index:03}.{i:03}", state, detail, " ".join(links)
    require(not conditions, "unpaired Legacy II level condition")


def _prefixes(rom, refs, known):
    """Inspect direct references outside the strict, maximal Phase 1 runs.

    Some point at numbered steps followed by a nonzero word. Preserve only
    the prefix length. We cannot assume that it is a complete sequence.
    """
    for addr in sorted(refs.keys() - known):
        pos = addr
        count = 0
        while events.LO <= rom.word(pos) - BUS < events.HI:
            target = rom.pointer(pos)
            if rom.half(target) != count + 1:
                break
            events.step(rom, target)
            count += 1
            pos += 4
        detail = f"direct refs={refs[addr]} numbered prefix={count} zero terminator={rom.word(pos) == 0}"
        yield "event_prefix", f"{addr:06x}", "review", detail, ""


def _story(rom, journey, known):
    natives = Counter()
    for addr, classification, refs, parsed in events.lists(rom):
        if classification == "rejected":
            continue
        calls = Counter()
        for _, sites in parsed:
            calls.update(sites)
        key = f"{addr:06x}"
        detail = f"{classification} refs={refs} steps={len(parsed)} calls={calls.total()}"
        if classification != "accepted":
            yield "event_candidate", key, "review", detail, ""
            continue
        known.add(addr)
        natives.update(calls)
        # Only static counts and native IDs. Omit branch targets, operands,
        # text, and the original ordering of instructions within a step.
        yield "event", key, "review", detail, ""
        for i, (kind, sites) in enumerate(parsed, 1):
            refs = " ".join(f"{op}x{count}" for op, count in sorted(sites.items()))
            yield "event_step", f"{key}.{i:03}", "review", f"{kind} calls={sites.total()} {refs}".rstrip(), ""

    for i in range(145):
        meaning = "unnamed" if i in events.UNNAMED else "tentative" if i in events.TENTATIVE else "named"
        yield "native", f"{i:03}", "review", f"{meaning} event call sites={natives[i]}", ""

    for i, row in enumerate(rom.records(rom.pointer(0x4C80), 43, 16)):
        group = rom.word(row)
        converted = {"id": i, "category": group} in journey.get("journal", [])
        sites = [events.code_calls(rom, rom.pointer(row + k)).total() for k in (4, 8)]
        detail = f"category={group} predicate calls={sites} category index only"
        yield "journal", f"{i:02}", "installed" if converted else "review", detail, ""


def rows(rom, content, steps):
    """One stable key per structural record. Only resolved anchors count as links."""
    from .encounters import rounds
    steps = [*steps, *rounds(steps)]
    path = content / "legacy-two/journey.json"
    journey = json.loads(path.read_bytes()) if path.is_file() else {}
    doors = _doors(content)
    known = set()
    yield from _story(rom, journey, known)
    targets = defaultdict(list)
    for step in steps:
        require(0 <= step["room"] < 327, "invalid Legacy II room")
        targets[step["room"]].append(step)
    areas = rom.records(legacy2.AREAS, 327, 56)
    zones = {(rom.byte(a), rom.byte(a + 1)): i for i, a in enumerate(areas)}
    require(len(zones) == len(areas), "ambiguous Legacy II area")
    layouts = legacy2.maps(rom)
    maps = defaultdict(list)
    class_refs, items, refs = defaultdict(list), Counter(), Counter()
    for index, area in enumerate(areas):
        layout, info, encounters = legacy2.room(rom, index, area)
        require(layout in layouts, "unknown Legacy II layout")
        source = _source(content, index)
        links = list(dict.fromkeys(s["id"] for s in targets[index]))
        if source:
            require([source["zone"], source["area"]] == info["zone_area"], "Legacy II area mismatch")
            status = "linked" if links else "installed"
        else:
            status = "review" if index == 176 else "gap"
        detail = f"zone={info['zone_area']} layout={layout:06x}"
        if index == 176:
            detail += " dedicated flight scene"
        elif index == 0:
            detail += " training room supplied by first pack"
        maps[layout].append((index, status, links))
        yield "area", f"{index:03}", status, detail, " ".join(links)
        yield from _placements(rom, index, area, source, targets[index], encounters, class_refs, refs)
        yield from _auxiliary(rom, index, area, zones, refs, items, links, doors)
        for offset in (12, 36, 40, 48, 52):
            if events.LO <= rom.word(area + offset) - BUS < events.HI:
                detail = _inline(rom, rom.pointer(area + offset))
                yield "area_script", f"{index:03}.{offset:02x}", "review", "candidate " + detail, ""
    yield from _prefixes(rom, refs, known)

    for addr in sorted(layouts):
        uses = maps[addr]
        state = next((s for s in ("linked", "installed", "gap") if any(u[1] == s for u in uses)), "review")
        detail = f"areas={[u[0] for u in uses]}" if uses else "no area reference"
        yield "map", f"{addr:06x}", state, detail, " ".join(step for _, _, ids in uses for step in ids)

    for i, pos in enumerate(rom.records(0x6D56AC, 109, 24)):
        links = list(dict.fromkeys(key for ids in class_refs[i] for key in ids))
        detail = (f"placements={len(class_refs[i])} behaviour={rom.pointer(pos + 20):06x} "
                  "placement links, guided combat uses authored tactics")
        yield "enemy_class", f"{i:03}", "linked" if links else "review", detail, " ".join(links)

    # Item layout from the pinned log2-decomp tools/assets/tables.py.
    for i, pos in enumerate(rom.records(0x6ADE24, 50, 56)):
        detail = f"max count={rom.byte(pos + 3)} candidate placements={items[i]}"
        yield "item", f"{i:02}", "review", detail, ""

    for i, pos in enumerate(rom.records(0x1D9548, 6, 28)):
        yield "fighter", str(i), "review", f"{SLOTS[i]} initial form={rom.byte(pos + 8)}", ""
    for i, pos in enumerate(rom.records(0x1D967C, 22, 20)):
        actor = rom.byte(pos + 1)
        detail = f"actor={actor} listed for sheet conversion={actor in journey.get('actors', [])}"
        yield "form", f"{i:02}", "review", detail, ""

    # ALFE actor pointer table. Three null slots precede the contiguous run
    # of ROM references and the next table starts with a RAM address.
    for actor, slot in enumerate(rom.records(0x3B4E74, 157, 4)):
        if actor < 3:
            require(rom.word(slot) == 0, "unexpected reserved actor")
            continue
        descriptor = rom.pointer(slot)
        links = list(dict.fromkeys(s["id"] for s in steps if s["icon"] == 700 + actor))
        listed = actor in journey.get("actors", [])
        path = content / "legacy-two/sprites" / f"{700 + actor}_legacy_{actor:03}"
        present = listed and all((path / part).is_file() for part in ("sheet.png", "sprite.json"))
        if present:
            status = "linked" if links else "installed"
        else:
            status = "gap" if listed or links else "review"
        detail = f"descriptor={descriptor:06x} listed={listed} converted={present}"
        yield "sprite", f"sprite{actor:03}", status, detail, " ".join(links)
