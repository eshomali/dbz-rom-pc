"""Probe ordinary enemies in the two original games with staged room entries."""
import argparse
import json
from pathlib import Path
import struct

from tests import source_cast_one as cast, source_delivery_one as delivery
from tests.source_cast_two import arrival, set_ram
from tests.source_two import _pose, flight
from tools.inventory.rom import read_image, require
from .cartridge import DEFAULT, Game
from .r3_source_ii import flags
from .r5_sources_transit import ROOT, PICCOLO, close_range, observe


def focus(game, sprite, x, y):
    addresses = cast.objects(game)
    hero = game.u32(addresses[1] + 60)
    candidates = [a for a in addresses if game.u32(a + 56) == cast.CALLBACKS[2]
                  and game.u8(a + 21) == sprite]
    target = min(candidates, key=lambda a: abs(game.u16(a + 32) - x) + abs(game.u16(a + 34) - y))
    record = game.u32(target + 60)

    def state():
        return dict(frame=game.frame, area=game.u32(0x30005FC), hp=game.u32(hero + 76),
                    xp=game.u32(hero + 132), enemy_hp=game.u32(record + 76),
                    cls=game.u16(record), sprite=game.u8(target + 21),
                    at=[game.u16(target + 32), game.u16(target + 34)])
    return state


def fields_one(game, image):
    snap = cast.approach(game)
    neutral, respawn = [], []
    for room, x, y, sprite, cls, hp in (
            (4, 64, 536, 107, 2, 33), (4, 64, 632, 107, 2, 105),
            (5, 536, 312, 107, 2, 33), (5, 648, 480, 90, 1, 105),
            (9, 840, 328, 97, 0, 105), (28, 360, 600, 38, 20, 69),
            (34, 272, 216, 43, 23, 0), (5, 536, 400, 107, 2, 105)):
        game.restore(snap)
        delivery.jump(game, image, room, x, y)
        read = focus(game, sprite, x, y)
        before = read()
        game.step("", 361)
        after = read()
        require(before["hp"] == 105 and after["hp"] == hp and before["cls"] == cls
                and after["sprite"] == sprite and after["area"] == room, "wrong field response")
        neutral.append(dict(landing=[x, y], before=before, after=after))

    delivery.high_level(delivery.Branch(game, image, snap, "field"))
    for room, x, y, sprite, hp, xp in ((5, 536, 296, 107, 350, 70), (9, 840, 304, 97, 1, 5)):
        delivery.jump(game, image, room, x, y)
        read = focus(game, sprite, x, y)
        before = read()
        if room == 5:
            game.step("U", 2)
            game.step("A", 3)
            game.step("", 7)
        else:
            delivery.press(game, image, "U3,N2,A3,N5")
        game.step("", 100)
        defeat = read()
        delivery.jump(game, image, room, x, y)  # detour through room 8
        reload = focus(game, sprite, x, y)()
        require(before["enemy_hp"] == reload["enemy_hp"] == hp and defeat["enemy_hp"] == 0
                and before["xp"] + xp == defeat["xp"] == reload["xp"], "wrong kill or reload")
        respawn.append(dict(before=before, defeat=defeat, reload=reload))
    return dict(neutral=neutral, respawn=respawn)


def pickup(game):
    count = game.u32(0x3001124)
    require(count < 256, "invalid population")
    drops = sum(game.u32(game.u32(0x3001128 + 4 * i)) == 0x8024C90 for i in range(count))
    return [drops, game.u16(PICCOLO), game.u16(PICCOLO + 4)]


