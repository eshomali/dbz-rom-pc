"""Additional US Legacy I dispatch checks. No dialogue payload or code extraction."""

from collections import defaultdict

from tools.inventory.rom import require


def refs(rom, offset):
    """Every literal reference, including unaligned records. A match alone is not a caller."""
    pattern = (0x08000000 + offset).to_bytes(4, "little")
    result = set()
    pos = rom.data.find(pattern)
    while pos != -1:
        result.add(pos)
        pos = rom.data.find(pattern, pos + 1)
    return result


def scene_roots(rom):
    """There are two observed calls to C42E, both loading fixed one-byte IDs."""
    require(refs(rom, 0x622F) == {0x166AF4} and rom.half(0x6230) == 0x7900
            and rom.half(0x6234) == 0x00C0 and rom.half(0x6236) == 0x1840,
            "Changed Legacy I quest scene lookup")
    actions = refs(rom, 0x166AF0)
    quests = sorted(rom.byte(obj + 4) for obj in actions)
    require(refs(rom, 0xDCD5) == {0x543B68} and refs(rom, 0x166BE0) == {0x543B60}
            and rom.half(0xDCDC) == 0x7B60 and rom.half(0xDCE0) == 0x00C0
            and rom.half(0xDCE2) == 0x1840, "Changed Legacy I zone scene lookup")
    zone = rom.byte(0x543B68 + 13)
    require(zone == 2 and quests == [i for i in range(22) if i not in (1, 2, 13)],
            "Legacy I scene root coverage changed")
    for index in (1, 13):
        slot = 0x15A778 + 8*index
        for link in rom.indirect(slot + 4, rom.word(slot), 4):
            require(refs(rom, rom.pointer(link)) == {link}, "Unexpected standalone scene command use")
    return dict(quest_scenes=quests, zone_scenes=[zone])


def inventory(rom, targets):
    """Check quest, event-zone and scene command pointers against the whole image."""
    handlers = defaultdict(set)

    def collect(count, pointer, event_only=False):
        for link in rom.indirect(pointer, count, 4):
            command = rom.pointer(link)
            handler = rom.pointer(command)
            if not event_only or handler == 0x61B1:
                handlers[handler].add(command)

    for slot in rom.records(0x5439E0, 75, 4):
        q = rom.pointer(slot)
        for offset in (q + 4, q + 12):
            collect(rom.word(offset), offset + 4)
    for slot in rom.records(0x1CA09C, 42, 4):
        room = rom.pointer(rom.pointer(slot) + 20)
        collect(rom.word(room + 24), room + 28, True)
    for slot in rom.records(0x15A778, 22, 8):
        collect(rom.word(slot), slot + 4)
        expected = {0x6240, 0xDCEC} if slot == 0x15A778 else set()
        require(refs(rom, slot) == expected and refs(rom, rom.pointer(slot+4)) == {slot+4},
                "Unexpected Legacy I scene reference")
    require(all(refs(rom, handler) == sites for handler, sites in handlers.items()),
            "Unexpected Legacy I command record")
    require(refs(rom, 0x15BF28) == {0x53C0} and all(not refs(rom, int(t, 16)+1) for t in targets),
            "Unexpected Legacy I dispatcher pointer")
    return dict(handler_classes=len(handlers), command_records=sum(map(len, handlers.values())),
                scene_arrays=22, indirect_dispatch_literals=0, **scene_roots(rom))


def removal(rom):
    """Check the scene actor's saved handler, replacement, tick and final removal.

    The scene vtable uses offsets relative to its start, unlike the absolute
    pointers in the actor update table. CC03 installs that update table.
    """
    table = 0xEF08
    require([(table + rom.word(table + k)) & 0xFFFFFFFF for k in (8, 12, 20)] ==
            [0xC189, 0xC2B3, 0xC339], "Changed Legacy I scene actor callbacks")
    update = rom.pointer(0xCC54)
    require(rom.pointer(update + 4) == 0xCBB5 and rom.pointer(update + 12) == 0xCBDB
            and rom.half(0xCC2E) == 0x6341 and rom.half(0xCBC6) == 0x2840,
            "Changed Legacy I scene dismissal")
    require(rom.pointer(0xC4A0) == 0xC185 and rom.pointer(0x28F8) == 0x2553
            and rom.half(0xC1FE) == rom.half(0x28D6) == 0x63A0
            and rom.word(0xC184) == rom.word(0x2552) == 0x47702000,
            "Changed Legacy I scene interaction override")


def equivalent_commands(scenes):
    """A dormant sequence may repeat commands of a separately triggered scene."""
    def body(event):
        return {k: value for k, value in event.items() if k != "index"}

    same = {}
    for source, target, indices in ((1, 0, [3]), (13, 12, [50, 51, 53, 54, 55])):
        candidate = scenes[source]["events"]
        running = scenes[target]["events"]
        require([body(e) for e in candidate] == [body(running[i]) for i in indices]
                and not scenes[source]["quests"] and scenes[target]["quests"],
                "Changed Legacy I duplicate scene commands")
        same[scenes[source]["id"]] = dict(active=scenes[target]["id"], indices=indices)
    return same


def classify(conversations, scenes):
    """Partition only records outside the caller/selector/continuation closure."""
    dormant = [s["id"] for s in scenes if not s["quests"]]
    require(dormant == ["scene01", "scene13"], "Different Legacy I scene roots")
    events = scenes[20]["events"]
    spawn, dismiss = events[2], events[10]
    require(spawn["kind"] == "spawn-and-focus" and spawn["sprite"] == dismiss["sprite"] == 63
            and spawn["group"] == 48 and dismiss["handler"] == "cc03"
            and not any(e["kind"] == "dialogue" and e["group"] == 48 for e in events),
            "The scene 20 interaction lifetime changed")
    spawn["dismissed_at"] = dismiss["index"]
    counts = defaultdict(int)
    for number, group in enumerate(conversations):
        if not group["untraced"]:
            continue
        review = group["review"]
        temporary = set(review["possible_if_global_zero"])
        if temporary:
            require(number == 48 and review["scene_candidates"] == ["scene20.op02"]
                    and temporary == set(range(8)), "Unexpected Legacy I scene-only dialogue")
        reasons = {}
        for entry in group["untraced"]:
            if entry in temporary:
                cause = "actor-dismissed"
            elif group["starts"]:
                cause = "no-selector"
            else:
                cause = "no-group-root"
            reasons[entry] = cause
            counts[cause] += 1
        review["untraced_reasons"] = reasons
    return dict(dormant_scenes=dormant, excluded_by_dispatch=dict(counts),
                equivalent_commands=equivalent_commands(scenes))
