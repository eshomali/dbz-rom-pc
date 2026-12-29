"""Additional isolated Legacy II probes for the transformation, beam and delivery routes."""
import argparse
import ctypes
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.source_cast_two import arrival
from tests.source_two import _pose, _screen, buttons, flight
from tools.audit.cartridge import Game
from tools.audit.r3_source_ii import area, flags
from tools.inventory.rom import BUS, read_image, require


def _vegeta(g, setup):
    setup(168, 2)
    _pose(g, (264, 310))
    record = 0x03000E9C + 28 * 2
    observations = []
    for i in range(225):
        buttons(g, "A4N4")
        if g.u32(0x03007D50) == BUS + 0x3D21F0 and g.u8(0x03001FDC):
            row = [g.u16(0x03007D58), g.u8(record + 8), g.u32(record + 20)]
            if not observations or observations[-1] != row:
                observations.append(row)
    require([2, 8, 0x41] in observations and [7, 8, 0x69] in observations
            and [8, 11, 0x69] in observations and 77 in flags(g)
            and g.u8(record + 8) == 8 and g.u32(record + 20) == 0x69,
            "unexpected Vegeta transformation")
    return dict(area=168, transitions=observations, final_form=8, flags=flags(g))


def _beam(g, setup):
    setup(287, 1)
    memory, size = g.regions[0x02000000]

    def write(address, value):
        offset = address - 0x02000000
        require(0 <= offset <= size - 4, "invalid actor address")
        ctypes.memmove(memory + offset, struct.pack("<I", value), 4)

    enemy, player = g.u32(0x03001128 + 6 * 4), g.u32(0x03001FA8)
    require(g.u32(enemy) == 0x080252A4 and g.u32(enemy + 0x188) == 5210
            and g.u32(player) == 0x08025604, "unexpected area 287 encounter")
    # Stage only the last hit. The ordinary enemy defeat callback starts the event.
    write(enemy + 0x188, 1)
    write(player + 0x158, 250 << 8)
    write(player + 0x15C, 244 << 8)
    buttons(g, "U3 N4 B3N3*34 U1N2U17 A3N3*36")
    event = 0x03007D70
    require(g.u32(enemy + 0x188) == 0 and g.u32(event) == BUS + 0x3E24A0,
            "missing defeat event")
    for tick in range(740):
        g.step("A" if tick % 8 < 4 else "")
        if g.u16(event + 8) == 8:
            break
    ram = g.read(0x02000000, size)
    signature = struct.pack("<I", 0x0802521C)
    require(ram.count(signature) == 1, "missing or ambiguous beam controller")
    command = 0x02000000 + ram.index(signature)
    require(g.u32(command + 16) == 132, "unexpected beam lead time")
    for duration in range(140, 0, -1):
        require(g.u32(command + 12) == duration and g.u16(event + 8) == 8,
                "unexpected beam duration")
        if duration == 70:
            require(_screen(g) == "d88bdecf31c537552bcd764cefa23e5deb009311bc8d156cb97d39c08aef7fe5",
                    "different beam frame")
        g.step()
    g.step("", 16)
    require(g.u16(event + 8) == 9, "missing continuation after beam")
    return dict(area=287, staged_enemy_hp=1, duration=140, following_cursor=9)


def _parts(g, setup):
    rows = []
    for i in range(3):
        held, done = 114 + i, 117 + i
        setup(246, 0, [113, held, *range(117, done)])
        _pose(g, (296, 390))
        buttons(g, "D43 N106")
        require(area(g) == 253 and held in flags(g), "lost cargo at south exit")
        g.step("", 1154)
        state = flags(g)
        buttons(g, "A4N4*40")
        require(state == [0, 1, *([93] if i == 2 else []), 113, *range(117, done + 1)]
                and state == flags(g) and g.u32(0x0300208C) == 1, "automatic delivery differs")
        rows.append(state)

    # A different branch starts with a real pickup, then takes a hit.
    setup(252, 0, [113])
    _pose(g, (248, 330))
    buttons(g, "U21 N8 A4 N55 D30 L19 D55 N116")
    require(area(g) == 246 and 114 in flags(g), "part did not leave the pickup room")
    buttons(g, "D1N2D135 A4N4*124")
    require(area(g) == 246 and flags(g) == [0, 1, 113] and g.u32(0x0300208C) == 1,
            "broken part retained")
    return dict(delivery_area=253, delivered=rows, break_area=246, after_break=flags(g))


def probes(g, image):
    flight(g)
    start = g.save()

    def setup(index, leader, bits=()):
        arrival(g, image, start, index, dict.fromkeys(bits, 1), leader, 50, ticks=640)

    return dict(mode="volatile", source=g.source, core=g.digest,
                transformation=_vegeta(g, setup), beam=_beam(g, setup), parts=_parts(g, setup))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    title, _, image = read_image(args.image)
    require(title == "legacy2", "use the standalone US Legacy II image")
    with Game(image) as game:
        result = probes(game, image)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
    print("Verified staged transformation, beam, three automatic deliveries and broken cargo")


if __name__ == "__main__":
    main()
