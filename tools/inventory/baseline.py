"""Audit the installed Buu pack by metadata, without reading pixel or audio data."""

from collections import Counter
import json
from pathlib import Path
import re

from .rom import Invalid, require

DIRECTIONS = ("up", "down", "left", "right")
MOVES = ("idle", "walk", "dash", "attack1", "attack2", "attack3", "guard", "hurt", "kiblast", "ko")


def covers(sprite, action):
    directions = sprite["animations"].get(action, {}).get("directions", {})
    for facing in DIRECTIONS:
        frames = directions.get(facing)
        if not frames:
            return False
        if any(not 0 <= frame["frame"] < len(sprite["frames"]) for frame in frames):
            return False
    return True


def read_pack(base: Path, digest: str):
    def document(name):
        with (base / name).open("rb") as stream:
            data = stream.read(4_194_305)
        require(len(data) <= 4_194_304, "oversized base metadata")
        return json.loads(data)

    def index(path, field, key="id"):
        rows = document(path)
        if field:
            rows = rows[field]
        require(isinstance(rows, list) and rows, "empty or malformed index")
        result = {}
        for row in rows:
            ident = row[key]
            require(re.fullmatch(r"[A-Za-z0-9_-]+", ident) and ident not in result,
                    "invalid or duplicate record key")
            result[ident] = row
        return result

    manifest = document("pack.json")
    require(manifest["id"] == "base" and manifest["source_rom"]["sha1"] == digest,
            "base pack does not match the Buu image")
    areas = index("world/areas.json", "areas", "key")
    maps = index("maps/index.json", "maps")
    for area in areas.values():
        require(all(name in maps for name in area["maps"]), "missing map reference")
    for key in maps:
        require((base / "maps" / key / "map.json").is_file(), "missing map file")

    scripts = {}
    for group in ("events", "inline"):
        rows = index("scripts/index.json", group)
        for key, row in rows.items():
            expected = f"scripts/{group}/{key}.rhai"
            require(row["file"] == expected and (base / expected).is_file(), "missing script")
        scripts[group] = len(rows)

    sprites = index("sprites/index.json", None)
    categories = Counter()
    players = {}
    for key, row in sprites.items():
        category = row["category"]
        require(category in {"enemy", "npc", "player", "boss", "effect", "item"}, "unknown sprite category")
        categories[category] += 1
        folder = base / "sprites" / key
        require((folder / "sheet.png").is_file() and (folder / "sprite.json").is_file(),
                "incomplete sprite set")
        if category != "player":
            continue
        sprite = document(f"sprites/{key}/sprite.json")
        number = row["sprite_index"]
        require(isinstance(number, int) and number not in players and sprite["id"] == key
                and sprite["sprite_index"] == number, "sprite identity mismatch")
        players[number] = {
            "animation_count": len(sprite["animations"]),
            "missing_core": [move for move in MOVES if not covers(sprite, move)],
            "transform": covers(sprite, "transform"),
        }

    sample = document("maps/area_01_010/objects.json")
    mansion = next(a for a in sample["areas"] if a["key"] == "1-10")
    objects = mansion["objects"]
    require(len(objects) == areas["1-10"]["objects"], "checkpoint object count mismatch")
    return {
        "areas": len(areas), "maps": len(maps), "scripts": scripts,
        "characters": len(index("characters/index.json", "characters")),
        "forms": len(index("forms/index.json", "forms")),
        "sprite_sets": len(sprites), "sprite_categories": categories,
        "player_sprites": players,
        "core_move_coverage": sum(not entry["missing_core"] for entry in players.values()),
        "checkpoint_1_10": {"objects": len(objects),
                            "save_points": sum(o["type"] == "save_point" for o in objects)},
    }


def scan(base: Path, digest: str):
    try:
        return read_pack(base, digest)
    except Invalid:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError, StopIteration, RecursionError):
        raise Invalid("incomplete or malformed local base pack") from None
