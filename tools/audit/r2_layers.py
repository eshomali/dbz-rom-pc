"""Check the private Legacy II map stack and preview the actual winning files."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import tempfile

from PIL import Image

from tools.inventory.legacy2 import AREAS
from tools.inventory.rom import Invalid, read_image, require
from .__main__ import ROOT
from .readiness_layers import Layers

UNIT = 1024
TILE = 8 * UNIT
SCREEN = (240, 160)
NORMAL = (UNIT, UNIT, 0, 0)
OPAQUE = (0, 16, 0)


def header(image, index):
    """The flight renderer has no traversable field. Never index an effect as a tile grid."""
    m = image.pointer(image.pointer(AREAS + index * 56 + 44)) - 4
    size = tuple(image.half(m + 12 + 2 * j) + side - 1 for j, side in enumerate(SCREEN))
    require(all(side <= n <= 2048 and not n % 8 for n, side in zip(size, SCREEN)), "invalid field size")
    scroll, effects = {}, []
    for bg in range(4):
        layer = image.pointer(m + 24 + 4 * bg)
        kind = image.pointer(layer)
        if kind == 0x4FCD:
            effects.append(bg)
            continue
        require(kind == 0x56A1, "unclassified background")
        count = image.byte(layer + 20) * image.byte(layer + 21)
        if any(image.word(p) for p in image.records(layer + 24, count, 4)):
            scroll[bg] = tuple(image.word(layer + k) for k in (4, 8, 12, 16))
    mask = sum(1 << bg for bg in scroll)
    control = image.half(m + 4)
    alpha = OPAQUE
    if control & 0xC0 == 0x40 and control & mask and (control >> 8) & mask:
        alpha = (control, image.byte(m + 6), image.byte(m + 7))
    return size, scroll, effects, alpha


def props(obj):
    values = {p["name"]: p["value"] for p in obj["properties"]}
    require(len(values) == len(obj["properties"]), "ambiguous Tiled property")
    return values


def describe(data, size):
    """Check a loader-compatible subset. Reject unsupported override formats explicitly."""
    width, height = data["width"], data["height"]
    limit = tuple(n - side for n, side in zip(size, SCREEN))
    p = props(data)
    require((data["tilewidth"], data["tileheight"]) == (8, 8)
            and size == (width * 8, height * 8) == (p["world_w_px"], p["world_h_px"])
            and (p["camera_max_x"], p["camera_max_y"]) == limit, "map/camera bounds mismatch")
    alpha = (p.get("bldcnt", 0), p.get("blend_eva", 16), p.get("blend_evb", 0))
    require(0 <= alpha[0] <= 65535 and (alpha[0] & 0xC0) in (0, 0x40)
            and all(0 <= t <= 16 for t in alpha[1:]), "unsupported blend mode or weights")
    layers = {}
    for layer in data["layers"]:
        if layer["type"] != "tilelayer":
            continue
        p = props(layer)
        bg = p["bg"]
        require(bg in range(4) and bg not in layers and p["priority"] in range(4), "invalid BG number or priority")
        require((layer["width"], layer["height"]) == (width, height) and p.get("kind") != "wrap"
                and (p.get("layer_w_tiles", width), p.get("layer_h_tiles", height)) == (width, height)
                and isinstance(layer["data"], list) and len(layer["data"]) == width * height,
                "expected uncompressed, full-size tiled layers")
        params = tuple(p.get(k, v) * UNIT for k, v in (
            ("scroll_rate_x", 1), ("scroll_rate_y", 1), ("scroll_offset_x_px", 0), ("scroll_offset_y_px", 0)))
        require(all(int(v) == v for v in params), "inexact 1/1024 pixel parameter")
        params = tuple(map(int, params))
        for rate, offset, end in zip(params[:2], params[2:], limit):
            # Affine scroll reaches its two extrema at the camera endpoints.
            require(all(0 <= (x * rate + offset) // UNIT <= end for x in (0, end)),
                    "camera samples beyond layer")
        layers[bg] = dict(bg=bg, priority=p["priority"], scroll=params, cells=layer["data"])
    return layers, alpha


def compare(base, corrected, scroll, width, height):
    """Check every cell represented in both exports. Rebased edges need separate source evidence."""
    require(base.keys() == corrected.keys() == scroll.keys(), "chunked BG set changed")
    count = 0
    for bg, (rx, ry, ox, oy) in scroll.items():
        source, target = base[bg], corrected[bg]
        require(source["priority"] == target["priority"] == 3, "changed background priority")
        require(source["scroll"] == NORMAL and target["scroll"] == (rx, ry, ox % TILE, oy % TILE),
                "parallax or fractional origin changed")
        dx, dy = ox // TILE, oy // TILE
        require(dx < width and dy < height, "origin outside map")
        for y in range(height - dy):
            src = (y + dy) * width + dx
            dst = y * width
            require(source["cells"][src:src + width - dx] == target["cells"][dst:dst + width - dx],
                    "whole-tile translation mismatch")
            count += width - dx
    return count


def tiles(stack, root, data, layers, preview):
    require(data["tilesets"] == [{"firstgid": 1, "source": "tiles.tsj"}], "unsupported tileset path")
    ts = json.loads(stack.winner(root + "tiles.tsj").read_bytes())
    count, columns = ts["tilecount"], ts["columns"]
    require(ts["image"] == "tiles.png" and (ts["tilewidth"], ts["tileheight"]) == (8, 8)
            and columns > 0 and count > 0, "unexpected tile atlas")
    for layer in layers.values():
        require(all(type(v) is int and (not v or (0 <= v <= 0xffffffff and not v & 0x30000000
                and 1 <= v & 0x0fffffff <= count)) for v in layer["cells"]), "tile outside atlas")
    with Image.open(stack.winner(root + "tiles.png")) as image:
        require(image.mode == "P" and image.size == (ts["imagewidth"], ts["imageheight"])
                and image.width == 8 * columns and image.height == 8 * ((count + columns - 1) // columns),
                "unexpected indexed atlas dimensions")
        if preview:
            return dict(palette=image.getpalette(), width=image.width,
                        pixels=base64.b64encode(image.tobytes()).decode("ascii"))


def room(stack, image, i, preview=None):
    size, scroll, effects, alpha = header(image, i)
    moved = any(v != NORMAL for v in scroll.values())
    corrected = moved or alpha != OPAQUE
    folder = f"maps/l2_{i:03}/"
    path = folder + "map.json"
    require((path in stack.files["legacy-travel"]) == corrected, "incorrect travel correction set")
    raw = json.loads((stack.root / "legacy-two" / path).read_bytes())
    target = json.loads((stack.root / "legacy-travel" / path).read_bytes()) if corrected else raw
    source, _ = describe(raw, size)
    generated, actual = describe(target, size)
    require(alpha == actual, "wrong blend mask or coefficients")
    checked = compare(source, generated, scroll, target["width"], target["height"])

    # The campaign's training area still uses the original Phase 6 save key.
    root = folder if i else "maps/legacy_training/"
    owners = {file: stack.winners[root + file] for file in ("map.json", "tiles.tsj", "tiles.png", "collision.json")}
    data = json.loads(stack.winner(root + "map.json").read_bytes())
    layers, blend = describe(data, size)
    collision = json.loads(stack.winner(root + "collision.json").read_bytes())
    require((collision["width"], collision["height"]) == (data["width"], data["height"]),
            "collision extent disagrees with map")
    atlas = tiles(stack, root, data, layers, preview is not None)
    matches = (layers, blend) == (generated, alpha)
    old = not i and owners["map.json"] == "legacy-one" and not matches
    overrides = any(owner.endswith("-overrides") for owner in owners.values())
    require(matches or owners["map.json"].endswith("-overrides") or old, "wrong effective map")
    shadow = not i and owners["map.json"] == "legacy-travel" and (
        root + "map.json" in stack.files["legacy-one-overrides"])
    result = dict(area=i, owners=owners, size=size, corrected=corrected, shifted=moved,
                  parallax=any(s[:2] != NORMAL[:2] for s in scroll.values()), alpha=alpha != OPAQUE,
                  overlap=checked, cells=len(scroll) * data["width"] * data["height"],
                  special=effects, map_matches=matches, edited=overrides, reimport=old or shadow)
    if preview is not None:
        payload = dict(result, layers=sorted(layers.values(), key=lambda v: (v["priority"], v["bg"])),
                       blend=blend, atlas=atlas)
        html = Path(__file__).with_name("r2_preview.html").read_text(encoding="utf8")
        html = html.replace("/*FIELD*/", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c"))
        (preview / f"{i:03}.html").write_text(html, encoding="utf8")
    return result


def audit(stack, image, output, previews):
    require("legacy-travel" in stack.files, "install the travel pack first")
    fields = []
    for i in range(327):
        if i != 176:
            try:
                fields.append(room(stack, image, i, output if i in previews else None))
            except Invalid as exc:
                raise Invalid(f"area {i}: {exc}") from None
    totals = Counter({k: sum(row[k] for row in fields) for k in
                      ("corrected", "shifted", "parallax", "alpha", "overlap", "cells", "map_matches", "edited")})
    totals.update(special_layers=sum(len(row["special"]) for row in fields),
                  special_areas=sum(bool(row["special"]) for row in fields))
    require(totals["corrected"] == 217, "check source revision and field count")
    return dict(fields=fields, totals=totals, reimport=[row["area"] for row in fields if row["reimport"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--preview", nargs="+", type=int, default=[], metavar="AREA")
    args = parser.parse_args()
    try:
        require(all(0 <= i <= 326 and i != 176 for i in args.preview), "expected a field area, excluding flight")
        game, _, image = read_image(args.image)
        require(game == "legacy2", "expected Legacy II")
        checks = ROOT / "checks"
        checks.mkdir(exist_ok=True)
        output = Path(tempfile.mkdtemp(dir=checks, prefix="r2-layers-"))
        result = audit(Layers(args.content), image, output, set(args.preview))
        (output / "layers.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    except (Invalid, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc) if isinstance(exc, Invalid) else "cannot verify field files or write private output")
    print(f"Private checks/{output.name}/", dict(result["totals"]))
    if result["reimport"]:
        print("Training map differs. Reimport travel to update the alias or honor a prior training edit.")


if __name__ == "__main__":
    main()
