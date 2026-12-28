"""Compare encounter references, sprite metadata and converted poses locally."""
from collections import defaultdict
import json

from tools.inventory.baseline import DIRECTIONS, MOVES, covers
from tools.inventory.rom import Invalid, require

from . import encounters


def first_phases(rom, pack, steps):
    # Activation and defeat may be separate tasks for a single story fight.
    # Compare both the original placement and the graphic chosen by the route.
    positions = defaultdict(list)
    for s in [*steps, *encounters.rounds(steps)]:
        if not s["level"]:
            continue
        room = s["room"]
        if s["anchor"] == "Actor":
            path = pack / f"maps/l1_{room:02}/source.json"
            actors = json.loads(path.read_bytes())["actors"]
            positions[room, actors[s["args"][0]]["sprite"]].append(s["id"])
        if 400 <= s["icon"] < 509:
            positions[room, s["icon"] - 400].append(s["id"])
    for quest in json.loads((pack / "objectives.json").read_bytes())["quests"]:
        for i, task in enumerate(quest["tasks"]):
            if task["kind"] not in ("activate", "defeat"):
                continue
            actor = task["args"]["actor"]
            area = task["area"]
            links = sorted(set(positions[area, actor]))
            detail = (f'{task["kind"]} actor {actor} · area {area} · template {rom.byte(0x15A69C + actor)}')
            if actor == 104:
                detail += " · Vegeta changes actor after quest 51"
            detail += " · check role and timing" if links else " · no matching fight position or graphic"
            key = f'q{quest["id"]:02}.task{i:02}'
            yield "boss_phase", key, "review" if links else "gap", detail, " ".join(links)


def second_phases(rom, steps):
    rows = encounters.inspect(rom, steps)
    encounters.verify(rows)
    for (room, i), row in rows.items():
        ids = [s["id"] for s in row["bindings"]]
        yield ("boss_phase", f"{room}.{i}", "linked" if ids else "review",
               f"Area {room} · {encounters.describe(row)}", " ".join(ids))


def pose_checks(path, sprite):
    """Compare visible pixels, ignoring transparent padding and pose offsets."""
    try:
        from PIL import Image
    except ImportError:
        raise Invalid("install Pillow to compare converted poses") from None
    with Image.open(path) as sheet:
        require(sheet.size == (256, 384), "unexpected converted sheet size")
        pixels = sheet.convert("RGBA")
    frames = []
    for rect in sprite["frames"]:
        x, y, w, h = (rect[k] for k in ("x", "y", "w", "h"))
        require(0 <= x < x + w <= pixels.width and 0 <= y < y + h <= pixels.height,
                "converted frame outside sheet")
        tile = pixels.crop((x, y, x + w, y + h))
        bounds = tile.getbbox()
        if not bounds:
            return {"blank"}
        visible = tile.crop(bounds)
        frames.append((visible.size, visible.tobytes()))

    def poses(action, facing):
        for frame in sprite["animations"][action]["directions"][facing]:
            yield frames[frame["frame"]], frame.get("flip", False)

    return {move for move in ("attack1", "guard", "walk")
            if all(set(poses(move, d)) <= set(poses("idle", d)) for d in DIRECTIONS)}


def audit_art(content, routes):
    catalog = {}
    uses = defaultdict(list)
    phases = defaultdict(list)
    for steps in routes.values():
        for step in [*steps, *encounters.rounds(steps)]:
            if step["level"]:
                phases[step["id"]].append(step)
            if step["icon"] and step["id"] not in uses[step["icon"]]:
                uses[step["icon"]].append(step["id"])
    root = content / "base/sprites"
    for entry in json.loads((root / "index.json").read_bytes()):
        index = entry["sprite_index"]
        require(index not in catalog, "duplicate base sprite")
        source = json.loads((root / entry["id"] / "sprite.json").read_bytes())
        require(index == source["sprite_index"], "inconsistent sprite index")
        catalog[index] = source, set()
        player = entry["category"] == "player"
        detail = f'{entry["category"]} · {len(source["animations"])} actions'
        missing = [action for action in MOVES if player and not covers(source, action)]
        if missing:
            detail += " · check " + ", ".join(missing)
        yield ("buu", "sprite_sheet", str(index), "review" if missing else "installed",
               detail, " ".join(uses[index]))

    for game, pack in [("legacy1", "legacy-one"), ("legacy2", "legacy-two")]:
        manifest = "objectives.json" if game == "legacy1" else "journey.json"
        offset = 400 if game == "legacy1" else 700
        actors = json.loads((content / pack / manifest).read_bytes())["actors"]
        require(actors, "missing converted actor index")
        for actor in sorted(actors):
            index = offset + actor
            folder = content / pack / "sprites" / f"{index}_legacy_{actor:03d}"
            sprite = json.loads((folder / "sprite.json").read_bytes())
            require(index not in catalog and index == sprite["sprite_index"], "converted sprite index mismatch")
            require(all(covers(sprite, act) for act in ("idle", "walk", "attack1", "guard", "hurt")),
                    "bad converted animation reference")
            same = pose_checks(folder / "sheet.png", sprite)
            catalog[index] = sprite, same
            desc = f'Converted actor {actor} · {len(sprite["animations"])} actions'
            if same:
                desc += " · blank frame" if "blank" in same else " · matches idle on " + ", ".join(sorted(same))
            yield (game, "sprite_sheet", str(index), "review" if same else "installed", desc, " ".join(uses[index]))
    require(uses.keys() <= catalog.keys(), "unknown campaign graphic")
    for game, steps in routes.items():
        for step in steps:
            if not step["level"]:
                continue
            desc = [step["label"], f'floor {step["level"]}']
            for n, phase in enumerate(phases[step["id"]], 1):
                index = phase["icon"]
                sprite, same = catalog[index]
                desc.append(f"Round {n} sprite {index}")
                if "attack1" in same:
                    desc.append("Attack repeats idle in every direction")
                if "blank" in same:
                    desc.append("Blank frame")
                slots = {a["raw_index"] for a in sprite["animations"].values()}
                if 5 not in slots:
                    desc.append("No raw attack slot 5 · check in play")
                if index == 168:
                    desc.append("Majin soldier graphic before Buu saga")
            yield (game, "fight_art", step["id"], "review", " · ".join(desc), step["id"])
