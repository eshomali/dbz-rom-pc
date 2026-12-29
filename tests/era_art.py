"""Check private era sheets without modifying content or loading player saves."""
import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image

DEFAULT = Path(__file__).resolve().parents[1] / "userdata/content"
DIRS = {"down", "up", "left", "right"}
FORMER_LUNGES = {1004, 1009, 1010, 1014, 1015, 1047, 1054, 1057, 1060, 1068, 1070, 1071}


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
    revision = json.loads((pack / "pack.json").read_bytes())["revision"]
    check(revision in (1, 2, 3, 4, 5), revision)
    enhanced = revision >= 2
    counts = Counter()
    gestures = []
    sheets = set()
    for path in sorted((pack / "sprites").glob("*/sprite.json")):
        meta = json.loads(path.read_bytes())
        index = meta["sprite_index"]
        check(index not in sheets and path.parent.name == meta["id"], path)
        sheets.add(index)
        player = index < 1000
        cameo = meta.get("source", {}).get("role") == "cameo"
        patrol = meta.get("source", {}).get("role") == "patrol"
        counts["patrols" if patrol else "cameos" if cameo else "players" if player else "actors"] += 1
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
        custom = root / "legacy-art-overrides" / "sprites" / meta["id"] / "sheet.png"
        with Image.open(custom if custom.is_file() else path.with_name("sheet.png")) as atlas:
            rgba = atlas.convert("RGBA")
        frames = [frame(rgba, f, path) for f in meta["frames"]]
        anims = meta["animations"]
        raws = {a["raw_index"] for a in anims.values()}
        expected = set(range(1, 23)) if player else {1, 2, 5, 8, 10}
        if cameo:
            expected = {1, 2} if index == 1208 else {1}
        elif enhanced and not player and not patrol:
            expected.update({23, 24, 25})
        check(raws == expected and len(raws) == len(anims), path)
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
        if patrol:
            origin = meta["source"]
            check(revision >= 5 and meta["category"] == "enemy" and len(frames) == 60, path)
            check(index == origin["actor"] + {"ALGE": 1000, "ALFE": 1200}[origin["game"]], path)
            for direction in DIRS:
                idle = anims["idle"]["directions"][direction][0]["frame"]
                for name in ("guard", "attack1", "hurt"):
                    keys = [s["frame"] for s in anims[name]["directions"][direction]]
                    check(any(frames[k][0] != frames[idle][0] for k in keys), (index, name, direction))
            continue
        if cameo:
            if index == 1208:
                check(meta["category"] == "npc" and meta["source"]["game"] == "ALFE"
                      and meta["source"]["actor"] == 8 and len(frames) == 24, path)
                for name, row, count in (("idle", 0, 2), ("walk", 1, 4)):
                    for direction in DIRS:
                        steps = anims[name]["directions"][direction]
                        poses = [meta["frames"][step["frame"]]["source"] for step in steps]
                        check([(p["row"], p["step"], p["direction"]) for p in poses] ==
                              [(row, i, direction) for i in range(count)], (path, name, direction))
            else:
                check(len(frames) == 4 and set(anims) == {"idle"}, path)
            continue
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
                    if name == "guard" and enhanced:
                        check(record.get("adaptation") == "guard", (index, direction))
                    elif name == "guard":
                        check(record["fallback"] == "brace", (index, direction))
                    elif index in (1327, 1346):
                        check(record["source"]["row"] == 6 and not record["fallback"], (index, direction))
                    elif (record.get("adaptation") == "gesture" if enhanced else record["fallback"] == "lunge"):
                        gestures.append(index)
                if enhanced:
                    for action, ticks in (("windup", 12), ("guard", 30), ("charge", 16), ("release", 16),
                                          ("attack1", 16)):
                        steps = anims[action]["directions"][direction]
                        check(sum(s["duration_frames"] for s in steps) == ticks, (index, action, direction))
                    for action in ("windup", "guard", "charge", "release"):
                        check(len(set(pose[0] for pose in poses(action))) >= 2, (index, action, direction))
                    if index in FORMER_LUNGES | {1254}:
                        check(len({pose[0] for pose in poses("attack1")}) == 4, (index, direction, "strike"))
                    check(poses("release")[-1][0] == idle, (index, direction, "release"))
                    check(not any(f.get("fallback") in ("lunge", "brace") for f in meta["frames"]), index)
        if player:
            for name in ("attack1", "attack2", "attack3"):
                for direction in DIRS:
                    cells = anims[name]["directions"][direction]
                    check(len({frames[t["frame"]][0] for t in cells}) > 1, (index, name, direction))
    faces = [48, 50, 51, 52, 54, 56, 91, 92, 93, 94]
    if enhanced:
        faces += [53, 90, 95]
    for face in faces:
        relative = Path("portraits") / f"legacy_{face:03}.png"
        custom = root / "legacy-art-overrides" / relative
        with Image.open(custom if custom.is_file() else pack / relative) as portrait:
            check(portrait.size == (64, 64) and portrait.convert("RGBA").getbbox(), face)
        counts["portraits"] += 1
    check(counts["players"] == 13 and counts["actors"] == 58 + enhanced, counts)
    check(counts["cameos"] == {1: 0, 2: 0, 3: 12, 4: 13, 5: 13}[revision], counts)
    check(counts["patrols"] == (56 if revision >= 5 else 0), counts)
    check((1208 in sheets) == (revision >= 4), revision)
    expected = FORMER_LUNGES | ({1254} if enhanced else set())
    check(Counter(gestures) == Counter({i: 4 for i in expected}), gestures)
    print("PASS", dict(counts))
    print("New directional gestures" if enhanced else "Adapted lunges", sorted(expected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, default=DEFAULT)
    scan(parser.parse_args().content)
