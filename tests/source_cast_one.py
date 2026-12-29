"""Verify Legacy I actor placements with staged, volatile mGBA room loads."""

import argparse
from collections import Counter, defaultdict
import ctypes
import hashlib
import json
from pathlib import Path
import struct

from tests.source_one import START, NORTH, buttons
from tools.audit.cartridge import DEFAULT, Game
from tools.inventory.rom import BUS, Image, Invalid, KNOWN, read_image, require

CONTENT = Path(__file__).resolve().parents[1] / "userdata/content"
QUESTS, WARP, SCRATCH = 0x03000038, 0x03000A18, 0x02020000
HOUSE = 0x6B0ED4
CALLBACKS = (0x08005841, 0x080057A9, 0x08005605)
OTHER = {0x08002553, 0x08005D05, 0x0800599B, 0x0800636D, 0x0800689B, 0x0800B111, 0x0800D03D}


def source(rom, pack):
    flags = rom.data[0x543988:0x5439E0]
    book = json.loads((pack / "objectives.json").read_bytes())
    require(book["actor_flags"] == list(flags), "Wrong Legacy I actor flags")
    rooms = []
    for area in range(42):
        block = rom.pointer(rom.pointer(0x1CA09C + area*4) + 20, 44)
        actors = []
        for p in rom.indirect(block + 12, rom.word(block + 8), 12):
            x, y, sprite, condition, flag, kind, talk, entry = struct.unpack_from("<HHBBHBBB", rom.data, p)
            require(kind < 3 and condition < 3 and (not condition or flag < len(flags)),
                    "Unexpected Legacy I placement")
            actors.append(dict(at=[x, y], sprite=sprite, condition=condition, flag=flag,
                               kind=kind, conversation=talk, entry=entry))
        mounted = json.loads((pack / "maps" / f"l1_{area:02}" / "source.json").read_bytes())
        require(mounted["index"] == area and mounted["game"] == 1 and mounted["actors"] == actors,
                f"Installed Legacy I placements differ in area {area}")
        for i, actor in enumerate(actors):
            actor["id"] = f"a{area:02}.actor{i:03}"
            actor["quest"] = flags[actor["flag"]] if actor["condition"] else None
        rooms.append(actors)

    effects = defaultdict(list)
    for quest in range(75):
        record = rom.pointer(0x5439E0 + 4*quest, 20)
        for i, link in enumerate(rom.indirect(record + 16, rom.word(record + 12), 4)):
            p = rom.pointer(link)
            op = rom.pointer(p)
            if op in (0x166B30, 0x166B50):
                area, sprite = rom.byte(p+4), rom.byte(p+5)
                change = rom.byte(p+6) if op == 0x166B50 else None
                args = [area, sprite] + ([] if change is None else [change])
                require(book["quests"][quest]["actions"][i]["args"] == args, "Wrong actor effect")
                if sprite != 52:  # player changes occur outside the placement list
                    effects[area].append((quest, sprite, change))
    return rooms, effects


def approach(game):
    for keys, count in buttons((START, NORTH, "U94,N80,L16,U32,R24,U8")):
        game.step(keys, count)
    require(game.frame == 4271 and game.u32(0x030005FC) == 0
            and (game.u16(0x030007C0), game.u16(0x030007C2)) == (256*16, 160*16)
            and game.u32(WARP) == BUS + HOUSE and int.from_bytes(game.read(QUESTS, 10), "little") == 3,
            "Legacy I house approach did not match")
    return game.save()


def stage(game, rom, area, bits=None):
    # Use a temporary copy of the house trigger. The first trip keeps the actual
    # door bounds. Later trips move the trigger around the current player.
    require(0 <= area < 42 and rom.pointer(HOUSE) == 0x356D and rom.half(HOUSE+14) == 1,
            "Wrong Legacy I house trigger")
    trigger = bytearray(rom.data[HOUSE:HOUSE+20])
    struct.pack_into("<H", trigger, 14, area)
    updates = []
    if bits is not None:
        require(game.u32(WARP) == BUS + HOUSE and game.read(SCRATCH, 20) == bytes(20),
                "Wrong staged Legacy I starting point")
        updates.append((QUESTS, bits.to_bytes(10, "little")))
    else:
        x, y = game.u16(0x030007C0) >> 4, game.u16(0x030007C2) >> 4
        struct.pack_into("<4H", trigger, 4, x-16, y-32, x+24, y+8)
        if game.u32(WARP-4) == 0:
            # The last area has no existing trigger slot in use.
            require(game.u32(0x030005FC) == 41, "Unexpected room without triggers")
            updates.append((WARP-4, struct.pack("<I", 1)))
    updates.extend([(SCRATCH, bytes(trigger)), (WARP, struct.pack("<I", SCRATCH))])
    for address, data in updates:
        base = address & 0xFF000000
        host, size = game.regions[base]
        offset = address - base
        require(game.loaded and host and 0 <= offset <= size - len(data), "Missing volatile GBA RAM")
        ctypes.memmove(host + offset, data, len(data))
        require(game.read(address, len(data)) == data, "Failed to stage Legacy I warp")
    return bytes(trigger)


