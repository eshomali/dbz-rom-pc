"""Exercise the converter with both user-provided USA rev 0 inputs, outside live profiles."""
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
    check(first == hashes(pack) and prior == hashes(custom), "Changed output or lost overrides")
    check(before == [sha256(p.read_bytes()).digest() for p in paths], "Source file changed")
    print("PASS", out)


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
