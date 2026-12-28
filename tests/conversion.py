"""Exercise the converter with both user-provided USA rev 0 inputs, outside live profiles."""
from base64 import b64decode
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "bin" / "wf-legacy.exe"


def check(value, message):
    if not value:
        raise RuntimeError(message)


def hashes(directory):
    return {p.relative_to(directory): sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*") if p.is_file()}


def campaign(out, one, two):
    args = [EXE, "--campaign-one", one, two, out]
    subprocess.run(args, check=True, timeout=90)
    folder = out / "legacy-one"
    custom = out / "legacy-one-overrides"
    counts = Counter()
    for index in range(42):
        where = folder / "maps" / f"l1_{index:02}"
        scene, tiles, masks, source = [json.loads((where / f).read_bytes())
                                       for f in ("map.json", "tiles.tsj", "collision.json", "source.json")]
        w, h = scene["width"], scene["height"]
        check(source["index"] == index and len(source["banks"]) == w*h//600, "Screen banks")
        check(scene["layers"] and len(masks["flight"]) > 0, "Empty scene")
        for name in ("flight", "walk", "shot"):
            cells = shift = 0
            for b in b64decode(masks[name], validate=True):
                cells += (b & 127) << shift
                shift = shift + 7 if b >= 128 else 0
            check(not shift and cells == w*h, f"{name} mask {index}")
        for layer in scene["layers"]:
            check(len(layer["data"]) == w*h and max(v & 0xfffffff for v in layer["data"]) <=
                  tiles["tilecount"], "Map tile outside atlas")
        for cell in tiles["tiles"]:
            check(all(t["tileid"] < tiles["tilecount"] for t in cell["animation"]), "Animation frame")
        if index == 17:
            check(max(v & 0xfffffff for layer in scene["layers"] for v in layer["data"]) > 1446,
                  "Third bank was lost")
        counts.update("enemy" if a["kind"] == 2 else "npc" for a in source["actors"])
        counts.update({k: len(source[k]) for k in ("zones", "pickups", "obstacles")})
        counts["doors"] += sum("to" in z for z in source["zones"])
    check(counts == dict(npc=75, enemy=208, zones=362, doors=95, pickups=234, obstacles=112), str(counts))
    check((folder / "maps/legacy_training/map.json").is_file(), "No handoff map")
    index = json.loads((folder / "objectives.json").read_bytes())
    check(len(set(index["actors"])) == 32, "Missing character sheets")
    for actor in index["actors"]:
        key = f"{400 + actor}_legacy_{actor:03}"
        path = folder / "sprites" / key
        meta = json.loads((path / "sprite.json").read_bytes())
        check(meta["id"] == key and meta["sprite_index"] == 400 + actor, key)
        sheet = (path / meta["sheet"]).read_bytes()
        check(b"tRNS\x00" in sheet and len(meta["frames"]) == 24, key)
        for f in meta["frames"]:
            check(0 <= f["x"] < f["x"] + f["w"] <= 256 and 0 <= f["y"] < f["y"] + f["h"] <= 384, key)
        for name, anim in meta["animations"].items():
            check(len(anim["directions"]) == 4, key)
            for frames in anim["directions"].values():
                check(frames and all(0 <= f["frame"] < (8 if name == "walk" else 24) for f in frames), key)
    quests = index["quests"]
    check(len(quests) == 75 and sum(q["named"] for q in quests) == 25, "Objective coverage")
    tasks = [t for q in quests for t in q["tasks"]]
    actions = [a for q in quests for a in q["actions"]]
    check(sorted(t["id"] for t in tasks) == list(range(115)) and len(actions) == 160, "Quest record count")
    check(sum(a["kind"] == "exit" for a in actions) == 4, "Missing conditional exits")
    original = hashes(folder)
    marker = custom / "personal.json"
    marker.write_text("{}", encoding="utf8")
    subprocess.run(args, check=True, timeout=90)
    check(marker.read_bytes() == b"{}" and original == hashes(folder), "Reimport changed pack or overrides")


def second(out, one, two):
    args = [EXE, "--campaign-two", two, out]
    subprocess.run(args, check=True, timeout=120)
    folder = out / "legacy-two"
    index = json.loads((folder / "journey.json").read_bytes())
    check([a["index"] for a in index["areas"]] == list(range(327)), "Area index")
    check([a["index"] for a in index["areas"] if not a["field"]] == [176], "Flight layout")
    check(Counter(q["category"] for q in index["journal"]) == {0: 29, 1: 5, 2: 9}, "Journal groups")
    counts = Counter()
    for a in index["areas"]:
        i = a["index"]
        where = folder / "maps" / f"l2_{i:03}"
        if not a["field"]:
            check(not where.exists(), "Flight must not become a walkable field")
            continue
        scene, tiles, masks, source = [json.loads((where / f).read_bytes()) for f in
                                       ("map.json", "tiles.tsj", "collision.json", "source.json")]
        check(all(source[k] == a[k] for k in ("index", "area", "zone")), f"Identity {i}")
        w, h = scene["width"], scene["height"]
        check((w, h) == (masks["width"], masks["height"]), f"Size {i}")
        check(bool(scene["layers"]) == (i != 6), f"Staging area {i}")
        for layer in scene["layers"]:
            check(len(layer["data"]) == w*h and max(v & 0xfffffff for v in layer["data"])
                  <= tiles["tilecount"], f"Atlas {i}")
        for name in ("walk", "shot"):
            cells = shift = 0
            for byte in b64decode(masks[name], validate=True):
                cells += (byte & 127) << shift
                shift = shift + 7 if byte >= 128 else 0
            check(not shift and cells == w*h, f"Collision {i}")
        counts.update(act["kind"] for act in source["actors"])
        counts["conditional"] += source["conditional_count"]
        if i == 1:
            check(source["actors"][0]["sprite"] == 54, "Walker sprite")
        if i == 324:
            check(any(e.get("class") == 21 and e["sprite"] == 30 for e in source["actors"]), "Arena")
    check(counts == dict(enemy=666, npc=245, walker=197, conditional=420), str(counts))
    check(len(set(index["actors"])) == 19, "Actor count")
    for actor in index["actors"]:
        key = f"{700 + actor}_legacy_{actor:03}"
        path = folder / "sprites" / key
        meta = json.loads((path / "sprite.json").read_bytes())
        check(meta["sprite_index"] == 700 + actor and len(meta["frames"]) == 24, key)
        check((path / meta["sheet"]).is_file(), key)
    wrong = subprocess.run([EXE, "--campaign-two", one, out], capture_output=True, timeout=60)
    check(wrong.returncode and b"USA revision" in wrong.stderr, "Wrong Legacy II cartridge accepted")
    marker = out / "legacy-two-overrides" / "personal.json"
    marker.write_text("{}", encoding="utf8")
    original = hashes(folder)
    subprocess.run(args, check=True, timeout=120)
    check(marker.read_bytes() == b"{}" and original == hashes(folder), "Changed Legacy II on reimport")


def main(one, two):
    out = ROOT / "checks" / ("conversion-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    pack = out / "legacy-samples"
    custom = out / "legacy-overrides"
    paths = [one, two]
    before = [sha256(p.read_bytes()).digest() for p in paths]
    subprocess.run([EXE, one, two, out], check=True, timeout=60)
    for name, size, count in [("island", (60, 40), 5), ("house", (30, 20), 0), ("training", (48, 96), 1)]:
        folder = pack / "maps" / ("legacy_" + name)
        scene = json.loads((folder / "map.json").read_bytes())
        meta = json.loads((folder / "source.json").read_bytes())
        tiles = json.loads((folder / "tiles.tsj").read_bytes())
        masks = json.loads((folder / "collision.json").read_bytes())
        check((scene["width"], scene["height"]) == size, "Wrong map size")
        check(len(meta["actors"]) == count and masks["walk"] and masks["shot"], "Missing actors or collision")
        for layer in scene["layers"]:
            props = {p["name"]: p["value"] for p in layer["properties"]}
            check(props["priority"] == 3, "Scenery would cover field actors")
            check(len(layer["data"]) == size[0] * size[1], "Wrong layer length")
            check(all((g & 0x0fffffff) <= tiles["tilecount"] for g in layer["data"]), "Unmapped tile")
        if name == "training":
            check(meta["spawn"] == [200, 664] and meta["actors"][0]["at"] == [168, 664], "Training positions")
            check(len(tiles["tiles"]) == 2 and all(len(t["animation"]) == 2 for t in tiles["tiles"]),
                  "Training animation missing")
        else:
            target = [1, 112, 128] if name == "island" else [0, 256, 168]
            check(masks["flight"] and any(z.get("to") == target for z in meta["zones"]), "Door or flight missing")
    first = hashes(pack)
    override = custom / "maps" / "legacy_island" / "map.json"
    override.parent.mkdir(parents=True)
    body = json.loads((pack / override.relative_to(custom)).read_bytes())
    body["properties"].append({"name": "local-test", "type": "int", "value": 17})
    override.write_text(json.dumps(body), encoding="utf8")
    prior = hashes(custom)
    subprocess.run([EXE, one, two, out], check=True, timeout=60)
    invalid = subprocess.run([EXE, two, one, out], capture_output=True, timeout=60)
    check(invalid.returncode and b"USA revision" in invalid.stderr, "Wrong input order was accepted")
    campaign(out, one, two)
    second(out, one, two)
    check(first == hashes(pack) and prior == hashes(custom), "Changed output or lost overrides")
    check(before == [sha256(p.read_bytes()).digest() for p in paths], "Source file changed")
    print("PASS", out)


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
