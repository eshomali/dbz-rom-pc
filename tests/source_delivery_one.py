"""Staged US Legacy I delivery and combat controls. All results stay local."""

import argparse
import ctypes
from itertools import combinations, permutations
import json
from pathlib import Path
import struct

from tests import source_cast_one as cast
from tests.source_one import buttons
from tools.audit.cartridge import DEFAULT, Game
from tools.inventory.rom import Invalid, KNOWN, read_image, require


def mask(numbers):
    return sum(1 << n for n in numbers)


def write(game, address, data):
    require((address, len(data)) in {(cast.SCRATCH + 16, 4), (0x020132A8, 4)},
            "Unexpected delivery test write")
    host, size = game.regions[0x02000000]
    offset = address - 0x02000000
    require(game.loaded and host and 0 <= offset <= size - len(data), "Invalid volatile memory range")
    ctypes.memmove(host + offset, data, len(data))
    require(game.read(address, len(data)) == data, "Legacy I staging failed")


def jump(game, rom, area, x, y):
    # Let the cartridge perform each warp. Keep the quest and inventory state
    # across trips. Stage only a trigger and the requested landing coordinates.
    if game.u32(0x030005FC) == area:
        jump(game, rom, 8, 112, 128)
    trigger = cast.stage(game, rom, area)
    landing = struct.pack("<HH", x, y)
    write(game, cast.SCRATCH + 16, landing)
    for _ in range(20):
        game.step("U")
        if game.u32(0x030005FC) == area:
            break
    require(game.u32(0x030005FC) == area and game.read(cast.SCRATCH, 20) == trigger[:16] + landing
            and (game.u16(0x030007C0), game.u16(0x030007C2)) == (x*16, y*16),
            f"Wrong Legacy I arrival in area {area}")
    game.step("", 7)


def finish(game, entries):
    for i in range(550):
        if i >= 3 and game.u32(0x03003B64) == 0x0300010C:
            return
        game.step("A", 2)
        game.step("", 6)
        if game.u32(0x03003B64) == 0x03000868:
            entries.add(game.u32(0x02029DA8))
    require(False, "Original delivery conversation did not finish")


def press(game, rom, commands="U18,N4,A2,N4", line=None):
    for keys, frames in buttons([commands]):
        game.step(keys, frames)
    entries = set()
    finish(game, entries)
    if line:
        group, entry = line
        start = rom.pointer(rom.pointer(0x15BF28 + 4*group) + 8*entry + 4)
        end = rom.data.index(b"\0", start)
        require(any(start <= p - 0x08000000 <= end for p in entries),
                f"Missing Legacy I conversation {group}/{entry}")


class Branch:
    def __init__(self, game, rom, snapshot, name):
        game.restore(snapshot)
        self.game, self.rom, self.name = game, rom, name
        self.tasks, self.quests, self.xp = 0xCF, 3, 0
        self.inventory = bytearray(23)
        self.inventory[19] = 2
        self.rows = []
        self.check()

    def check(self, tasks=(), quests=(), xp=0, take=None, give=None):
        self.tasks |= mask(tasks)
        self.quests |= mask(quests)
        self.xp += xp
        if take is not None:
            self.inventory[take] -= 1
        if give is not None:
            self.inventory[give] += 1
        g = self.game
        actual = (int.from_bytes(g.read(0x03000028, 15), "little"),
                  int.from_bytes(g.read(cast.QUESTS, 10), "little"), g.u32(0x030007D8),
                  g.read(0x0300004E, 23))
        require(actual == (self.tasks, self.quests, self.xp, self.inventory),
                f"Wrong delivery state at {self.name} checkpoint {len(self.rows)}")
        self.rows.append(dict(frame=g.frame, room=g.u32(0x030005FC), tasks=hex(self.tasks),
                              quests=hex(self.quests), xp=self.xp,
                              inventory={i: n for i, n in enumerate(self.inventory) if n}))

    def visit(self, area, x, y, commands="U18,N4,A2,N4", line=None):
        jump(self.game, self.rom, area, x, y)
        press(self.game, self.rom, commands, line)


PICK = "U3,N3,A3,N5"
FOLLOW = "U5,N4,A3,N5"


def bridge(b, order):
    for k, item in enumerate(order):
        x, y = [(984, 792), (1120, 496), (712, 32)][item-5]
        b.visit(4, x, y, PICK)
        b.check((item+8,), (7,) if k == 2 else (), give=item)
    jump(b.game, b.rom, 4, 200, 448)
    for k in range(3):
        final = k == 2 and len(order) == 3
        press(b.game, b.rom, "U2,N4,A2,N4" if not k else "U18,N4,A2,N4", (59, 5) if final else None)
        if k >= len(order):
            b.check()
        else:
            b.check((16+k, 19+k), (10, 11) if final else (8+k,), 350 if final else 0,
                    take=sorted(order)[k], give=11 if final else None)
    if len(order) == 3:
        press(b.game, b.rom, line=(59, 10))
        b.check()


# Player landings 16 pixels below each of q17's five distinct pickup objects.
Q17 = ((112, 96), (80, 96), (152, 104), (96, 120), (136, 120))


