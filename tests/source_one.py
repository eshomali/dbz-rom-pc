"""Cold cartridge comparison for US Legacy I. Private game data stays in memory."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

from tools.audit import r3_dialogue, r3_first
from tools.audit.cartridge import DEFAULT, Game, pad
from tools.inventory.rom import BUS, Image, Invalid, KNOWN, read_image, require


# All three runs start from power on. Each command is buttons then frame count.
# X/Y repeat A then release, Z repeats Start then release. N is no buttons.
START = "Z25,A2,N120,S2,N60,A2,N100,S2,N100,A2,N90,Y132,N80"
NORTH = ("L80,U152,R16,N12,A2,N10,X16,N5,D152,R88,D8,R16,N3,A2,N3,N5,N26,D6,N4,N3,A2,N3,X47,N5,"
         "U32,R80,N4,N3,A2,N3,X24,N5,L64,D38,N4,N3,A2,N3,X46,N5")
EAST = ("R88,U24,R4,N3,A2,N3,X24,N5,L64,D36,N3,A2,N3,N5,D16,L48,U20,N3,A2,N3,N5,D15,N3,A2,N3,X46,"
        "N5,L48,U4,L72,U152,R1,N3,A2,N3,X17,N5,D152,R104,D8,N3,A2,N3,X47,N5")
HOUSE = "U94,N80,L16,U32,R24,U10,N100,R52,N3,A2,N3,X18,N5,L40,D28,N30,L24,D36,R16,D44,N6,A2,N4"
FOREST = ("X821,N5,R82,N6,A2,N42,X9,N5,N50,R40,D272,N10,X35,N5,D216,L8,D24,L24,D8,L8,D8,L240,U16,"
          "L248,U248,L8,U16,L16,U104,L8,U200,N15,U7,L56,U16,L16,U24,L16,U16,L24,U16,L32,U40,L24,U16")
FRIENDS = ("L128,U8,L96,U160,L315,U40,L60,U136,r2,L194,U64,L112,L3,U128,R8,U16,R32,U8,R8,U24,"
           "R48,D8,R280,D40,N3,A2,N3,X173,N5,N3,A2,N3,X28,N5,R16,D2,N3,A2,N3,X225,N3,A2,N3,X26,"
           "N5,N3,A2,N3,X9,N5")
BANK = ("L64,D40,R8,D32,R24,D40,R8,D24,R16,D24,N3,A2,N3,X16,N5,L48,U24,L8,U128,R200,U48,L8,U88,"
        "U16,N3,A2,N3,X16,N5,R8,D120,L96,U88,L16,U8,L16,U56,R24,D32,R8,D64,L392,D128,L80,D32,X27,N5")
REMINDER = ("R24,D12,N3,A2,N3,N5,N3,A2,N3,N5,D12,N3,A2,N3,X175,N5,N3,A2,N3,X36,N5,U8,L104,U152,"
            "R4,N3,A2,N3,X17,N5,D152,R104,D16,N3,A2,N3,X47,N5,N3,A2,N3,X29,N5")
ROUTES = {"north-first": (START, NORTH, HOUSE, FOREST, FRIENDS),
          "east-first": (START, EAST, HOUSE, "X822,D3,N3,A2,N3,N5,U12,D24,N3,A2,N3,X27,N5"),
          "reminder": (START, REMINDER),
          "river": (START, NORTH, HOUSE, FOREST, BANK)}


def buttons(commands):
    repeated = {"X": ("A", 6), "Y": ("A", 4), "Z": ("S", 28)}
    for command in ",".join(commands).split(","):
        m = re.fullmatch(r"([A-Za-z]+)([1-9]\d{0,3})", command)
        require(m, "Malformed power-on input")
        key, count = m[1], int(m[2])
        if key in repeated:
            press, pause = repeated[key]
            for _ in range(count):
                yield press, 2
                yield "", pause
        else:
            key = "" if key == "N" else key
            pad(key)
            yield key, count


def active_line(g, rom, groups):
    """Match the live 51D0 frame to the renderer. Some branches share a text pointer."""
    stack = g.read(0x03007000, 4096)
    text = g.u32(0x02029DA8) - BUS
    selected = []
    # SP+12 holds group and starting entry. SP+16 holds the group's table.
    # The next words are the original arguments, group and pointer to a byte
    # advanced by 520C..5210 *before* this line is displayed.
    for m in re.finditer(rb"[\x00-\x4f]\0\0\0...[\x02-\x03]", stack, re.S):
        i = m.start()
        if i < 8 or i % 4 or stack[i-8] != stack[i]:
            continue
        table, group, cursor = struct.unpack_from("<III", stack, i-4)
        if table != rom.word(0x15BF28 + 4*group):
            continue
        if not (0x03000000 <= cursor < 0x03008000 or 0x02000000 <= cursor < 0x02040000):
            continue
        start = struct.unpack_from("<H", stack, i-6)[0]
        at = g.u8(cursor) - 1
        if not 0 <= start <= at < len(groups[group]):
            continue
        row = groups[group][at]
        if row["speaker"] == 255 or row["next"] != at + 1:
            continue
        addr = rom.pointer(table - BUS + 8*at + 4)
        if addr <= text <= rom.data.find(b"\0", addr, addr+4096):
            selected.append((group, start, at, row["speaker"]))
    require(len(selected) == 1, f"Missing or ambiguous Legacy I conversation at frame {g.frame}")
    require(g.u16(0x03000874) == (2 if selected[0][3] in (52, 98) else 24),
            "Portrait side disagrees with speaker")
    return selected[0]


def actors(g):
    count = g.u32(0x03000610)
    require(count <= 128, "Implausible Legacy I actor count")
    for i in range(count):
        a = g.u32(0x03000614 + 4*i)
        if 0x02000000 <= a <= 0x02040000 - 60:
            yield g.u8(a+21), g.u32(a+56)


def scene_state(g, mode):
    """Identify opening-scene dialogue and the exit fade by their live call frames."""
    if mode == 0x03007090:
        require(g.u32(mode-20) == BUS + 0x15A778 and g.u32(mode-12) == BUS + 0xCDD5,
                "Legacy I opening scene flash changed")
        return "flash"
    if mode == 0x03007154:
        require(g.u32(mode-16) == BUS + 0x15A788 and g.u32(mode-8) == BUS + 0xCD3B,
                "Legacy I exit fade is not scene 02")
        return f"fade{g.u32(mode-20)}"
    if mode == 0x030000E8:
        require(g.u32(0x03007544) == BUS + 0x15A788 and g.u32(0x0300754C) == BUS + 0x0EA7,
                "Legacy I exit still changed")
        return "still"
    if mode == 0x03000868 and g.u32(0x03007494) == BUS + 0xCC71 and g.u32(0x03007488) == BUS + 0x15A778:
        return f"talk{g.u32(0x03007484)}"
    return None


def capture(g, rom, groups, commands):
    messages, progress, cast, scene, camera = [], [], [], [], []
    prev = seen = lifecycle = command = position = None
    tracking = False
    for k, frames in buttons(commands):
        for _ in range(frames):
            g.step(k)
            mode = g.u32(0x03003B64)
            state = (int.from_bytes(g.read(0x03000028, 15), "little"),
                     int.from_bytes(g.read(0x03000038, 10), "little"), g.u32(0x030007D8))
            if state != seen:
                progress.append((g.frame, *state))
                seen = state
            room = g.u32(0x030005FC)
            if room == 0 and (mode == 0x0300010C or state[1] == 15):
                changes = tuple(sorted((sprite, cb) for sprite, cb in actors(g) if sprite in (49, 84, 78)))
                if changes != lifecycle:
                    cast.append((g.frame, changes))
                    lifecycle = changes
            if room == 0 and state[1] == 15:
                if mode == 0x0300010C:
                    tracking = False
                elif mode in (0x03007090, 0x03007154, 0x030000E8):
                    tracking = True
                current = scene_state(g, mode) if tracking else None
                if current != command:
                    scene.append((g.frame, current))
                    command = current
                if tracking:
                    xy = struct.unpack("<hh", g.read(0x03000608, 4))
                    if xy != position:
                        camera.append((g.frame, *xy))
                        position = xy
            line = active_line(g, rom, groups) if mode == 0x03000868 else None
            if line != prev:
                if prev:
                    messages[-1]["until"] = g.frame
                if line:
                    group, start, entry, speaker = line
                    messages.append(dict(frame=g.frame, room=room, group=group, start=start, entry=entry,
                                         speaker=speaker, camera=struct.unpack("<hh", g.read(0x03000608, 4))))
                prev = line
    require(prev is None and mode == 0x0300010C, "Legacy I route did not return to field control")
    return dict(frames=g.frame, messages=messages, progress=progress, cast=cast,
                scene=scene, camera=camera)

def receipts(order, extras=()):
    """Every bit change matters. Picking up a book, handing it over and paying are separate."""
    task = quest = xp = 0
    sequence = [(task, quest, xp)]
    for i in order:
        task |= 1 << (2*i)
        sequence.append((task, quest, xp))
        task |= 1 << (2*i + 1)
        quest |= 1 << i
        sequence.append((task, quest, xp))
        task |= 1 << (6+i)
        if quest == 7:
            quest |= 8
        sequence.append((task, quest, xp))
    xp = 350
    sequence.append((task, quest, xp))
    for bit, objective, gain in extras:
        task |= 1 << bit
        if objective is not None:
            quest |= 1 << objective
        sequence.append((task, quest, xp))
        if gain:
            xp += gain
            sequence.append((task, quest, xp))
    return sequence


def verify_cast(cast):
    """The two temporary actors enter frozen and exit before field control returns."""
    active, frozen, dismissed = 0x080057A9, 0x0800C185, 0x08002553
    script = [((49, active),), ((49, frozen),), ((49, frozen), (84, frozen)),
              ((49, dismissed), (84, frozen)), ((84, frozen),), ((84, dismissed),), (),
              ((78, frozen),), ((78, dismissed),), ()]
    require([actors for _, actors in cast] == script, "Legacy I opening scene actors changed")
    elapsed = [frame - cast[1][0] for frame, _ in cast[1:]]
    require(elapsed == [0, 30, 2457, 2458, 2459, 2460, 2556, 4801, 4802],
            "Legacy I opening scene timing changed")


def verify_lines(groups, messages, calls):
    expected = []
    for room, group, start in calls:
        span = r3_first.branch(groups[group], start)
        for n, sprite in enumerate(span["speakers"]):
            expected.append((room, group, start, start + n, sprite))
    require(len(messages) == len(expected), "Missing or repeated Legacy I talk")
    last = 0
    for row, wanted in zip(messages, expected, strict=True):
        require((row["room"], row["group"], row["start"], row["entry"], row["speaker"]) == wanted
                and last <= row["frame"] < row["until"]
                and (row["entry"] == row["start"] or last == row["frame"]),
                "Wrong speaker, selector, timing or room")
        last = row["until"]


def verify_camera(run, east):
    origin = run["cast"][1][0]
    frames = [(f-origin, state) for f, state in run["scene"]]
    # The moving actor affects the first pan by one frame. Other timing is
    # specific to these controller recordings, including the still dismissal.
    expected = [(0, "flash"), (30, None), (49 + int(east), "talk4"), (2256, None),
                (2289, "talk6"), (2392, None), (2598, "talk18"), (4800, None),
                (4802, "talk21"), (5192, "flash"), (5222, None)]
    if not east:
        expected.extend([(5262, "fade0"), (5326, None), (5330, "still"), (5361, "fade2"), (5425, None)])
    require(frames == expected, "Legacy I opening dialogue, scene or exit timing changed")
    steps = 10 if east else 9
    moves = [(0, 136, 128)] + [(30+i, 136+8*i, 128) for i in range(1, steps+1)]
    moves.extend((2280+i, 136+8*steps-i, 128) for i in range(1, 9))
    if not east:
        moves.append((5262, 158, 128))
    require([(f-origin, x, y) for f, x, y in run["camera"]] == moves,
            "Legacy I camera motion changed")


def verify(name, run, groups, index):
    east = name == "east-first"
    order = [1, 0, 2] if east else [0, 1, 2]
    island = index["i.island.return"]
    if name == "reminder":
        (group, intro), = index["i.island.roshi"]["approach"]
        first = island["approach"][0]
        verify_lines(groups, run["messages"], [
            (0, group, intro), (0, group, r3_first.branch(groups[group], intro)["resume"]),
            (0, *first), (0, group, r3_first.branch(groups[group], first[1])["resume"])])
        require([row[1:] for row in run["progress"]] == receipts(order)[:4]
                and not run["scene"] and not run["camera"], "Legacy I repeat paid or triggered a scene")
        return
    calls = [(0, *island["approach"][i]) for i in order]
    calls.extend((0, *p) for p in island["complete"])
    if east:
        calls.append((0, 66, 35))
    else:
        calls.append((2, 0, 6))
    extras = []
    if name == "north-first":
        for key in ("i.chiaotzu", "i.tien"):
            (group, start), = index[key]["approach"]
            calls.extend([(4, group, start), (4, group, r3_first.branch(groups[group], start)["resume"])])
        extras = [(23, 13, 500), (22, 12, 500)]
    elif name == "river":
        calls.append((4, *index["i.river.warning"]["approach"][0]))
        extras = [(13, None, 0), (14, None, 0), (114, 74, 0)]
    else:
        require(east, "Unknown Legacy I recording")
    require([row[1:] for row in run["progress"]] == receipts(order, extras),
            "Legacy I receipt order, bit or payout changed")
    verify_cast(run["cast"])
    msgs = run["messages"]
    verify_lines(groups, msgs, calls)
    # Book hand-ins complete when each conversation ends. q03 fires after
    # the last child, then grants XP before its own conversation.
    require([m["until"] for m in msgs if m["group"] == 66 and m["entry"] in (11, 13, 18)]
            == [run["progress"][n][0] for n in (2, 5, 8)]
            and run["progress"][8][0] < run["progress"][9][0] < run["progress"][10][0]
            < next(m["frame"] for m in msgs if (m["group"], m["entry"]) == (66, 20)),
            "Legacy I grant timing changed")
    verify_camera(run, east)


def audit(image, core=DEFAULT):
    rom = image if isinstance(image, Image) else Image(image)
    digest = hashlib.sha1(rom.data, usedforsecurity=False).hexdigest()
    require(KNOWN.get(digest) == "legacy1", "Use the US Legacy I image")
    groups = r3_dialogue.validate(r3_dialogue.encode(rom))
    index = r3_dialogue.objective_calls(rom, groups)
    runs = {}
    for name, commands in ROUTES.items():
        with Game(rom, core) as game:
            runs[name] = capture(game, rom, groups, commands)
            verify(name, runs[name], groups, index)
    observed = {(m["group"], m["entry"]) for r in runs.values() for m in r["messages"]}
    summary = dict(cold_runs=len(runs), frames=sum(run["frames"] for run in runs.values()),
                   spoken_entries=len(observed), book_orders=2, scenes=[0, 2], optional_meetings=3,
                   reminder=True)
    return dict(summary=summary, image=digest, core=game.digest, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--details", action="store_true", help="Include private structural observations")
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
