"""Check the Legacy I field items in staged cartridge rooms with ordinary inputs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from tests import source_cast_one as cast
from tests.source_delivery_one import finish, jump
from tests.source_quests_one import play
from tools.audit.cartridge import DEFAULT, Game
from tools.audit.r7_first import POPUPS, placements
from tools.inventory.rom import BUS, Invalid, KNOWN, read_image, require

MODE, FIELD, ITEM, TEXT = 0x03003B64, 0x0300010C, 0x03000864, 0x02029DA8
BAG, FLIGHT, XP = 0x0300004E, 0x030007AC, 0x030007D8
PICKUP, OBSTACLE, DISABLED = 0x0800D03D, 0x0800689B, 0x08002553


def actor(game, at, callback, item=None):
    count = game.u32(0x03000610)
    require(count <= 256, "Unexpected actor count")
    for index in range(count):
        addr = game.u32(0x03000614 + 4 * index)
        if (0x02000000 <= addr <= 0x02040000 - 64 and game.u32(addr + 56) == callback
                and (game.u16(addr + 32), game.u16(addr + 34)) == at
                and (item is None or game.u32(addr + 60) == item)):
            return addr
    return None


def stage(game, rom, row, side="U", distance=16):
    dx, dy = {"U": (0, 1), "D": (0, -1), "L": (1, 0), "R": (-1, 0)}[side]
    x, y = row["at"]
    jump(game, rom, row["room"], x + distance * dx, y + distance * dy)
    if game.u32(MODE) != FIELD:
        finish(game, set())
    a = actor(game, row["at"], PICKUP, row["item"])
    require(a, f"Missing field actor at {row['room']}/{row['index']}")
    require(bool(actor(game, row["at"], OBSTACLE)) == (row["cover"] is not None),
            "Obstacle and field pickup differ from source")
    return a


def check_pickup(game, rom, row, addr):
    before = bytearray(game.read(BAG, 31))
    xp = game.u32(XP)
    item = row["item"]
    game.step("A")
    if item >= 31:
        if game.u32(addr + 36) != 900:
            return False
        require(game.u32(MODE) == FIELD and game.u8(FLIGHT + 1) == game.u8(FLIGHT),
                "Flight pickup did not fill starter gauge")
    else:
        if game.u32(MODE) != ITEM or game.u32(TEXT) != rom.word(POPUPS + 4 * item):
            return False
        before[item] += 1
        finish(game, set())
    # Same-name herbs share text. Check the exact actor, too.
    if game.u32(addr + 56) != DISABLED:
        return False
    require(game.read(BAG, 31) == before and game.u32(XP) == xp,
            "Wrong field reward or unexpected XP")
    return True


def collect(game, rom, start, row):
    # Distance, direction and shots are trial controls. Start a fresh branch
    # from the original house approach for each attempt.
    covered = row["cover"] is not None
    if covered:
        trials = [(side, 16, 1) for side in "UDLR"] + [
            (side, distance, count) for distance, count in [(16, 3), (32, 3), (48, 6)]
            for side in "UD"]
    else:
        trials = [(side, 16, 0) for side in "UDLR"]
    for side, distance, shots in trials:
        game.restore(start)
        addr = stage(game, rom, row, side, distance)
        if shots:
            play(game, f"{side}{1 if distance == 48 else 5},N1")
            for _ in range(shots):
                play(game, "B2,N25" if shots == 6 else "B2,N32")
            if actor(game, row["at"], OBSTACLE):
                continue
        for attempt in range(4):
            play(game, f"{side}{max(9, distance - 7)},N1")
            if check_pickup(game, rom, row, addr):
                return [side, distance, shots, attempt + 1]
            if game.u32(MODE) != FIELD:
                break
            game.step("", 8)
    return None


def blocked(game, rom, start, row):
    # Stand on the walkable strip west of the room 14 obstacle. The B
    # dispatcher returns early here. A at close range meets the obstacle.
    game.restore(start)
    addr = stage(game, rom, row, "R", 48)
    before = game.read(BAG, 31)
    play(game, "R4,N1,B2,N30,R36,N1,A1,N30")
    require(game.u32(MODE) == FIELD and game.read(BAG, 31) == before
            and actor(game, row["at"], OBSTACLE)
            and actor(game, row["at"], PICKUP) == addr,
            "Room 14 obstruction result changed")


def repeat_checks(game, rom, start, rows):
    by_location = {(r["room"], r["index"]): r for r in rows}
    for slot, count, rejected in [(0, 6, 0x5C2F36), (3, 1, 0x5C2F5B)]:
        game.restore(start)
        row = by_location[2, slot]
        for _ in range(count):
            addr = stage(game, rom, row)
            play(game, "U9,N1")
            require(check_pickup(game, rom, row, addr), "Room reload lost a supply")
        # Return with a full bag. Refusal must not remove the object.
        before = game.read(BAG, 31)
        addr = stage(game, rom, row)
        play(game, "U9,N1,A1")
        require(game.u32(MODE) == ITEM and game.u32(TEXT) == BUS + rejected,
                "Missing full-bag feedback")
        finish(game, set())
        require(game.read(BAG, 31) == before and game.u32(addr + 56) == PICKUP,
                "Full bag consumed field actor or changed inventory")

    for item, key in [(31, (2, 6)), (32, (4, 3)), (33, (3, 0))]:
        game.restore(start)
        row = by_location[key]
        addr = stage(game, rom, row)
        require(row["item"] == item and game.read(FLIGHT, 2) == bytes([6, 6]), "Wrong flight start")
        play(game, "r1,D12,U12,r1,N38,U9,N1")
        require(game.u8(FLIGHT + 1) == 3 and check_pickup(game, rom, row, addr),
                "Flight charge did not recover")
        game.step("", 900)
        require(game.u32(addr + 36) == 0 and game.u32(addr + 56) == DISABLED,
                "Flight pickup returned early")
        game.step()
        require(game.u32(addr + 56) == PICKUP and check_pickup(game, rom, row, addr),
                "Flight pickup failed to reappear")


def audit(rom, core=DEFAULT):
    rows = list(placements(rom))
    with Game(rom, core) as game:
        require(KNOWN.get(game.source) == "legacy1", "Use standalone US Legacy I")
        start = cast.approach(game)
        results = []
        for row in rows:
            if row["room"] == 14:
                blocked(game, rom, start, row)
                controls = None
            else:
                controls = collect(game, rom, start, row)
                require(controls, f"Pickup failed at {row['room']}/{row['index']}")
            results.append({**row, "controls": controls})
        accepted = [r for r in results if r["controls"]]
        require(len(results) == 234 and len(accepted) == 233, "Field count changed")
        repeat_checks(game, rom, start, rows)
    return dict(image=game.source, core=game.digest, rows=results,
                summary=dict(staged=True, actors=len(results), collected=len(accepted),
                             bag_caps=[6, 3], flight_repeats=3,
                             via_obstacle=sum(r["cover"] is not None for r in accepted),
                             blocked=len(results)-len(accepted), by_id=Counter(r["item"] for r in accepted)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--details", action="store_true", help="Include private local placement data")
    args = parser.parse_args()
    try:
        title, _, rom = read_image(args.image)
        require(title == "legacy1", "Use standalone US Legacy I")
        result = audit(rom, args.core)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, RuntimeError) as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot read the local image or core")


if __name__ == "__main__":
    main()
