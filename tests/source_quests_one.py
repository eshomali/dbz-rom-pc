"""Staged original Legacy I flight and escort checks. No campaign credit."""

import argparse
import json
from pathlib import Path
import struct

from tests import source_cast_one as cast, source_one as cold, source_scenes_one as scenes
from tests.source_delivery_one import Branch, high_level
from tools.audit import r3_dialogue
from tools.inventory.rom import Invalid, KNOWN, read_image, require


PATH = ("N12,U24,R8,U120,R96,U80,L216,U168,R72,D64,R216,U256,L72,D184,L72,U208,L72,D40,"
        "L48,U160,R64,U8")
ESCORTS = ((1088, 72), (376, 304), (192, 152))
GUIDE = (728, 144)
RECEIVER = (72, 712)


def play(game, sequence):
    for keys, count in cold.buttons((sequence,)):
        game.step(keys, count)


def location(game):
    return game.u32(0x030005FC), game.u16(0x030007C0) >> 4, game.u16(0x030007C2) >> 4


def progress(game):
    return (int.from_bytes(game.read(0x03000028, 15), "little"),
            int.from_bytes(game.read(cast.QUESTS, 10), "little"),
            game.u32(0x030007D8), game.u8(0x030007B0))


def place(game, rom, area, at):
    # Redirect just the current player's warp. No flag or actor writes.
    before = progress(game)
    trigger = bytearray(cast.stage(game, rom, area))
    struct.pack_into("<HH", trigger, 16, *at)
    scenes.volatile(game, cast.SCRATCH, trigger)
    play(game, "U1,N1")
    require(location(game) == (area, *at) and progress(game) == before,
            f"Staged warp to {area} at {at} changed progress or failed")


def exchange(game, rom, groups, calls):
    """Advance dialogue, recording its source selector and all progress changes."""
    messages, changes = [], []
    previous = state = None
    for tick in range(3600):
        game.step("A" if tick % 4 < 2 else "")
        mode = game.u32(0x03003B64)
        current = cold.active_line(game, rom, groups) if mode == scenes.TALK else None
        if current != previous:
            if previous:
                messages[-1]["until"] = game.frame
            if current:
                group, start, entry, speaker = current
                messages.append(dict(frame=game.frame, room=location(game)[0], group=group,
                                     start=start, entry=entry, speaker=speaker))
            previous = current
        after = progress(game)
        if after != state:
            changes.append((game.frame, *after))
            state = after
        if mode == scenes.FIELD and messages:
            break
    else:
        raise Invalid("Legacy I exchange failed to finish")
    cold.verify_lines(groups, messages, calls)
    game.step("", 8)
    return dict(messages=messages, changes=changes)


def flight(game, rom, groups):
    place(game, rom, 10, (208, 128))
    play(game, "N8,R9")
    base = 0xCF | (1 << 43), 3 | (1 << 24), 0, 0
    require(progress(game) == base, "The room 10 exit did not trigger q24")
    for tick in range(240):
        game.step("A" if tick % 8 == 1 else "")
        if location(game)[0] == 11:
            break
    require(location(game) == (11, 200, 1584), "Wrong room 11 start")
    play(game, PATH)
    require(location(game) == (11, 176, 848) and (91, 0x08005841) in cold.actors(game)
            and progress(game) == base, "The room 11 walk missed the encounter")
    fork = game.save()
    for buttons, y in (("U24", 824), ("r1,U28,r1", 768), ("U16", 752), ("r1,U28,r1", 696)):
        play(game, buttons)
        require(location(game) == (11, 176, y) and progress(game) == base,
                "Wrong room 11 movement around sprite 91")
    play(game, "R200,U104")
    require(location(game) == (11, 376, 592) and progress(game) == base, "Wrong q73 approach")
    game.step("U")
    exit_state = base[0] | (1 << 113), base[1] | (1 << 73), 0, 0
    require(progress(game) == exit_state, "The exit did not trigger q73")
    message = cold.active_line(game, rom, groups)
    require(message == (0, 103, 103, 52), "Wrong q73 conversation")
    still = False
    for tick in range(600):
        game.step("A" if tick % 8 == 2 else "")
        require(progress(game) == exit_state and game.u32(0x030007D0) == 105,
                "Unexpected quest, damage or reward on room 11 escape")
        still |= game.u32(0x03003B64) == scenes.STILL
        if location(game)[0] == 12:
            break
    require(still and location(game) == (12, 248, 72), "q73 did not finish and warp")
    final = game.frame

    # Play the alternate conversation from the same junction without
    # changing sprite 91 or touching either its HP or the player's stats.
    game.restore(fork)
    play(game, "R72,D8,N3")
    contact = exchange(game, rom, groups, [(11, 67, 0)])
    require(progress(game) == (base[0] | (1 << 44), base[1] | (1 << 25), 0, 0)
            and (91, 0x08005605) in cold.actors(game),
            "q25 did not start combat independently of the q26 defeat reward")
    return dict(escape_frame=final, escape_state=exit_state, talk=contact)


