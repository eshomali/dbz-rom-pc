"""Disposable US Legacy I scene checks. These are staged tests, never campaign progress."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import struct

from tests import source_cast_one as cast, source_one as cold
from tools.audit import r3_dialogue, r3_first_dispatch
from tools.inventory.rom import BUS, Image, Invalid, KNOWN, read_image, require


# Room, additional quest flags at room load and expected ticks through the
# return from the original scene loop for this controlled camera start.
PLAN = {
    3: (9, (22,), 4020), 4: (10, (), 140), 5: (11, (), 132),
    6: (12, (), 70), 7: (12, (31, 32), 3172), 8: (12, (31, 32), 3132),
    9: (3, (), 140), 10: (13, (35,), 7), 11: (13, (), 540),
    12: (23, (50, 52), 16236), 14: (29, (), 636), 15: (30, (), 140),
    16: (37, (), 140), 17: (40, (64,), 83), 18: (40, (64, 65), 83),
    19: (40, (64, 65, 66), 83), 20: (41, (), 5052), 21: (41, (67,), 5660),
}
# Number of camera changes and the final change (tick, x, y).
PANS = {3: (534, (2107, 288, 56)), 7: (986, (2729, 400, 640)),
        8: (1076, (2327, 432, 640)), 12: (984, (6884, 168, 168)),
        20: (543, (2915, 16, 61))}
TALK_TICKS = {3: 2808, 7: 1901, 8: 1542, 12: 14062, 14: 630, 20: 3920, 21: 1313}
ZONE = 0x543B68
FIELD, TALK, MOVIE, STILL = 0x0300010C, 0x03000868, 0x03000818, 0x030000E8
TABLE = 0x15A778


def volatile(game, addr, data):
    """Only the temporary GBA RAM exposed by this running instance."""
    base = addr & 0xFF000000
    require(base in (0x02000000, 0x03000000), "Invalid staging region")
    host, length = game.regions[base]
    off = addr - base
    require(game.loaded and host and 0 <= off <= length-len(data), "Invalid staging address")
    ctypes.memmove(host + off, bytes(data), len(data))
    require(game.read(addr, len(data)) == data, "Legacy I volatile scene setup failed")


def prepare(game, rom, snapshot, number):
    room, enabled, _ = PLAN[number]
    if number != 8:
        game.restore(snapshot)
        bits = 3 | sum(1 << q for q in enabled)
        trigger = cast.stage(game, rom, room, bits)
        addresses = cast.enter(game, room, bits, trigger)
        if number == 12:
            # q51 converts the fighter in place. Loading the room with q51
            # already complete would hide him. Supply only the converted ID
            # required by op 0. q52 prevents recursive defeat dispatch.
            q = rom.pointer(0x5439E0 + 51*4)
            obj = rom.pointer(rom.pointer(q + 16))
            require(rom.pointer(obj) == 0x166B50 and list(rom.data[obj+4:obj+7]) == [23, 103, 104],
                    "Legacy I staged role changed")
            target, = [p for p in addresses if game.u8(p+21) == 103]
            volatile(game, target+21, bytes([rom.byte(obj+6)]))
    else:
        # Scene 8 follows 7 in q33. Carry over its newly created actor.
        require(game.u32(0x030005FC) == room and any(s == 31 for s, _ in cold.actors(game)),
                "Legacy I scene 7 did not leave a guide")
    # Reuse the one-shot scene trigger, with its bounds around the player.
    # Each staged room discards its other trigger slots in this test only.
    zone = bytearray(rom.data[ZONE:ZONE+16])
    require(rom.pointer(ZONE) == 0xDCD5 and zone[13] == 2, "Wrong Legacy I scene zone")
    x, y = game.u16(0x030007C0) >> 4, game.u16(0x030007C2) >> 4
    struct.pack_into("<4H", zone, 4, x-16, y-32, x+24, y+8)
    zone[13] = number
    volatile(game, cast.SCRATCH, zone)
    volatile(game, cast.WARP-4, struct.pack("<II", 1, cast.SCRATCH))


def run(game, rom, groups, number):
    room, _, duration = PLAN[number]
    slot = TABLE + 8*number
    commands = [rom.pointer(p) for p in rom.indirect(slot+4, rom.word(slot), 4)]
    handlers = [rom.pointer(p) for p in commands]
    calls = [(room, rom.byte(p+4), rom.byte(p+5)) for p, h in zip(commands, handlers) if h == 0xCC61]
    expected = [i for i, op in enumerate(handlers) if op in (0xCC61, 0xCC75, 0xCA69, 0xDF15)]
    ptr = BUS + slot
    events, camera, messages, cast_changes, modes = [], [], [], [], []
    last, prior, line, actor = None, None, None, None
    for tick in range(1, duration+1):
        # Advance text and stills. Leave the movie player alone until it finishes.
        game.step("A" if tick % 8 == 4 and last != MOVIE else "")
        require(game.u32(0x030005FC) == room, f"Unexpected area change in scene {number}")
        mode = game.u32(0x03003B64)
        xy = struct.unpack("<hh", game.read(0x03000608, 4))
        if xy != prior:
            camera.append((tick, *xy))
            prior = xy
        if number == 20:
            callbacks = tuple(cb for sprite, cb in cold.actors(game) if sprite == 63)
            if callbacks != actor:
                cast_changes.append((tick, callbacks))
                actor = callbacks

        changed_call = mode == last == TALK and events and events[-1][1] != game.u32(0x03007544)
        if mode != last or changed_call:
            if mode != last:
                modes.append((tick, mode))
            op = None
            # Saved arguments and return addresses in the US scene-zone
            # call stack. Field mode alone also occurs between commands.
            if mode == TALK:
                require(game.u32(0x03007548) == ptr and game.u32(0x03007554) == BUS + 0xCC71,
                        "Dialogue outside the staged scene")
                op = (game.u32(0x03007544), 0xCC61)
            elif mode == STILL:
                require(game.u32(0x03007544) == ptr and game.u32(0x03007554) == BUS + 0xCC7F,
                        "Unexpected still caller")
                op = (game.u32(0x03007550), 0xCC75)
            elif mode == MOVIE:
                require(game.u32(0x0300754C) == ptr and game.u32(0x03007554) == BUS + 0xCA73,
                        "Unexpected movie caller")
                op = (game.u32(0x03007548), 0xCA69)
            elif mode == 0x03007554 and game.u32(0x0300754C) == BUS + 0xDF27:
                require(game.u32(0x03007544) == ptr, "Wrong closing message caller")
                op = (game.u32(0x03007540), 0xDF15)
            if op:
                index, handler = op
                require(index < len(commands) and handlers[index] == handler, "Wrong scene command")
                events.append((tick, index))
            last = mode

        current = cold.active_line(game, rom, groups) if mode == TALK else None
        if current != line:
            if line:
                messages[-1]["until"] = tick
            if current:
                group, start, entry, speaker = current
                messages.append(dict(frame=tick, room=room, group=group, start=start,
                                     entry=entry, speaker=speaker, camera=xy))
            line = current
        # The C42E loop returned after advancing through the final command.
        returned = (mode == FIELD and game.u32(0x03007550) == ptr
                    and game.u32(0x0300754C) == len(commands) and game.u32(0x0300755C) == BUS + 0xC497)
        require(returned == (tick == duration), f"Legacy I scene {number} changed duration")
    require([i for _, i in events] == expected, f"Wrong scene {number} presentation order {events}")
    cold.verify_lines(groups, messages, calls)
    require(sum(m["until"] - m["frame"] for m in messages) == TALK_TICKS.get(number, 0),
            f"Wrong dialogue timing in scene {number}")
    start = (1, 0, 0 if number in (4, 16) else 40)
    if number == 8:
        start = (1, 400, 640)
    require(camera[0] == start and (len(camera)-1, camera[-1]) == PANS.get(number, (0, start)),
            f"Wrong camera movement in scene {number}")
    if number == 20:
        require(cast_changes == [(1, ()), (646, (BUS+0xC185,)), (2769, (BUS+0x2553,)), (2770, ())],
                "Temporary Legacy I sprite 63 gained interaction or failed to leave")
    if number in (11, 21):
        lengths = [t-a for (a, m), (t, _) in zip(modes, modes[1:]) if m == MOVIE]
        require(lengths == [338 if number == 11 else 1494], "Legacy I movie skipped or changed")
    return dict(scene=number, area=room, frames=duration, operations=len(commands),
                messages=messages, events=events, camera=camera, modes=modes, callbacks=cast_changes)


def audit(image, core=cold.DEFAULT):
    rom = image if isinstance(image, Image) else Image(image)
    digest = hashlib.sha1(rom.data, usedforsecurity=False).hexdigest()
    require(KNOWN.get(digest) == "legacy1", "Use the standalone US Legacy I image")
    linked = r3_first_dispatch.scene_roots(rom)
    require(set(PLAN) == set(linked["quest_scenes"]) - {0} and linked["zone_scenes"] == [2],
            "Unaccounted Legacy I scene caller")
    groups = r3_dialogue.validate(r3_dialogue.encode(rom))
    observations = {}
    with cast.Game(rom, core) as game:
        snapshot = cast.approach(game)
        for repeat in (False, True):
            for number in PLAN:
                prepare(game, rom, snapshot, number)
                result = run(game, rom, groups, number)
                if repeat:
                    require(result == observations[number], f"Unstable Legacy I scene {number}")
                else:
                    observations[number] = result
    rows = observations.values()
    return dict(summary=dict(staged_scenes=len(rows), repeated=len(rows), frames=sum(r["frames"] for r in rows),
                             operations=sum(r["operations"] for r in rows),
                             spoken_lines=sum(len(r["messages"]) for r in rows),
                             camera_changes=sum(len(r["camera"])-1 for r in rows),
                             moving_scenes=sum(len(r["camera"]) > 1 for r in rows)),
                image=digest, core=game.digest, staged=True, runs=observations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=cold.DEFAULT)
    parser.add_argument("--details", action="store_true", help="Include private per-frame observations")
    args = parser.parse_args()
    try:
        result = audit(read_image(args.image)[2], args.core)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, RuntimeError) as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot open the local image or libretro core")


if __name__ == "__main__":
    main()
