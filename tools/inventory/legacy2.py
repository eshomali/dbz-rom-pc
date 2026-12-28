"""Legacy II area, character, journal, encounter and event inventory."""

from collections import Counter
import struct

from . import events
from .rom import BUS, Image, require

AREAS = 0x409368
FOCUS = {0, 14, 172, 175, 324, 325}
FACTORIES = {0xE77F: "enemy", 0xB711: "npc", 0xD6DF: "walking_npc"}


def journal(rom: Image):
    # The journal loop compares its index with 0x2B. Its literal points at
    # the category word, not at the first condition pointer four bytes later.
    start = rom.pointer(0x4C80)
    require(start == 0x6D68DC, "unrecognized journal layout")
    groups, predicates = Counter(), Counter()
    for row in rom.records(start, 43, 16):
        category = rom.word(row)
        require(category in (0, 1, 2), "unknown journal group")
        groups[category] += 1
        for field in (4, 8):
            predicates.update(events.code_calls(rom, rom.pointer(row + field)))
        rom.text_ref(row + 12)
    return {"entries": groups.total(), "groups": dict(groups),
            "predicate_call_sites_by_native": dict(predicates)}


def roster(rom: Image):
    actors = set()
    forms = rom.records(0x1D967C, 22, 20)
    for row in forms:
        actor = rom.byte(row + 1)
        rom.pointer(0x3B4E74 + 4 * actor, 76)
        actors.add(actor)
    party = rom.records(0x1D9548, 6, 28)
    for fighter in party:
        require(rom.byte(fighter + 8) < len(forms), "bad starting form")
    classes = rom.records(0x6D56AC, 109, 24)
    for row in classes:
        rom.pointer(row + 20, 4)
    return {"player_records": len(party), "forms": len(forms),
            "form_actor_ids": len(actors), "enemy_classes": len(classes)}


def maps(rom: Image):
    # The global page-table reference also locates maps absent from area records.
    addresses = set()
    segment = memoryview(rom.data)[events.LO:events.HI]
    for i, (target,) in enumerate(struct.iter_unpack("<I", segment)):
        if target == BUS + 0x4DF574:
            pos = events.LO + i * 4 - 0x50
            rom.pointer(pos + 0x4C)
            addresses.add(pos)
    return addresses


def scene_layouts(rom: Image, area):
    """Resolve every slot in this area's scene table, including later visits."""
    count = rom.byte(area + 2)
    require(count in (1, 2), "unrecognized II scene count")
    return tuple(rom.span(rom.pointer(slot) - 4, 0x54)
                 for slot in rom.indirect(area + 44, count, 4))


def room(rom: Image, index, area):
    layout = scene_layouts(rom, area)[0]
    counts = Counter()
    for item in rom.indirect(area + 16, rom.byte(area + 3), 8):
        obj = rom.pointer(item + 4, 4)
        rom.pointer(obj)
        counts["conditional_objects"] += 1

    encounters = []
    for link in rom.indirect(area + 20, rom.byte(area + 4), 4):
        obj = rom.pointer(link, 4)
        kind = FACTORIES.get(rom.pointer(obj), "unknown_factory")
        counts[kind] += 1
        if kind != "enemy":
            continue
        row = rom.word(obj + 8)
        require(row < 109, "bad enemy class")
        node = rom.pointer(obj + 20, 8)
        handler = rom.pointer(node)
        if handler == 0x106B3:
            callback = "sequence"
        elif handler == 0x1069B:
            callback = "script"
        else:
            callback = "other"
        target = rom.pointer(node + 4) if callback != "other" else None
        encounters.append({"class": row, "actor": rom.word(obj + 16),
                           "handler": callback, "target": target})
    details = {
        "index": index, "zone_area": [rom.byte(area), rom.byte(area + 1)],
        "counts": counts, "enemy_class_order": [e["class"] for e in encounters],
        "enemy_actor_ids": sorted({e["actor"] for e in encounters}),
        "distinct_death_targets": len({e["target"] for e in encounters if e["target"] is not None}),
    }
    return layout, details, encounters


def scan(rom: Image):
    layouts = maps(rom)
    linked, classes, actors = set(), set(), set()
    counts, handlers, extra = Counter(), Counter(), Counter()
    samples = []
    areas = rom.records(AREAS, 327, 56)
    for index, area in enumerate(areas):
        _, details, enemies = room(rom, index, area)
        scenes = scene_layouts(rom, area)
        require(set(scenes) <= layouts, "unrecognized area map")
        linked.update(scenes)
        counts.update(details["counts"])
        for field in (5, 6, 7):
            count = rom.byte(area + field)
            if count:
                rom.pointer(area + (field + 1) * 4)
            extra[hex((field + 1) * 4)] += count
        for enemy in enemies:
            handlers[enemy["handler"]] += 1
            classes.add(enemy["class"])
            actors.add(enemy["actor"])
        if index in FOCUS:
            samples.append(details)
    return {
        **roster(rom), "areas": len(areas), "maps": len(layouts),
        "linked_maps": len(linked), "unlinked_maps": len(layouts - linked),
        "secondary_maps": len(linked) - len(areas),
        "placements": counts, "unclassified_area_list_counts": dict(extra),
        "spawned_classes": len(classes), "spawned_enemy_actor_ids": len(actors),
        "death_handlers": handlers, "room_samples": samples,
        "journal": journal(rom), "events": events.scan(rom),
    }