def escort(b, case):
    item, order = case
    for step in order:
        if step == 5:
            b.visit(5, 344, 56, FOLLOW, (36, 0))
            b.check((9,), (4,))
            b.visit(7, 48, 144, line=(27, 2))
            b.check((10, 34, 39) if order[0] == 18 else (10, 34),
                    (5, 19) if order[0] == 18 else (5,), 500)
        else:
            b.visit(5, *Q17[item], PICK)
            b.check((28+item,), give=item)
            b.visit(5, 1048, 680, line=(8, 25))
            b.check((33, 35, 39) if order[0] == 5 else (33, 35),
                    (18, 19) if order[0] == 5 else (18,), 400, take=item)
    b.visit(5, 1048, 680, line=(8, 28))
    b.check()


def carried(b, order):
    # Test both pickup directions for every multi-item subset with q05
    # complete. Inventory changes only through normal pickup and talk inputs.
    b.visit(5, 344, 56, FOLLOW, (36, 0))
    b.check((9,), (4,))
    b.visit(7, 48, 144, line=(27, 2))
    b.check((10, 34), (5,), 500)
    for i, item in enumerate(order):
        b.visit(5, *Q17[item], PICK)
        b.check((28+item,), (17,) if i+1 == len(Q17) else (), give=item)
    b.visit(5, 1048, 680, line=(8, 25))
    b.check((33, 35, 39), (18, 19), 400, take=min(order))
    b.visit(5, 1048, 680, line=(8, 28))
    b.check()


def lab(b, both):
    def get_first():
        b.visit(16, 176, 136, FOLLOW, (9, 0))
        b.check((65,), (40,))
        b.visit(18, 96, 120, line=(50, 3))
        b.check((66,), (41,), give=21)

    if both:
        get_first()
    b.visit(17, 32, 296, PICK)
    b.check((68,), give=22)
    for i, item in enumerate((21, 22) if both else (22, 21)):
        if not both and i:
            get_first()
        b.visit(20, 120, 136, line=(13, 2 if item == 21 else 4))
        q = 42 if item == 21 else 43
        b.check((67, 70) if item == 21 else (69, 71), (q, 44) if i else (q,),
                1500 if item == 21 else 0, take=item, give=19 if item == 22 else None)
    b.visit(20, 120, 136, line=(13, 0))
    b.check()


def high_level(b):
    g = b.game
    b.visit(5, *Q17[0], PICK)
    b.check((28,), give=0)
    jump(g, b.rom, 5, 1048, 680)
    # Only this branch starts the active fighter near a late-game level.
    # A real delivery triggers the game's level computation and stat changes.
    player = cast.objects(g)[1]
    xp = g.u32(player+60) + 0x84
    require(xp == 0x020132A8 and g.u32(xp) == 0, "Unexpected Legacy I player record")
    write(g, xp, struct.pack("<I", 500000))
    press(g, b.rom, line=(8, 25))
    b.check((33, 35), (18,), 500400, take=0)
    require(g.u32(0x030007CC) == 9000, "Wrong staged fighter health")


def combat(b, order):
    high_level(b)
    g = b.game
    for i, sprite in enumerate(order):
        if i == 1:
            g.step("", {86: 18, 87: 39, 88: 0}[order[0]])
        x, y = {86: (152, 496), 87: (176, 544), 88: (232, 536)}[sprite]
        jump(g, b.rom, 17, x, y)
        actors = {g.u8(p+21): p for p in cast.objects(g) if g.u32(p+56) == cast.CALLBACKS[2]}
        require(set(order) & actors.keys() == set(order[i:]), "Wrong enemies on arrival")
        target = g.u32(actors[sprite]+60)
        require(g.u32(target+0x4C) == g.u32(target+0x50) == 7000, "Wrong initial enemy HP")
        press(g, b.rom, "U3,N2,A3,N5")
        g.step("", 100)
        finish(g, set())
        require(g.u32(target+0x4C) == 0, "Legacy I attack did not finish target")
        q = sprite - 41
        b.check((q+27, {45: 77, 46: 75, 47: 76}[q]), (q, 48) if i == 2 else (q,),
                2500 if i == 2 else 1000)
    b.visit(17, 128, 168, line=(17, 2))
    b.check()


def audit(rom, core=DEFAULT):
    runs = {}
    with Game(rom, core) as game:
        require(KNOWN.get(game.source) == "legacy1", "Use the US Legacy I image")
        start = cast.approach(game)
        cases = [(bridge, order) for n in range(4) for order in permutations((5, 6, 7), n)]
        cases.extend((escort, (item, order)) for item in range(5) for order in ((5, 18), (18, 5)))
        cases.extend([(lab, True), (lab, False)])
        cases.extend((combat, order) for order in permutations((86, 87, 88)))
        for size in range(2, len(Q17)+1):
            for order in combinations(range(len(Q17)), size):
                cases.extend([(carried, order), (carried, order[::-1])])
        for fn, order in cases:
            name = f"{fn.__name__} {order}"
            trial = Branch(game, rom, start, name)
            fn(trial, order)
            runs[name] = trial.rows
    counts = {fn.__name__: sum(action is fn for action, _ in cases)
              for fn in (bridge, escort, lab, combat, carried)}
    return dict(summary=dict(staged=len(runs), **counts, checks=sum(map(len, runs.values()))),
                image=game.source, core=game.digest, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(read_image(args.image)[2], args.core)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, RuntimeError) as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot open the image or libretro core")


if __name__ == "__main__":
    main()
