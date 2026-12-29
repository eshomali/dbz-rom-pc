"""Controller comparisons for the standalone US Legacy II game after volatile staging."""

import argparse
import json
from pathlib import Path
import struct

from tests.source_cast_two import arrival, set_ram
from tests.source_two import _pose, _screen, buttons, flight
from tools.audit.cartridge import Game
from tools.audit.r3_events import _trace
from tools.audit.r3_source_ii import area, flags
from tools.inventory.rom import BUS, read_image, require


def roster(slot):
    return 0x03000E9C + 28 * slot + 20


def active(game, record, script):
    return game.u8(0x03001FDC) and game.u32(record) == BUS + script


def check_sites(image, script, operations):
    # A cursor identifies a step, not which paths within the step ran.
    steps, _ = _trace(image, script)
    calls = {c["native"] for s in steps.values() for c in s.get("calls", [])}
    require(set(operations) <= calls, f"unexpected call table for {script:#x}")


# Room, flags, position, script, stack record, expected cursor, destination, extra flag, static sites.
SCENES = (
    (1, (), (140, 184), 0x3B7ADC, 0x03007D50, 9, 19, 2, (60, 86, 95, 96)),
    (10, (), (183, 155), 0x3B8E14, 0x03007D60, 4, 10, 8, (29, 30)),
    (12, (), (253, 215), 0x3B8EEC, 0x03007D60, 1, 176, 28, (45,)),
    (54, (), (140, 184), 0x3C0020, 0x03007D50, 1, 54, 23, (54,)),
    (65, (30, 34), (280, 980), 0x3C33F8, 0x03007CC0, 8, 65, 57, (80, 86)),
    (126, (), (96, 387), 0x3CABE0, 0x03007CC0, 5, 126, 39, (89,)),
    (215, (), (144, 244), 0x3D5E68, 0x03007D50, 2, 215, 90, (90,)),
    (256, (), (140, 184), 0x3DB220, 0x03007D50, 6, 258, 138, (99, 100)),
    (263, (143,), (100, 177), 0x3DDE0C, 0x03007D50, 22, 263, 144, (29, 30, 81)),
    (266, (), (100, 208), 0x3DF720, 0x03007D50, 40, 17, 129, (80, 81)),
    (295, (141,), (144, 96), 0x3E42F4, 0x03007D50, 39, 293, 143, (54, 78)),
)


def scene(game, image, checkpoint, case):
    room, initial, xy, script, record, cursor, dest, added, sites = case
    check_sites(image, script, sites)
    arrival(game, image, checkpoint, room, dict.fromkeys(initial, 1),
            3 if room == 1 else 0, 50, ticks=640)
    if room in (263, 266):
        for slot in range(5):
            set_ram(game, roster(slot), struct.pack("<I", 0x43))
    _pose(game, xy)
    if room in (65, 126):
        game.step("U", 10)
    changes = []
    for tick in range(4400):
        game.step("A" if tick % 8 < 4 else "")
        if active(game, record, script):
            state = (game.u16(record + 8), area(game), game.u8(0x03000E90),
                     [game.u8(roster(i)) for i in range(4)])
            if not changes or state != changes[-1][1]:
                changes.append((tick, state))
        elif changes and not game.u8(0x03001FDC):
            break
    else:
        raise ValueError(f"event did not finish in area {room}")
    states = [s for _, s in changes]
    require(any(s[0] == cursor for s in states) and area(game) == dest
            and added in flags(game), f"event outcome in area {room}")
    if room == 65:
        require(any(c == 4 and m[1] == 0x40 for c, _, _, m in states)
                and any(c == 5 and m[1] == 0x43 for c, _, _, m in states), "slot 1 unavailable")
    if room == 263:
        require((21, 263, 0, [67] * 4) in states and (22, 263, 1, [65, 67, 67, 65]) in states,
                "unexpected party change in area 263")
    if room == 266:
        require((18, 266, 0, [67] * 4) in states and (18, 17, 3, [67, 65, 67, 111]) in states,
                "party did not follow the transfer to area 17")
    return dict(room=room, script=script, changes=changes, area=area(game), flags=flags(game))


