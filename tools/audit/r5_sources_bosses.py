"""Staged A/B/neutral boss samples from the original Legacy games."""
import argparse
import ctypes
import json
from pathlib import Path
import struct

from tests import source_cast_one as cast, source_delivery_one as delivery
from tests.source_cast_two import arrival, set_ram
from tests.source_two import _pose, flight
from tools.inventory import legacy2
from tools.inventory.rom import BUS, read_image, require
from . import encounters
from .cartridge import DEFAULT, Game
from .r5_sources_fields import focus
from .r5_sources_transit import ROOT, actors, close_range, point
from .r3_source_ii import area, flags

# room, position, prior quest bits, sprite, enemy HP, first damage frame,
# damage from an identical four-tap approach and from a held B
ONE = (
    (23, 456, 228, (49, 50), 103, 16000, 62, 8341, 2500),
    (23, 456, 228, (49, 50, 51), 104, 20000, 62, 5720, 1250),
    (30, 512, 484, (57, 59, 61, 62), 46, 150000, 63, 3050, 0),
    (40, 664, 228, (64,), 34, 300000, 61, 0, 0),
    (40, 664, 228, (64, 65), 35, 400000, 61, 0, 0),
    (40, 664, 228, (64, 65, 66), 36, 600000, 61, 0, 0),
    (41, 624, 212, (67,), 37, 1000000, 52, 7769, 0),
)
# room, position, hero, enemy HP, neutral damage taken, damage dealt with A, B
TWO = (
    (191, 468, 556, 2, 2970, 32, 0, 0),
    (287, 264, 192, 1, 5210, 36, 0, 0),
    (325, 500, 496, 0, 6500, 108, 0, 129),
    (251, 280, 640, 2, 2910, 49, 0, 205),
    (302, 208, 340, 2, 4890, 90, 0, 216),
    (296, 264, 230, 1, 3550, 55, 209, 182),
    (195, 220, 367, 2, 2810, 19, 0, 0),
    (324, 444, 700, 4, 6500, 153, 153, 134),
)


def sample(game, read, held):
    rows = [read()]
    for keys in held:
        game.step(keys)
        rows.append(read())
    return rows


def sidesteps(game, state, read, start, count):
    """Move perpendicular to the line of approach for 30 frames, then release."""
    x, y = start["xy"]
    u, v = start["at"]
    results = {}
    for key in ("LR" if abs(v-y) >= abs(u-x) else "UD"):
        game.restore(state)
        rows = sample(game, read, [key] * 30 + [""] * (count - 30))
        require(all(r["area"] == start["area"] and r["enemy_hp"] == start["enemy_hp"]
                    and r["xp"] == start["xp"] for r in rows), "wrong movement response")
        results[key] = rows
    return results


def one(game, image, motion=False):
    start = cast.approach(game)
    delivery.high_level(delivery.Branch(game, image, start, "boss"))
    high = game.save()
    results = {}
    for room, x, y, quests, sprite, hp, tick, taps, held in ONE:
        game.restore(high)
        memory, size = game.regions[0x3000000]
        offset = cast.QUESTS - 0x3000000
        require(0 <= offset <= size - 10, "invalid quest storage")
        bits = int.from_bytes(game.read(cast.QUESTS, 10), "little") | delivery.mask(quests)
        ctypes.memmove(memory + offset, bits.to_bytes(10, "little"), 10)
        delivery.jump(game, image, room, x, y)
        read = focus(game, sprite, x, y)
        require(read()["enemy_hp"] == hp and read()["hp"] == 9000, "bad first combat record")
        snap = game.save()
        runs = {}
        for name, keys, dealt in (("neutral", "", 0), ("A", "UU" + " " * 32 + "AAA        " * 4, taps),
                                  ("B", "UU" + "B" * 35, held)):
            game.restore(snap)
            rows = sample(game, read, (k.strip() for k in keys.ljust(168)))
            require(all(r["area"] == room and r["sprite"] == sprite for r in rows)
                    and rows[-1]["enemy_hp"] == hp - dealt, "wrong encounter response")
            runs[name] = rows
        require(all(r["hp"] == 9000 for r in runs["neutral"][:tick])
                and runs["neutral"][tick]["hp"] == 6124, "unexpected first contact")
        if motion:
            runs.update(sidesteps(game, snap, read, dict(runs["neutral"][0], xy=(x, y)), 168))
        results[sprite] = runs
    return results


