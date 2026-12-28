"""Check private era sheets without modifying content or loading player saves."""
import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image

DEFAULT = Path(__file__).resolve().parents[1] / "userdata/content"
DIRS = {"down", "up", "left", "right"}


def check(ok, context):
    if not ok:
        raise ValueError(context)


def frame(image, meta, label):
    x, y, width, height = (meta[k] for k in ("x", "y", "w", "h"))
    check(0 <= x < x + width <= image.width and 0 <= y < y + height <= image.height, label)
    pixels = image.crop((x, y, x + width, y + height))
    bounds = pixels.getbbox()
    check(bounds, f"Empty frame in {label}")
    ax, ay = meta["anchor"]["x"], meta["anchor"]["y"]
    check(-36 <= -ax and width - ax <= 52 and -60 <= -ay and height - ay <= 28, label)
    # Compare visible pixels, ignoring empty padding and changes of anchor.
    trimmed = pixels.crop(bounds)
    return (trimmed.size, trimmed.tobytes()), bounds[3] - ay, [-ax, -ay, width, height]


def scan(root):
    pack = root / "legacy-art"
    counts = Counter()
    lunges = []
    sheets = set()
    for path in sorted((pack / "sprites").glob("*/sprite.json")):
        meta = json.loads(path.read_bytes())
        index = meta["sprite_index"]
        check(index not in sheets and path.parent.name == meta["id"], path)
        sheets.add(index)
        player = index < 1000
        counts["players" if player else "actors"] += 1
        check(meta["footprint"] == [16, 8], path)
        boxes = meta["body_box"]
        check(set(boxes) == DIRS, f"Missing directional hit regions in {index}")
        for direction, (left, top, right, bottom) in boxes.items():
            check(left < right and top < bottom and -36 <= left and right <= 52
                  and -60 <= top and bottom <= 28, (index, direction, "body box"))
        if index == 1327:
            check(boxes["right"] == [-26, -58, 42, 10], "Dinosaur body lost the floor offset")
        if index == 1094:
            check(boxes["down"] == [-1, -6, 17, 6], "Wolf body was replaced by a humanoid box")
        with Image.open(path.with_name("sheet.png")) as atlas:
            rgba = atlas.convert("RGBA")
        frames = [frame(rgba, f, path) for f in meta["frames"]]
        anims = meta["animations"]
        raws = {a["raw_index"] for a in anims.values()}
        check(raws == (set(range(1, 23)) if player else {1, 2, 5, 8, 10}), path)
        seen = set()
        for name, anim in anims.items():
            check(set(anim["directions"]) == DIRS, (path, name))
            for facing, steps in anim["directions"].items():
                label = (index, name, facing)
                counts["directions"] += 1
                check(steps, label)
                for step in steps:
                    key = step["frame"]
                    check(0 <= key < len(frames) and step["duration_frames"] > 0, label)
                    check(step["box"] == frames[key][2], label)
                    counts["steps"] += 1
                    seen.add(key)
                if not player and name == "attack1":
                    check([s["duration_frames"] for s in steps] == [4] * 4 and not anim["loop"], label)
        check(seen == set(range(len(frames))), f"Unused atlas records in {path}")
        for direction in DIRS:
            def poses(name):
                return [frames[t["frame"]] for t in anims[name]["directions"][direction]]

            idle, ground, _ = poses("idle")[0]
            check(7 <= ground <= 8, (index, direction, ground))
            for name in ("guard", "attack1", "hurt", "walk"):
                check(any(cel[0] != idle for cel in poses(name)), (index, name, direction))
            if not player:
                starts = [poses(k)[0][0] for k in ("idle", "attack1", "guard", "hurt")]
                check(len(set(starts)) == 4, f"Indistinguishable first poses in {index} {direction}")
                check(poses("attack1")[-1][0] == idle, (index, direction))
                check(all(cel[1] == ground for cel in poses("guard")), (index, direction))
                for name in ("attack1", "guard"):
                    first = anims[name]["directions"][direction][0]["frame"]
                    record = meta["frames"][first]
                    if name == "guard":
                        check(record["fallback"] == "brace", (index, direction))
                    elif index in (1327, 1346):
                        check(record["source"]["row"] == 6 and not record["fallback"], (index, direction))
                    elif record["fallback"] == "lunge":
                        lunges.append(index)
        if player:
            for name in ("attack1", "attack2", "attack3"):
                for direction in DIRS:
                    cells = anims[name]["directions"][direction]
                    check(len({frames[t["frame"]][0] for t in cells}) > 1, (index, name, direction))
    for face in (48, 50, 51, 52, 54, 56, 91, 92, 93, 94):
        with Image.open(pack / "portraits" / f"legacy_{face:03}.png") as portrait:
            check(portrait.size == (64, 64) and portrait.convert("RGBA").getbbox(), face)
        counts["portraits"] += 1
    check(counts["players"] == 13 and counts["actors"] == 58, counts)
    check(len(set(lunges)) == 12 and len(lunges) == 48, lunges)
    print("PASS", dict(counts))
    print("Adapted lunges", sorted(set(lunges)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, default=DEFAULT)
    scan(parser.parse_args().content)
