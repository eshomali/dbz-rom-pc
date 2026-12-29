"""Compare the 296–298 No. 17 transition with an isolated ALFE source game.

The opening uses buttons. Only the initial shore encounter is staged in a
disposable instance. After that all movement, hits, warps and camera changes
are the original game's response to controller input.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from tests.source_cast_two import arrival, set_ram
from tests.source_two import _pose, buttons, flight
from tools.inventory.rom import read_image, require
from .cartridge import DEFAULT, Game
from .r3_source_ii import area, flags

ROOT = Path(__file__).resolve().parents[2]
PICCOLO = 0x3000EB8


def point(game, actor):
    return [v >> 8 for v in struct.unpack("<ii", game.read(actor + 0x158, 8))]


def actors(game):
    n = game.u32(0x3001124)
    require(n <= 256, "invalid actor count")
    enemies, watchers = [], []
    for i in range(n):
        addr = game.u32(0x3001128 + i * 4)
        kind = game.u32(addr)
        if kind == 0x80252A4:
            enemies.append([*point(game, addr), game.u32(addr + 0x188)])
        if kind == 0x80257D0:
            watchers.append(point(game, addr))
    return enemies, watchers


def observe(game):
    player = game.u32(0x3001FA8)
    enemies, watchers = actors(game)
    return dict(frame=game.frame, area=area(game), xy=point(game, player) if player else None,
                enemies=enemies, watchers=watchers, leader=game.u8(0x3000E90),
                hp=game.u16(PICCOLO), xp=game.u32(PICCOLO + 16),
                flag146=146 in flags(game), sequence=game.u8(0x3001FDC),
                scroll=list(struct.unpack("<HH", game.read(0x4000010, 4))))


def approach(game, image):
    flight(game)
    # The staged arrival helper sets XP and unlocks the selected hero, but
    # does not level up the introductory training records. Give the source
    # instance a late-game stat block before loading the room.
    set_ram(game, PICCOLO, struct.pack("<4H", 650, 650, 150, 150))
    set_ram(game, PICCOLO + 10, bytes((0, 80, 0, 75, 0, 70)))
    arrival(game, image, game.save(), 296, {}, leader=1, level=50, ticks=640)
    _pose(game, (264, 230))


def close_range(game, hero, target):
    x, y = point(game, hero)
    u, v, _ = target
    dx, dy = u - x, v - y
    along = "L" if dx < 0 else "R"
    across = "U" if dy < 0 else "D"
    if max(abs(dx), abs(dy)) > 23:
        game.step(across if abs(dx) < 10 else along if abs(dy) < 10 else along + across, 6)
    else:
        aim = along if abs(dx) > abs(dy) else across
        game.step(aim + "A", 3)
        game.step(aim, 5)


def duel(game):
    # Use regular punches and pursue knockback. No new setup after approach.
    buttons(game, "A3N5*70")
    hits = []
    while area(game) == 296:
        require(game.frame < 16000, "shore fight timed out")
        hero = game.u32(0x3001FA8)
        enemies, _ = actors(game)
        if not hero or not enemies:
            game.step("")
            continue
        (u, v, hp), = enemies
        if not hits or hp != hits[-1][1]:
            hits.append((game.frame, hp))
        close_range(game, hero, (u, v, hp))
    require(len(hits) > 2 and hits[0][1] > 0 and hits[-1][1] == 0 and area(game) == 297,
            "missing first defeat or transit")
    return hits


def validate(rows):
    require(len(rows) == 1420 and all(r["frame"] == i + rows[0]["frame"]
                                       for i, r in enumerate(rows)), "broken frame sequence")
    require(all(r["area"] == (297 if i < 1194 else 298) and r["leader"] == 1
                and r["hp"] == rows[0]["hp"] > 0 and r["xp"] == rows[0]["xp"]
                and r["flag146"] == (i >= 514) for i, r in enumerate(rows)), "wrong transfer")
    require(rows[200]["watchers"] == [[200, 152], [224, 176]]
            and rows[200]["enemies"] == [[292, 176, 3550]]
            and rows[339]["enemies"] == [[384, 230, 3550]]
            and all(not r["enemies"] for r in rows[348:1419])
            and all(not r["watchers"] for r in rows[453:1194]), "wrong departure")
    require(rows[574]["sequence"] == 0 and all(r["xy"] == [336, 88] for r in rows[37:949])
            and all(r["scroll"] == [152, 56] for r in rows[200:575])
            and rows[668]["scroll"] == [223, 8] and rows[1180]["scroll"] == [424, 352],
            "camera or island position changed")
    require(rows[998]["xy"] == [434, 186] and rows[1180]["xy"] == [696, 448]
            and rows[1255]["xy"] == [-32, 128] and rows[1419]["xy"] == [160, 304]
            and rows[1419]["enemies"] == [[288, 232, 3550]], "wrong landing or next opponent")


def run(game, image):
    approach(game, image)
    start = observe(game)
    hits = duel(game)
    rows = []
    for tick in range(1420):
        row = observe(game)
        if tick in (200, 339, 450, 668, 998, 1180, 1360, 1419):
            row["pixels"] = hashlib.sha256(game.screen().tobytes()).hexdigest()
        rows.append(row)
        if tick == 948:
            island = game.save()
        if tick != 1419:
            game.step("A" if tick == 948 else "")
    validate(rows)
    require(start["xp"] == rows[-1]["xp"], "early XP")
    controls = {}
    for key in ("", "B", "R", "D"):
        game.restore(island)
        game.step(key, 5)
        game.step("", 480)
        state = observe(game)
        require(state["area"] == 297 and not state["enemies"] and state["flag146"]
                and state["xp"] == start["xp"] and state["hp"] == rows[-1]["hp"],
                "unexpected automatic flight or extra fight")
        controls[key or "neutral"] = state
    require(controls["neutral"]["xy"] == [336, 88] and controls["R"]["xy"][0] > 336
            and controls["D"]["xy"][1] > 88, "island control missing")
    return dict(source=game.source, core=game.digest, staged=True, start=start, hits=hits,
                transfer=rows, controls=controls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=DEFAULT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    game_id, _, image = read_image(args.image)
    require(game_id == "legacy2", "expected standalone US Legacy II")
    dest = args.out.resolve()
    require(dest.is_relative_to(ROOT / "checks"), "use a private checks path")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Game(image, args.core) as game:
        report = run(game, image)
    with dest.open("x", encoding="utf8") as stream:
        json.dump(report, stream)
    print("Staged ALFE shore, first defeat, island control, camera, flight and next opponent passed")


if __name__ == "__main__":
    main()
