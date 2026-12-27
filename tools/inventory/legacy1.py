"""Legacy I record inventory. Only count placements, references and operation kinds."""

from collections import Counter

from .rom import Image, require

# Record addresses and field interpretations are documented in docs/INVENTORY.md.
# Relative to the quest dispatch tables. No script or action payloads are exported.
TASKS = {
    0xAD0: "spawn_item", 0xAE0: "obstacle", 0xB10: "deliver_item",
    0xB40: "place_item", 0xB60: "spawn_actor", 0xB70: "deliver_kind",
    0xB80: "enter_zone", 0xB98: "defeat", 0xBA8: "activate",
    0xBC0: "after_quest", 0xBD0: "after_talk", 0xBE8: "escort",
}
ACTIONS = {
    0xAC0: "talk", 0xAC8: "give_item", 0xAF0: "scene", 0xAF8: "change_speed",
    0xB00: "music_cue", 0xB08: "warp", 0xB20: "end", 0xB28: "learn",
    0xB30: "remove_actor", 0xB38: "set_entry", 0xB50: "change_actor",
    0xB58: "edit_collision", 0xB90: "award_xp", 0xBB8: "add_warp",
    0xBE0: "add_scene_zone",
}
TRIGGERS = {0x0356D: "warp", 0x042B5: "hp_zone", 0x061B1: "event", 0x061D1: "message"}


def quests(rom: Image):
    named = set()
    required_by_task = set()
    xp_only = set()
    tasks, actions = Counter(), Counter()
    table = rom.records(0x5439E0, 75, 4)
    for qid, slot in enumerate(table):
        record = rom.pointer(slot, 20)
        if rom.word(record):
            rom.text_ref(record)
            named.add(qid)
        rewards = set()
        for offset, types, counts in ((4, TASKS, tasks), (12, ACTIONS, actions)):
            start = record + offset
            for link in rom.indirect(start + 4, rom.word(start), 4):
                obj = rom.pointer(link, 4)
                tag = rom.pointer(obj) - 0x166000
                op = types.get(tag, "unknown")
                counts[op] += 1
                if op == "after_quest":
                    target = rom.byte(obj + 6)
                    require(target < len(table), "bad prerequisite")
                    required_by_task.add(target)
                if types is ACTIONS:
                    rewards.add(op)
        if rewards == {"award_xp"}:
            xp_only.add(qid)

    for pos in rom.records(0x15BF28, 80, 4):
        rom.pointer(pos, 8)
    return {
        "quests": len(table), "named": len(named), "conversation_sets": 80,
        "task_refs": tasks.total(), "action_refs": actions.total(),
        "tasks": tasks, "actions": actions,
        "unknown_refs": tasks["unknown"] + actions["unknown"],
        # A review queue only. Other dependencies may be indirect, e.g. dialogue flags.
        "xp_only_without_explicit_dependents": sorted(xp_only - required_by_task),
    }


def room(rom: Image, index: int, appearances: set[int]):
    require(0 <= index < 42, "invalid area index")
    area = rom.pointer(0x1CA09C + 4 * index, 52)
    require(area == 0x1C7C48 + 52 * index, "area index disagrees with map table")
    width, height = rom.half(area + 4), rom.half(area + 6)
    require(width and height, "empty map dimensions")
    for mask in (8, 12, 16):
        rom.pointer(area + mask, (width * height + 7) // 8)
    content = rom.pointer(area + 20, 44)

    def entries(offset, size):
        return rom.indirect(content + offset + 4, rom.word(content + offset), size)

    counts = Counter()
    for actor in entries(8, 12):
        sprite, kind = rom.byte(actor + 4), rom.byte(actor + 8)
        require(sprite < 109 and kind in (0, 1, 2), "unrecognized actor")
        appearances.add(sprite)
        counts["enemy" if kind == 2 else "npc"] += 1
    counts["pickup"] = len(entries(16, 8))
    counts["obstacle"] = len(entries(32, 8))
    exits = set()
    for entry in entries(24, 4):
        trigger = rom.pointer(entry, 16)
        kind = TRIGGERS.get(rom.pointer(trigger), "unknown_trigger")
        counts[kind] += 1
        if kind == "warp":
            dest = rom.half(trigger + 14)
            require(dest < 42, "invalid warp target")
            exits.add(dest)
    return {"index": index, "size_tiles": [width, height], "counts": counts,
            "warp_destinations": sorted(exits)}


def scan(rom: Image):
    templates = set()
    for i, slot in enumerate(rom.records(0x109F0, 109, 4)):
        rom.text_ref(slot)
        enemy = rom.byte(0x15A69C + i)
        require(enemy < 34, "unknown enemy template")
        rom.span(0x6B6094 + enemy * 64, 64)
        templates.add(enemy)
    # Goku, the mallet variant and Super Saiyan Goku are appearances of one fighter.
    looks = {rom.pointer(0x5C0C80 + 4 * rom.byte(0x15A709 + i), 44) for i in (52, 53, 98)}
    appearances = set()
    rooms = [room(rom, i, appearances) for i in range(42)]
    counts = Counter()
    for info in rooms:
        counts.update(info["counts"])
    return {
        "areas": len(rooms), "placements": counts, "sprite_name_entries": 109,
        "placed_sprite_ids": len(appearances), "referenced_enemy_templates": len(templates),
        "player_records": 1, "player_appearance_descriptors": len(looks),
        "story": quests(rom), "room_samples": rooms[:2],
    }