def defeat(game, rom, groups, snapshot):
    # Separate control. Stage 500,000 player XP before a normal q18 hand-in.
    # No escort or flight result in this file uses this player's state.
    trial = Branch(game, rom, snapshot, "q26")
    high_level(trial)
    place(game, rom, 11, (248, 848))
    play(game, "N8,D8,N3")
    exchange(game, rom, groups, [(11, 67, 0)])
    trial.check((44,), (25,))
    for repeat in (False, True):
        if repeat:
            place(game, rom, 11, (248, 848))
        actors = [p for p in cast.objects(game) if game.u8(p+21) == 91
                  and game.u32(p+56) == 0x08005605]
        require(len(actors) == 1, "Missing hostile sprite 91")
        enemy = game.u32(actors[0]+60)
        require(game.u32(enemy+0x4C) == game.u32(enemy+0x50) == 3000,
                "Sprite 91 did not start at full HP")
        play(game, "A2,N6")
        require(game.u32(enemy+0x4C) == 0, "Hit did not defeat sprite 91")
        trial.check()
        game.step("A")
        if not repeat:
            trial.check((45,), (26,))
        else:
            trial.check()
        play(game, "A1,N6,X40")
        trial.check(xp=0 if repeat else 3500)
        require(game.u32(0x03003B64) == scenes.FIELD, "Unfinished q26 fight")
    return dict(staged_xp=500000, q18=400, q26=3500, repeat=0, progress=trial.rows)


def gate(game, rom, groups, opened):
    # Test re-entry and physical movement on a fork of the earned state.
    before, snapshot = progress(game), game.save()
    place(game, rom, 12, (528, 720))
    game.step("D", 4)
    exchange(game, rom, groups, [(12, 25, 10)])
    game.step("D", 40)
    y = location(game)[2]
    require(location(game) == (12, 528, 759 if opened else 728) and progress(game) == before,
            f"Unexpected room 12 gate position {location(game)}")
    game.restore(snapshot)
    return y

def escorts(game, rom, groups, first):
    tasks, quests, xp, follower = progress(game)
    require((tasks, quests, xp, follower) == (0xCF, 3, 0, 0), "Wrong pre-escort state")
    records, crossings = [], []
    order = (31, 27, 28, 29) if first else (29, 28, 27, 31)
    for position, quest in enumerate(order):
        last = position == 3
        if quest == 31:
            place(game, rom, 12, GUIDE)
            require((31, 0x080057A9) in cold.actors(game), "Missing guide")
            play(game, "N8,U2,N3")
            record = exchange(game, rom, groups, [(12, 26, 0), (12, 0, 99)])
            records.append(record)
            tasks |= 1 << 55
            quests |= 1 << 31
            follow = record["messages"][-1]
            require(record["changes"][1] == (record["messages"][2]["until"], tasks, quests, xp, 0)
                    and follow["frame"] == record["changes"][1][0] + 66
                    and record["changes"][-1][0] == follow["until"]
                    and all(sprite != 31 for sprite, _ in cold.actors(game)),
                    "q31 dismissal or follow-up order changed")
            tasks |= 1 << 57
        else:
            index = quest - 27
            place(game, rom, 12, ESCORTS[index])
            play(game, "N8,U2,N3")
            records.append(exchange(game, rom, groups, [(12, 68+index, 0)]))
            tasks |= 1 << (46 + 2*index)
            require(progress(game) == (tasks, quests, xp, 92+index), "Wrong escort on pickup")

            place(game, rom, 12, RECEIVER)
            play(game, "N8,U2,N3")
            tasks |= (1 << (47 + 2*index)) | (1 << (52+index))
            quests |= 1 << quest
            xp += 500
            calls = [(12, 4, 3+4*index)]
            if quests & (7 << 27) == 7 << 27:
                calls.append((12, 4, 15))
                tasks |= 1 << 56
                quests |= 1 << 30
            record = exchange(game, rom, groups, calls)
            records.append(record)
            require(game.u8(0x03000076 + 68 + index) == 2
                    and record["changes"][1][0] == record["messages"][2]["until"],
                    "Escort did not advance its own branch after delivery")
            if len(calls) == 2:
                final = record["messages"][-1]["until"]
                require(record["changes"][-1][0] == final,
                        "q30 did not finish its conversation before releasing the escort")
        if last:
            quests |= 1 << 32
        require(progress(game) == (tasks, quests, xp, 0),
                f"Wrong earned state after q{quest}, guide first = {first}")
        if quest == 31 or quests & (1 << 30):
            crossings.append(gate(game, rom, groups, last))
    require(crossings == [728, 759], "Missing denial or crossing")
    return dict(order=order, records=records, gate=crossings, xp=xp)


def audit(rom, core=cold.DEFAULT):
    groups = r3_dialogue.validate(r3_dialogue.encode(rom))
    with cast.Game(rom, core) as game:
        require(KNOWN.get(game.source) == "legacy1", "Use the standalone US Legacy I image")
        snapshot = cast.approach(game)
        route = flight(game, rom, groups)
        orders = []
        for first in (False, True):
            game.restore(snapshot)
            orders.append(escorts(game, rom, groups, first))
        control = defeat(game, rom, groups, snapshot)
    return dict(summary=dict(staged=True, flight_exit=73, combat_start=25, orders=len(orders),
                             combat_control={k: v for k, v in control.items() if k != 'progress'},
                             escort_xp=[row["xp"] for row in orders],
                             gate_y=[row["gate"] for row in orders]),
                image=game.source, core=game.digest, flight=route, deliveries=orders, defeat=control)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=cold.DEFAULT)
    parser.add_argument("--details", action="store_true", help="Include private progress and timings")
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