def stats(game, leader):
    record = 0x3000E9C + leader * 28
    set_ram(game, record, struct.pack("<4H", 650, 650, 150, 150))
    set_ram(game, record + 10, bytes((0, 80, 0, 75, 0, 70)))


def ready(game):
    for _ in range(400):
        if actors(game)[0] and not game.u8(0x3001FDC):
            return
        game.step("A", 3)
        game.step("", 7)
    require(False, "introductory scene did not reach combat")


def state_two(game):
    leader = game.u8(0x3000E90)
    record = 0x3000E9C + leader * 28
    enemy, = actors(game)[0]
    return dict(frame=game.frame, area=area(game), leader=leader, hp=game.u16(record),
                xp=game.u32(record + 16), xy=point(game, game.u32(0x3001FA8)),
                at=enemy[:2], enemy_hp=enemy[2])


def placement(game, image, room):
    """Match the live defeat pointer and behaviour list, including colocated actors."""
    live = [game.u32(0x3001128 + i * 4) for i in range(game.u32(0x3001124))]
    unit, = [a for a in live if game.u32(a) == 0x80252A4]
    area = image.records(legacy2.AREAS, 327, 56)[room]
    slot, = [(i, image.word(o + 8)) for i, o, kind in encounters._objects(image, area)
             if kind == "enemy" and image.word(o + 20) == game.u32(unit + 0x184)
             and BUS + o + 24 == game.u32(unit + 0x198)]
    return slot


def two(game, image, motion=False):
    flight(game)
    snap = game.save()
    results = {}
    # Replay the same placements with the actual guided leaders too.
    align = ((325, 500, 496, 4, 6500, 108, 0, 129), (195, 220, 367, 1, 2810, 19, 0, 0))
    for room, x, y, leader, hp, taken, taps, held in TWO + (align if motion else ()):
        game.restore(snap)
        stats(game, leader)
        prior = {76: True} if room == 191 else {}
        arrival(game, image, game.save(), room, prior, leader, 45, ticks=640)
        _pose(game, (x, y))
        ready(game)
        if room in (251, 195):
            _pose(game, (280, 330) if room == 251 else (248, 365))
        start = state_two(game)
        require(start["leader"] == leader and start["enemy_hp"] == hp, "bad ALFE combat record")
        if motion:
            slot, cls = placement(game, image, room)
        u, v = start["at"]
        x, y = start["xy"]
        aim = ("U" if v < y else "D") if abs(v-y) > abs(u-x) else ("L" if u < x else "R")
        save = game.save()
        runs = {}
        for name, keys, dealt in (("neutral", "", 0), ("A", aim * 2 + "AAA    " * 4, taps),
                                  ("B", aim * 2 + "B" * 28, held)):
            game.restore(save)
            rows = sample(game, lambda: state_two(game), (k.strip() for k in keys.ljust(180)))
            require(all(r["area"] == room and r["leader"] == leader for r in rows)
                    and rows[-1]["enemy_hp"] == hp - dealt, "wrong ALFE response")
            runs[name] = rows
        require(start["hp"] - runs["neutral"][-1]["hp"] == taken, "wrong ALFE damage")
        if motion:
            runs.update(sidesteps(game, save, lambda: state_two(game), start, 180))
            for rows in runs.values():
                rows[0].update(slot=slot, cls=cls)
        results[room if room not in results else f"{room}.{leader}"] = runs
        if room == 191:
            game.restore(save)
            handoff = nineteen(game, start)
    return results, handoff, cell_chain(game, image, snap)


