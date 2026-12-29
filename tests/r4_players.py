"""Compare mounted R4 player metadata and generated poses with the owner's US image."""

import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image

from tools.inventory.rom import Invalid, read_image, require


ROOT = Path(__file__).resolve().parents[1]
FACES = {0: 48, 1: 50, 2: 51, 3: 52, 4: 53, 5: 54, 12: 90,
         13: 92, 14: 93, 15: 92, 16: 93, 17: 94, 18: 95}
DIRECTIONS = ("down", "up", "left", "right")


class Sheet:
    def __init__(self, pack, index):
        files = list((pack / "sprites").glob(f"{index:03}_*/sprite.json"))
        require(len(files) == 1, f"Missing or duplicate sheet {index}")
        self.meta = json.loads(files[0].read_bytes())
        require(self.meta["sprite_index"] == index, "Wrong player sheet")
        self.actions = self.meta["animations"]
        with Image.open(files[0].with_name("sheet.png")) as atlas:
            self.atlas = atlas.convert("RGBA")

    def frame(self, name, facing, k=0):
        data = self.actions[name]["directions"][facing][k]
        record = self.meta["frames"][data["frame"]]
        x, y, w, h = (record[key] for key in ("x", "y", "w", "h"))
        return record, self.atlas.crop((x, y, x+w, y+h))


def timing(original, player):
    tracks = 0
    for name, source in original.actions.items():
        target = player.actions[name]
        require((source["raw_index"], source["loop"]) == (target["raw_index"], target["loop"]),
                f"Wrong animation binding for {name}")
        for facing in DIRECTIONS:
            def durations(action):
                return [s["duration_frames"] for s in action["directions"][facing]]
            require(durations(target) == durations(source), f"Changed controller clock for {name}")
            tracks += 1
    return tracks


def source_check(rom, form, player):
    entry = 0x1D967C + 20*form
    actor = rom.byte(entry+1)
    require(rom.byte(entry+2) == FACES[form] + 8 and player.meta["source_form"] == form
            and player.meta["source_actor"] == actor, f"Wrong face or actor for form {form}")
    row = rom.pointer(0x3B4E74 + 4*actor)
    require(list(rom.data[row+3:row+5]) == player.meta["footprint"] == [16, 8], "Wrong footprint")
    for i, facing in enumerate(DIRECTIONS):
        for name, action in player.actions.items():
            if name == "guard":
                continue
            for k, step in enumerate(action["directions"][facing]):
                which = action["source_actions"][k]
                index = action["source_frames"][k]
                src = rom.pointer(row + 76 + 16*which + 4*i) + 12*index
                require(player.meta["frames"][step["frame"]]["source_record"] == src,
                        f"Wrong pose on form {form}, {name} {facing}")


def stance(player, facing):
    guard, pixels = player.frame("guard", facing)
    ready, charge = player.frame("kiblast", facing)
    release, extended = player.frame("kiblast", facing, 2)
    side = facing in ("left", "right")
    lower = release if side else ready
    upper = release if side and player.meta["source_form"] < 6 else ready
    refs = [upper["source_record"], lower["source_record"]]
    require(guard.get("fallback") == "brace" and guard["source_records"] == refs
            and guard["anchor"] == ready["anchor"], "Unmarked or borrowed guard")
    source = extended if side else charge
    require(pixels.crop((0, 27, pixels.width, 32)).tobytes() ==
            source.crop((0, 27, pixels.width, 32)).tobytes(), "Guard moved a planted boot")
    require(pixels.tobytes() not in [charge.tobytes(), extended.tobytes()], "Guard duplicates blast")
    for name, count in (("idle", 2), ("walk", 4), ("guard", 1)):
        for k in range(count):
            meta, frame = player.frame(name, facing, k)
            require(frame.getbbox() and frame.getbbox()[3] - meta["anchor"]["y"] == 8,
                    f"Player {name} left the floor in {facing}")


def clearance(pack, root):
    # Compare against the actual effect geometry and the three offsets
    # used by era_halo for the mallet. Ignore opponent-only action slots.
    mallet = Sheet(pack, 1053)
    halo = json.loads((root/"base/effects/halo/effect.json").read_bytes())["frames"][0]
    bottom = halo["h"] - halo["anchor"]["y"]
    count = 0
    for facing in DIRECTIONS:
        for name in ("idle", "walk", "attack1", "guard", "hurt"):
            for k, _ in enumerate(mallet.actions[name]["directions"][facing]):
                meta, pixels = mallet.frame(name, facing, k)
                top = pixels.getbbox()[1] - meta["anchor"]["y"]
                swing = name == "attack1" and k < 2
                offset = (-37 if facing in ("down", "up") else -31) if swing else -45
                require(top > offset + bottom, f"Mallet and halo overlap at {name} {facing} {k}")
                count += 1
    return count