def objects(game):
    count = game.u32(0x03000610)
    require(2 <= count <= 128, "Wrong Legacy I object count")
    addresses = [game.u32(0x03000614 + 4*i) for i in range(count)]
    require(len(set(addresses)) == count and all(0x02000000 <= p <= 0x02040000-64 for p in addresses),
            "Invalid Legacy I object list")
    require([game.u32(p+56) for p in addresses[:2]] == [0x0800426F, 0x08003033],
            "Legacy I player or camera slot changed")
    return addresses


def enter(game, area, bits, trigger=None):
    for _ in range(12):
        game.step("U")
        if game.u32(0x030005FC) == area:
            break
    require(game.u32(0x030005FC) == area and (game.u16(0x030007C0), game.u16(0x030007C2))
            == (112*16, 128*16), f"Wrong initial Legacy I warp destination for area {area}")
    game.step()  # the largest room can still be spawning actors on the first frame
    require(game.u32(0x030005FC) == area and int.from_bytes(game.read(QUESTS, 10), "little") == bits,
            "Unexpected Legacy I quest or room change")
    if trigger is not None:
        require(game.read(SCRATCH, 20) == trigger, "Legacy I scratch space reused during transition")
    return objects(game)


def enemy(game, rom, p, sprite):
    battle = game.u32(p+60)
    template = rom.byte(0x15A69C + sprite)
    start = 0x6B6094 + 64*template
    require(0x02000000 <= battle <= 0x02040000-0x278 and game.u32(battle+0x274) == p
            and game.u16(battle) == template == rom.half(start), "Wrong Legacy I combat link")
    # Template fields copied into the live combat object, including its two HP slots.
    for offset, live in ((4, 4), (12, 0x84), (16, 0x3C), (20, 0x40), (24, 0x44), (28, 0x48),
                         (40, 0x34), (56, 0x4C), (56, 0x50), (60, 0x60)):
        require(game.u32(battle + live) == rom.word(start + offset), "Wrong Legacy I combat field")
    return template


def inspect(game, rom, addresses, actors, effects, bits):
    active, hidden = [], []
    for actor in actors:
        quest = actor["quest"]
        if quest is not None and bool(bits & (1 << quest)) != (actor["condition"] == 2):
            hidden.append(actor["id"])
            continue
        sprite, kind = actor["sprite"], actor["kind"]
        for q, target, change in effects:
            if bits & (1 << q) and sprite == target:
                if change is None:
                    kind = 2
                else:
                    sprite = change
        active.append((actor, sprite, kind))

    cast = [p for p in addresses[2:] if game.u32(p+56) in CALLBACKS]
    require(len(cast) == len(active) and cast == addresses[2:2+len(active)]
            and all(game.u32(p+56) in OTHER for p in addresses[2+len(active):]),
            "Unexpected Legacy I actor omitted, added or reordered")
    rows = []
    for p, (actor, sprite, kind) in zip(cast, active, strict=True):
        descriptor = rom.word(0x5C0C80 + 4*rom.byte(0x15A709 + sprite))
        require(game.u8(p+21) == sprite and game.u32(p+28) == descriptor
                and [game.u16(p+32), game.u16(p+34)] == actor["at"]
                and game.u32(p+56) == CALLBACKS[kind]
                and (game.u8(p+22), game.u8(p+20)) == (actor["conversation"], actor["entry"]),
                f"Legacy I actor mismatch at {actor['id']}")
        template = enemy(game, rom, p, sprite) if kind == 2 else None
        rows.append(dict(id=actor["id"], sprite=sprite, kind=kind, template=template,
                         at=actor["at"], conversation=actor["conversation"], entry=actor["entry"]))
    return dict(active=rows, hidden=hidden)