def barrier(game, image, snap):
    """Compare the north barrier when slot 6 is killed before slot 1 or 5."""
    cases = []
    for remaining, y in (((79, 84), 52), ((83, 84), 104), ((79,), 52)):
        prior = {n: n not in remaining for n in range(78, 85)}
        arrival(game, image, snap, 186, prior, 1, 25, ticks=640)
        _pose(game, (328, 169) if 84 in remaining else (112, 177))
        before = observe(game)
        require(len(before["enemies"]) == len(remaining), "bad barrier staging")
        for _ in range(30):
            state = observe(game)
            if remaining[-1] in flags(game) or not state["enemies"]:
                break
            x, v = state["xy"]
            target = min(state["enemies"], key=lambda e: abs(e[0] - x) + abs(e[1] - v))
            close_range(game, game.u32(0x3001FA8), target)
        game.step("", 80)
        defeat = observe(game)
        require(len(defeat["enemies"]) == len(remaining) - 1 and
                [i for i in range(78, 85) if i not in flags(game)] == list(remaining[:-1]),
                "wrong barrier enemy defeated")
        # Stage the approach, then walk up into the gate with the same input.
        _pose(game, (208, 126))
        game.step("U", 60)
        end = observe(game)
        require(end["area"] == 186 and end["xy"] == [208, y], "barrier response changed")
        cases.append(dict(remaining=remaining, before=before, defeat=defeat, end=end))
    return cases


def fields_two(game, image):
    flight(game)
    set_ram(game, PICCOLO, struct.pack("<4H", 650, 650, 150, 150))
    set_ram(game, PICCOLO + 10, bytes((0, 80, 0, 75, 0, 70)))
    snap = game.save()
    neutral, drops = [], []
    for room, x, y, hp, final in ((13, 248, 291, 640, 622), (180, 72, 280, 637, 625),
                                  (201, 176, 210, 627, 583)):
        arrival(game, image, snap, room, {}, 1, 50, ticks=640)
        _pose(game, (x, y))
        before = observe(game)
        game.step("", 220)
        after = observe(game)
        require(before["hp"] == hp and after["hp"] == final and after["area"] == room
                and before["enemies"] != after["enemies"], "wrong field response")
        neutral.append(dict(landing=[x, y], before=before, after=after))

    game.restore(snap)
    set_ram(game, PICCOLO, struct.pack("<4H", 250, 650, 30, 150))
    # Flag 28 clears the neighbouring room's introductory story sequence.
    arrival(game, image, game.save(), 13, {28: True}, 1, 10, ticks=640)
    _pose(game, (248, 291))
    start, before = game.save(), observe(game)
    require(len(before["enemies"]) == 8 and before["enemies"][0][2] == 65
            and before["xp"] == 4350, "wrong first encounter")
    for delay, expected in ((1, None), (4, [0, 305, 30]), (6, [0, 240, 45])):
        game.restore(start)
        game.step("", delay)
        changes = []
        for tick in range(66):
            key = ("UUUA     "[tick % 9].strip() if tick < 27 else
                   "LU" if 42 <= tick < 54 else "")
            game.step(key)
            state = pickup(game)
            if not changes or changes[-1][1] != state:
                changes.append([tick, state])
        after = observe(game)
        require(len(after["enemies"]) == 7 and after["xp"] == 4395 and after["leader"] == 1,
                "wrong defeat or reward")
        require([s for t, s in changes if s[0]] == ([[1, 240, 30]] if expected else [])
                and (not expected or expected in [s for t, s in changes]), "wrong pickup")
        drops.append(dict(delay=delay, changes=changes, after=after))

    # Move to the edge for this test only. Actual exits run both ways.
    _pose(game, (540, 421))
    game.step("R", 30)
    game.step("", 220)
    adjacent = observe(game)
    game.step("L", 46)
    game.step("", 220)
    reload = observe(game)
    require(adjacent["area"] == 12 and reload["area"] == 13 and len(reload["enemies"]) == 8
            and reload["enemies"][0][2] == 65 and reload["xp"] == 4395, "bad edge or respawn")
    return dict(neutral=neutral, before=before, drops=drops, adjacent=adjacent, reload=reload,
                barrier=barrier(game, image, snap))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    dest = args.out.resolve()
    require(dest.is_relative_to(ROOT / "checks"), "use a private checks path")
    game_id, _, image = read_image(args.image)
    require(game_id in ("legacy1", "legacy2"), "expected standalone US Legacy I or II")
    probe = fields_one if game_id == "legacy1" else fields_two
    with Game(image, args.core) as game:
        report = dict(source=game.source, core=game.digest, staged=True, **probe(game, image))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as stream:
        json.dump(report, stream)
    print(game_id, "staged field response, reward and reload passed")


if __name__ == "__main__":
    main()