def palette_check(pack, root):
    # Check the actual mounted IDs used by wf-render::legacy_palette. The
    # generated layer and fallback actors come from different converters.
    palette = json.loads((root/"base/ui/palette.json").read_bytes())["colors"]
    opaque = [bytes.fromhex(c.lstrip("#")) for c in palette[1:256]]
    figures = ((446, root/"legacy-one", 400), (753, root/"legacy-two", 700),
               (828, root/"legacy-two", 700), (1254, pack, 1200))
    mapped = {}
    for index, source, base in figures:
        figure = Sheet(source, index)
        role = "era_actor" if index >= 1000 else "legacy"
        require(figure.meta["id"] == f"{index}_{role}_{index-base:03}", "Unexpected figure ID")
        colors = {bytes(rgb[:3]) for _, rgb in figure.atlas.getcolors(65536) if rgb[3]}
        def nearest(c):
            return min(opaque, key=lambda p: sum((a-b)**2 for a, b in zip(c, p)))
        before = len((colors & set(opaque)) | {opaque[0]})
        after = len({nearest(c) for c in colors})
        require(after > before and after >= 8, f"Collapsed UI palette for sheet {index}")
        mapped[index] = after
    return mapped


def audit(rom, root, art=None):
    pack = art or root / "legacy-art"
    atlas, tracks = {}, 0
    for form in FACES:
        player = Sheet(pack, 900+form)
        stock = (104 if form in (4, 5) else 98) if form < 6 else (261 if form in (14, 16, 17) else 260)
        tracks += timing(Sheet(root/"base", stock), player)
        source_check(rom, form, player)
        for facing in DIRECTIONS:
            stance(player, facing)
        atlas[form] = player.atlas.tobytes()

    pairs = {(x, y) for x in FACES for y in FACES if x < y and atlas[x] == atlas[y]}
    require(pairs == {(13, 15), (14, 16)}, f"Incorrect outfit sharing {pairs}")
    # Legacy II still supplies matching pre-art actors. Check their visible
    # idle pose rather than comparing atlas sizes or sprite names.
    for actor, form in ((753, 0), (828, 12)):
        earlier, player = Sheet(root/"legacy-two", actor), Sheet(pack, 900+form)
        for facing in DIRECTIONS:
            require(earlier.frame("idle", facing)[1].tobytes() == player.frame("idle", facing)[1].tobytes(),
                    f"Wrong fallback identity {actor}")
    portraits = Counter()
    for face in set(FACES.values()) | {56, 91}:
        with Image.open(pack / f"portraits/legacy_{face:03}.png") as image:
            require(image.size == (64, 64) and image.convert("RGBA").getbbox(), "Missing portrait pixels")
            portraits[image.convert("RGBA").tobytes()] += 1
    require(len(portraits) == 13, "Two different portrait IDs share an image")
    return dict(figure_colors=palette_check(pack, root), forms=len(atlas), outfits=len(set(atlas.values())), portraits=len(portraits),
                controller_tracks=tracks, guards=4*len(atlas), mallet_frames=clearance(pack, root))


def opening(rom):
    # Compare the source outfits alongside the existing cold checkpoints.
    from tests import source_two
    observed, rows = {}, []
    with source_two.Game(rom) as game:
        source_two.flight(game)
        for label, sequence in {"flight": "", **source_two.STEPS}.items():
            source_two.buttons(game, sequence)
            row = source_two.source.observe(game, label)
            rows.append(row)
            observed[label] = game.u8(0x03000EA4 + 28 * row["leader"])
        source_two.source.check_cold(dict(mode="cold", source=game.source, core=game.digest, rows=rows))
        require(game.frame == 43815 and observed == {
            "flight": 18, "bedroom": 3, "book": 3, "refused": 3, "duel": 3, "victory": 3,
            "awake": 3, "return": 3, "crossed": 3, "hill": 1, "wild": 1,
        }, "Wrong Legacy II opening outfit")
        return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT/"userdata/content")
    parser.add_argument("--art", type=Path, help="Use a separate staged legacy-art folder")
    parser.add_argument("--opening", action="store_true", help="Also check the cold Legacy II control route")
    args = parser.parse_args()
    try:
        title, _, rom = read_image(args.image)
        require(title == "legacy2", "Use the standalone US Legacy II image")
        result = audit(rom, args.content, args.art)
        if args.opening:
            result["opening_forms"] = opening(rom)
        print(json.dumps(result))
    except Invalid as exc:
        parser.error(str(exc))
    except (OSError, IndexError, ValueError, KeyError, TypeError, RuntimeError):
        parser.error("Missing or invalid local content")


if __name__ == "__main__":
    main()