def nineteen(game, start):
    while area(game) == 191:
        require(game.frame < start["frame"] + 5000, "No. 19 timeout")
        foes = actors(game)[0]
        if not foes or game.u8(0x3001FDC):
            game.step("A", 3)
            game.step("", 7)
        else:
            close_range(game, game.u32(0x3001FA8), foes[0])
    game.step("", 250)
    for _ in range(320):
        if 85 in flags(game):
            break
        game.step("A", 3)
        game.step("", 7)
    leader = game.u8(0x3000E90)
    paid = game.u32(0x3000EE4) - start["xp"]
    require(area(game) == 192 and leader == 1 and paid == 3500 and 85 in flags(game)
            and not game.u8(0x3001FDC), "No. 19 handoff changed")
    return dict(frame=game.frame, next_room=area(game), leader=leader, vegeta_xp=paid, flag85=True)


def cell_chain(game, image, snap):
    """Stage room 302 once. Use inputs through both replacements and reward."""
    game.restore(snap)
    base = image.word(0x1D9834 + 44 * 4)
    for leader in (2, 3):
        stats(game, leader)
        record = 0x3000E9C + leader * 28
        set_ram(game, record + 20, struct.pack("<I", 0x41))
        set_ram(game, record + 16, struct.pack("<I", base))
    arrival(game, image, game.save(), 302, {}, 2, 45, ticks=640)
    _pose(game, (208, 340))
    ready(game)
    events = []
    previous = None
    for _ in range(2000):
        room, leader = area(game), game.u8(0x3000E90)
        foes = actors(game)[0]
        require(len(foes) <= 1 and leader in (2, 3), "wrong Cell encounter")
        hp = foes[0][2] if foes else None
        marker = room, leader, hp is not None, bool(hp), 151 in flags(game)
        if marker != previous or (hp and hp > events[-1]["enemy_hp"]):
            party = [(game.u16(p), game.u32(p + 16)) for p in (0x3000ED4, 0x3000EF0)]
            events.append(dict(frame=game.frame, room=room, leader=leader, party=party,
                               enemy_hp=hp, flag151=marker[-1]))
            previous = marker
        if marker[-1]:
            break
        if not foes or game.u8(0x3001FDC):
            game.step("A", 3)
            game.step("", 7)
            continue
        close_range(game, game.u32(0x3001FA8), foes[0])
    require([r["room"] for r in events] == [302, 302, 303] + [304] * 7
            and [r["leader"] for r in events] == [2] * 4 + [3] * 6
            and [r["enemy_hp"] for r in events] ==
            [4890, 0, None, None, None, 5160, 5500, 0, None, None],
            "unexpected Cell phase transition")
    require(events[-1]["flag151"] and events[6]["party"][1][0] == 566
            and events[-1]["party"][1][0] == 504 and all(
                row["party"][0][1] == base + (30000 if i >= 2 else 0)
                and row["party"][1][1] == base + (40000 if i >= 8 else 0)
                for i, row in enumerate(events)), "wrong Trunks carryover or XP")
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--motion", action="store_true", help="Also sample two lateral moves per opening")
    args = parser.parse_args()
    dest = args.out.resolve()
    require(dest.is_relative_to(ROOT / "checks"), "use a private checks path")
    game_id, _, image = read_image(args.image)
    require(game_id in ("legacy1", "legacy2"), "expected standalone US Legacy I or II")
    with Game(image, args.core) as game:
        report = dict(source=game.source, core=game.digest, staged=True)
        if game_id == "legacy2":
            report["probes"], report["nineteen"], report["chain"] = two(game, image, args.motion)
        else:
            report["probes"] = one(game, image, args.motion)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as stream:
        json.dump(report, stream)
    print(game_id, len(report["probes"]), "staged bosses,", 5 if args.motion else 3, "branches each passed")


if __name__ == "__main__":
    main()