def forms(game, image, checkpoint):
    """Compare normal battle forms against already transformed arrivals."""
    script = 0x3E6620
    check_sites(image, script, [126, 90])
    results = []
    for slot, (before, after) in enumerate(((2, 5), (6, 7), (8, 11), (18, 18), (19, 20))):
        for initial in dict.fromkeys((before, after)):
            game.restore(checkpoint)
            address = 0x03000EA4 + 28 * slot
            set_ram(game, address, bytes([initial]))
            arrival(game, image, game.save(), 302, {}, slot, 50, ticks=640)
            _pose(game, (140, 184))
            samples = []
            for tick in range(150):
                buttons(game, "A4N4")
                if not game.u8(0x03001FDC):
                    break
                require(active(game, 0x03007D50, script), "unexpected form event")
                state = (game.u16(0x03007D58), game.u8(address))
                if not samples or samples[-1] != state:
                    samples.append(state)
            expected = 82 if initial != before else 102
            require(tick == expected and (10, initial) in samples and (12, after) in samples
                    and area(game) == 302 and game.u8(address) == after
                    and game.u8(0x03000E90) == slot, f"bad form transition for {slot}/{initial}")
            results.append(dict(slot=slot, initial=initial, samples=samples, frames=8 * (tick + 1)))
    return results


def effects(game, image, checkpoint):
    script = 0x3DAE70
    check_sites(image, script, [93, 94])
    arrival(game, image, checkpoint, 248, {124: 1}, 0, 50, ticks=640)
    _pose(game, (188, 505))
    buttons(game, "U20 N8 A4 N60")
    frames = {
        2051: "3a0779e351b233226cdf0aabaa38289619f9ec0318edd3bd91a243fbc66d54d0",
        2083: "c9a331f473c41735eecb0eaa56a7571bbb740f93e00a3ee419b7be55ddafa46e",
    }
    for tick in range(1, 5341):
        game.step("A" if (tick - 1) % 8 < 4 else "")
        if tick in (1962, 2005, 2051, 2053, 2083, 2159):
            require(active(game, 0x03007D50, script) and area(game) == 254
                    and game.u16(0x03007D58) == (28 if tick == 2159 else 27), "effect timing")
        if tick in (2005, 2053):
            count = game.read(0x02000000, 0x40000).count(struct.pack("<I", 0x08024BF0))
            require(count == (1 if tick == 2005 else 3), "unexpected effect queue")
        if tick in frames:
            require(_screen(game) == frames[tick], "unexpected impact frame")
    require(area(game) == 249 and not game.u8(0x03001FDC)
            and flags(game) == [0, 1, 124, 125, 126], "incomplete auxiliary scene")
    return dict(room=248, impacts=frames, area=area(game), flags=flags(game))


def duel(game, image, checkpoint):
    check_sites(image, 0x3B959C, [85])
    check_sites(image, 0x3B985C, [88, 94])
    game.restore(checkpoint)
    set_ram(game, 0x03000EA4, bytes([2]))  # Gohan's combat form
    arrival(game, image, game.save(), 14, {}, 0, 50, ticks=640)
    _pose(game, (116, 160))
    require(active(game, 0x03007D50, 0x3B959C), "missing fight introduction")
    buttons(game, "A4N4*123")
    actors = [game.u32(0x03001128 + 4 * i) for i in range(game.u32(0x03001124))]
    enemies = [a for a in actors if game.u32(a) == 0x080252A4]
    require(len(enemies) == 1 and game.u32(enemies[0] + 0x188) == 125, "wrong opponent")
    enemy = enemies[0]

    def distance(axis):
        player = game.u32(0x03001FA8)
        return (game.u32(enemy + axis) >> 8) - (game.u32(player + axis) >> 8)

    start = game.frame
    for _ in range(250):
        require(area(game) == 14, "left the fight early")
        if game.u32(enemy + 0x188) == 0:
            break
        dx, dy = distance(0x158), distance(0x15C)
        key = ("R" if dx > 0 else "L") if abs(dx) > abs(dy) else ("D" if dy > 0 else "U")
        gap = max(abs(dx), abs(dy))
        if gap <= 20:
            buttons(game, f"{key}1 A4 N6")
        else:
            game.step(key, min(gap - 10, 12))
    duration = game.frame - start
    require(duration == 1964 and game.u32(enemy + 0x188) == 0
            and active(game, 0x03007D70, 0x3B985C), "missing fight victory")
    buttons(game, "A4N4*168")
    require(area(game) == 19 and flags(game) == [0, 1, 9, 10] and not game.u8(0x03001FDC),
            "control did not return after victory")
    return dict(room=14, full_hp=125, fight_frames=duration, area=area(game), flags=flags(game))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    title, _, image = read_image(args.image)
    require(title == "legacy2", "use the standalone US Legacy II image")
    with Game(image) as game:
        flight(game)
        checkpoint = game.save()
        report = dict(mode="volatile", source=game.source, core=game.digest,
                      duel=duel(game, image, checkpoint), effects=effects(game, image, checkpoint),
                      scenes=[scene(game, image, checkpoint, case) for case in SCENES],
                      forms=forms(game, image, checkpoint))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    print(f"Verified {len(SCENES)} scenes, nine form cases, a full-health opponent and two impacts")


if __name__ == "__main__":
    main()