def audit(image, core=DEFAULT, content=CONTENT):
    rom = image if isinstance(image, Image) else Image(image)
    digest = hashlib.sha1(rom.data, usedforsecurity=False).hexdigest()
    require(KNOWN.get(digest) == "legacy1", "Use the US Legacy I image")
    rooms, effects = source(rom, Path(content) / "legacy-one")
    placements = {a["id"]: a for room in rooms for a in room}
    runs = []
    with Game(rom, core) as game:
        snapshot = approach(game)
        control = [game.read(p, 64) for p in enter(game, 1, 3)]
        for area, actors in enumerate(rooms):
            quests = sorted({a["quest"] for a in actors if a["quest"] is not None}
                            | {q for q, _, _ in effects[area]})
            for mask in range(1 << len(quests)):
                enabled = [q for j, q in enumerate(quests) if mask & (1 << j)]
                bits = 3 | sum(1 << q for q in enabled)
                game.restore(snapshot)
                trigger = stage(game, rom, area, bits)
                addresses = enter(game, area, bits, trigger)
                if area == 1:
                    require([game.read(p, 64) for p in addresses] == control, "House control changed")
                result = inspect(game, rom, addresses, actors, effects[area], bits)
                game.step()
                require(game.u32(0x030005FC) == area and int.from_bytes(game.read(QUESTS, 10), "little") == bits
                        and inspect(game, rom, objects(game), actors, effects[area], bits) == result,
                        f"Legacy I cast changed after initialization in area {area}")
                # Leave and re-enter within the same running game. Do not restore
                # the checkpoint or write any quest bits between the two visits.
                via = 8 if area == 7 else 7
                enter(game, via, bits, stage(game, rom, via))
                returned = enter(game, area, bits, stage(game, rom, area))
                require(inspect(game, rom, returned, actors, effects[area], bits) == result,
                        f"Legacy I cast changed on return to area {area}")
                runs.append(dict(area=area, enabled=enabled, returned_via=via, **result))

    active = [a for run in runs for a in run["active"]]
    hidden = [key for run in runs for key in run["hidden"]]
    conditional = {key for key, actor in placements.items() if actor["condition"]}
    require({a["id"] for a in active} == placements.keys() and set(hidden) == conditional,
            "Missing Legacy I placement or condition outcome")
    kinds = Counter(a["kind"] for a in placements.values())
    enemies = [a for a in active if a["kind"] == 2]
    # Compare each isolated hostile switch with its own unmodified control.
    by_mask = {(r["area"], tuple(r["enabled"])): r["active"] for r in runs}
    hostility = {}
    for area, changes in effects.items():
        for q, sprite, change in changes:
            if change is None:
                source_actor, = [a for a in by_mask[area, ()] if a["sprite"] == sprite]
                target, = [a for a in by_mask[area, (q,)] if a["sprite"] == sprite]
                require(source_actor["id"] == target["id"] and source_actor["kind"] != 2
                        and target["kind"] == 2, f"Wrong Legacy I combat transition in q{q:02}")
                hostility[q] = target["id"]
    summary = dict(areas=len(rooms), staged_loads=len(runs), returns=len(runs), placements=len(placements),
                   npcs=kinds[0]+kinds[1], enemies=kinds[2], conditional=len(conditional),
                   present=len(active), absent=len(hidden), hostile_actions=len(hostility),
                   combat_objects=len(enemies), templates=len({a["template"] for a in enemies}),
                   converted=sum(placements[a["id"]]["kind"] != 2 for a in enemies),
                   sprites=len({a["sprite"] for a in active}))
    require((len(runs), len(placements), kinds[2], len(conditional), len(hostility)) == (327, 283, 208, 16, 12),
            "Legacy I cast coverage changed")
    return dict(summary=summary, image=digest, core=game.digest, hostility=hostility, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--content", type=Path, default=CONTENT)
    parser.add_argument("--details", action="store_true", help="Include private per-load observations")
    args = parser.parse_args()
    try:
        result = audit(read_image(args.image)[2], args.core, args.content)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, RuntimeError) as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot open the image, installed pack or libretro core")


if __name__ == "__main__":
    main()
