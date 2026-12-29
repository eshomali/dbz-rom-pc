"""Check the private Legacy II map stack and preview the actual winning files."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import struct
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


def screen(image, p):
    """Decode one 2 KiB Webfoot screen independently of the Rust converter."""
    return wfz(image, p, 2048)


def wfz(image, p, expected):
    """Bounded Webfoot map and sprite blocks (short-distance length rules only)."""
    require(0 < expected <= 4096, "unsupported WFZ block size")
    width = image.word(p)
    require(width in (0, 1, 2) and image.word(p + 4) == expected, "unexpected WFZ length or format")
    p += 8
    if not width:
        image.span(p, expected)
        return image.data[p:p + expected]
    # Each little-endian word is consumed from its most significant bit.
    stop = p + max(8192, 4 * expected)
    buf = available = 0

    def bits(n=1):
        nonlocal p, buf, available
        while available < n:
            require(p < stop, "overlong WFZ block stream")
            buf = (buf << 32) | image.word(p)
            available += 32
            p += 4
        available -= n
        value = buf >> available
        buf &= (1 << available) - 1
        return value

    def gamma():
        n = 1
        while True:
            n = 2 * n + bits()
            require(n <= expected + 3, "excessive WFZ block distance or count")
            if not bits():
                return n

    out = bytearray()
    last, index, offset = 1, 8, 0
    while len(out) <= expected:
        if bits():
            out.append((bits(width) + offset) & 255)
            continue
        if bits():
            high = gamma()
            if high == 2:
                length = gamma()
            else:
                last = ((high - 3) << index) + bits(index)
                length = gamma() + (4 if last <= 127 else int(last >= 639))
            distance = last
        elif not bits():
            distance = bits(7)
            if distance == 0:
                mode = bits(2)
                if not mode:
                    require(len(out) == expected, "short WFZ block")
                    return bytes(out)
                index = bits(mode + 3)
                require(index < 32, "bad WFZ block index width")
                continue
            last, length = distance, bits(2) + 2
        else:
            distance, length = bits(4) - 1, 1
            if distance == 0:
                out.append(0)
                continue
            if distance < 0:
                if bits():
                    while True:
                        require(len(out) <= expected - 256, "literal WFZ block overflow")
                        out.extend(bits(8) for _ in range(256))
                        if not bits():
                            break
                else:
                    width = 7 + bits()
                    offset = bits(8) if width == 7 else 0
                continue
        require(0 < distance <= len(out) and length <= expected - len(out), "invalid WFZ block copy")
        for _ in range(length):
            out.append(out[-distance])
    raise Invalid("oversized WFZ block")


def tile_gid(tile):
    return (tile & 1023) + 1 | ((tile & 1024) << 21) | ((tile & 2048) << 19)


def check_grid(image, m, bg, layer, width, height, dx, dy, tile_count):
    """Check the translated crop against source chunks, including the newly exposed edges."""
    layerdef = image.pointer(m + 24 + 4 * bg)
    cols, rows = image.byte(layerdef + 20), image.byte(layerdef + 21)
    for cy in range(dy // 32, (dy + height + 31) // 32):
        for cx in range(dx // 32, (dx + width + 31) // 32):
            start = layerdef + 24 + 4 * (cy * cols + cx)
            data = None
            if cx < cols and cy < rows and image.word(start):
                data = struct.unpack("<1024H", screen(image, image.pointer(start)))
            for y in range(max(dy, cy * 32), min(dy + height, cy * 32 + 32)):
                for x in range(max(dx, cx * 32), min(dx + width, cx * 32 + 32)):
                    tile = data[(y % 32) * 32 + x % 32] if data else None
                    gid = tile_gid(tile) if tile is not None and (tile & 1023) < tile_count else 0
                    if layer["cells"][(y - dy) * width + x - dx] != gid:
                        raise Invalid(f"BG{bg} source mismatch at tile {x},{y}")


def wrap_layer(image, m, bg, tile_count):
    """Decode an ALFE single-screen background, including both signed velocities."""
    layer = image.pointer(m + 24 + 4 * bg, 32)
    require(image.pointer(layer) == 0x4fcd, "different background type")
    rx, ry, ox, oy, vx, vy = struct.unpack_from("<6i", image.data, layer + 4)
    require(rx == ry, "unexpected camera axes")
    values = struct.unpack("<1024H", screen(image, image.pointer(layer + 28)))
    require(all((tile & 1023) < tile_count for tile in values), "screen exceeds field atlas")
    cells = list(map(tile_gid, values))
    return dict(bg=bg, priority=3, scroll=(rx, ry, ox, oy), cells=cells, wrap=True, velocity=(vx, vy))


def layout(image, index, late):
    return image.pointer(image.pointer(AREAS + index * 56 + 44) + 4 * int(late)) - 4


def header(image, index, late=False):
    """The flight renderer has no traversable field. Never index an effect as a tile grid."""
    m = layout(image, index, late)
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
        wrap = p.get("kind") == "wrap"
        w, h = (32, 32) if wrap else (width, height)
        require((layer["width"], layer["height"]) == (w, h)
                and (p.get("layer_w_tiles", w), p.get("layer_h_tiles", h)) == (w, h)
                and isinstance(layer["data"], list) and len(layer["data"]) == w * h,
                "expected uncompressed full-size layers or one 32 by 32 screen")
        params = tuple(p.get(k, v) * UNIT for k, v in (
            ("scroll_rate_x", 1), ("scroll_rate_y", 1), ("scroll_offset_x_px", 0), ("scroll_offset_y_px", 0),
            ("velocity_x_px_per_frame", 0), ("velocity_y_px_per_frame", 0)))
        require(all(int(v) == v and -2**31 <= v < 2**31 for v in params), "invalid 1/1024 pixel parameter")
        params = tuple(map(int, params))
        layers[bg] = dict(bg=bg, priority=p["priority"], scroll=params[:4], cells=layer["data"])
        if wrap:
            layers[bg].update(wrap=True, velocity=params[4:])
            continue
        require(params[4:] == (0, 0), "velocity needs a repeating layer")
        for rate, offset, end in zip(params[:2], params[2:], limit):
            # Affine scroll reaches its two extrema at the camera endpoints.
            require(all(0 <= (x * rate + offset) // UNIT <= end for x in (0, end)),
                    "camera samples beyond layer")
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


def room(stack, image, i, preview=None, *, check_chunks=False, late=False):
    size, scroll, effects, alpha = header(image, i, late)
    moved = any(v != NORMAL for v in scroll.values())
    corrected = moved or alpha != OPAQUE
    suffix = "_late" if late else ""
    folder = f"maps/l2_{i:03}{suffix}/"
    path = folder + "map.json"
    overlay = path in stack.files["legacy-travel"]
    origin = "legacy-travel" if late else "legacy-two"
    raw = json.loads((stack.root / origin / path).read_bytes())
    target = json.loads((stack.root / "legacy-travel" / path).read_bytes()) if overlay else raw
    source, _ = describe(raw, size)
    generated, actual = describe(target, size)
    wraps = {k: v for k, v in generated.items() if v.get("wrap")}
    require(overlay == (late or corrected or bool(wraps)), "incorrect travel correction set")
    expected = {}
    if effects or check_chunks:
        m = layout(image, i, late)
        count = json.loads((stack.root / origin / folder / "tiles.tsj").read_bytes())["tilecount"]
    if effects:
        for bg in effects:
            expected[bg] = wrap_layer(image, m, bg, count)
        if wraps:
            require(wraps == expected, "incomplete or incorrect wrap overlay")
            mask = sum(1 << bg for bg in generated)
            control = image.half(m + 4)
            if control & 0xC0 == 0x40 and control & mask and (control >> 8) & mask:
                alpha = (control, image.byte(m + 6), image.byte(m + 7))
    else:
        require(not wraps, "unexpected wrap layer")
    require(alpha == actual, "wrong blend mask or coefficients")
    ordinary = {k: v for k, v in generated.items() if k not in wraps}
    if late:
        # Alternate layouts have no pre-travel export. Compare directly to the source.
        checked = 0
        require(ordinary.keys() == scroll.keys(), "incorrect alternate BG set")
        for bg, (rx, ry, ox, oy) in scroll.items():
            require(ordinary[bg]["priority"] == 3 and ordinary[bg]["scroll"] == (rx, ry, ox % TILE, oy % TILE),
                    "incorrect alternate scroll")
    else:
        checked = compare(source, ordinary, scroll, target["width"], target["height"])
    if check_chunks:
        for bg, (_, _, ox, oy) in scroll.items():
            check_grid(image, m, bg, ordinary[bg], target["width"], target["height"], ox // TILE, oy // TILE, count)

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
    result = dict(area=i, alternate=late, owners=owners, size=size, corrected=corrected, overlay=overlay, shifted=moved,
                  parallax=any(s[:2] != NORMAL[:2] for s in scroll.values()), alpha=alpha != OPAQUE,
                  overlap=checked, cells=len(scroll) * data["width"] * data["height"],
                  special=effects, decoded_bgs=sorted(expected),
                  mounted_bgs=sorted(k for k in wraps if layers.get(k) == wraps[k]),
                  map_matches=matches, edited=overrides, reimport=old or shadow or bool(effects and not wraps))
    if preview is not None:
        payload = dict(result, layers=sorted(layers.values(), key=lambda v: (v["priority"], v["bg"])),
                       blend=blend, atlas=atlas)
        html = Path(__file__).with_name("r2_preview.html").read_text(encoding="utf8")
        html = html.replace("/*FIELD*/", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c"))
        (preview / f"{i:03}{suffix}.html").write_text(html, encoding="utf8")
    return result


def audit(stack, image, output, previews):
    require("legacy-travel" in stack.files, "install the travel pack first")
    fields = []
    for i in range(327):
        if i != 176:
            try:
                fields.append(room(stack, image, i, output if i in previews else None, check_chunks=True))
            except Invalid as exc:
                raise Invalid(f"area {i}: {exc}") from None
    totals = Counter({k: sum(row[k] for row in fields) for k in
                      ("corrected", "shifted", "parallax", "alpha", "overlap", "cells", "map_matches", "edited")})
    totals.update(special_layers=sum(len(row["special"]) for row in fields),
                  decoded_screens=sum(len(row["decoded_bgs"]) for row in fields),
                  mounted_screens=sum(len(row["mounted_bgs"]) for row in fields),
                  numbered_overlays=sum(row["overlay"] for row in fields),
                  special_areas=sum(bool(row["special"]) for row in fields))
    require(totals["corrected"] == 217, "check source revision and field count")
    require((totals["special_layers"], totals["special_areas"]) == (46, 43), "unexpected special BG set")
    variants = [i for i in range(327) if i != 176 and image.byte(AREAS + i * 56 + 2) == 2]
    require(variants == [7, 8, 9, 11, 12, 13, 15, 19, 103], "unexpected alternate area list")
    alternates = []
    missing = []
    for i in variants:
        if f"maps/l2_{i:03}_late/map.json" not in stack.files["legacy-travel"]:
            missing.append(i)
            continue
        try:
            alternates.append(room(stack, image, i, output if i in previews else None,
                                   check_chunks=True, late=True))
        except Invalid as exc:
            raise Invalid(f"alternate {i}: {exc}") from None
    totals.update(alternates=len(alternates), alternate_cells=sum(row["cells"] for row in alternates),
                  alternate_screens=sum(len(row["mounted_bgs"]) for row in alternates))
    return dict(fields=fields, alternates=alternates, missing_alternates=missing, totals=totals,
                reimport=sorted(set(missing) | {row["area"] for row in fields + alternates if row["reimport"]}))


def require_wrap(report):
    """Check installed structure separately from runtime and cadence evidence."""
    require(report["totals"]["mounted_screens"] == 46, "missing or overridden wrap screen")
    require(report["totals"]["alternates"] == 9 and report["totals"]["alternate_screens"] == 1,
            "missing alternate layout or wrap screen")
    for row in report["fields"] + report["alternates"]:
        if row["special"] or row["alternate"]:
            require(row["map_matches"] and row["special"] == row["mounted_bgs"] and not row["edited"],
                    f"area {row['area']}: altered map, atlas or collision")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--preview", nargs="+", type=int, default=[], metavar="AREA")
    parser.add_argument("--require-wrap", action="store_true",
                        help="require all 47 repeating screens and nine alternate layouts without overrides")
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
    if args.require_wrap:
        try:
            require_wrap(result)
        except Invalid as exc:
            parser.error(str(exc))
    if result["reimport"]:
        print("Reimport travel to update the training alias, repeating layers or alternate fields:", result["reimport"])


if __name__ == "__main__":
    main()
