"""Generate a local, offline four-direction viewer from installed Phase 8B art."""
import json
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "userdata/content"
PLAYERS = {
    900: "Gohan · gi", 901: "Gohan · spare armor", 902: "Gohan · chamber",
    903: "Gohan · school", 904: "Gohan · Super Saiyan 2", 905: "Gohan · Super Saiyan",
    912: "Trunks · jacket", 913: "Trunks · Cell", 914: "Trunks · Cell SS",
    915: "Trunks · armor", 916: "Trunks · armor SS", 917: "Trunks · jacket SS",
    918: "Trunks · prologue",
}
FEATURED = {
    1010: "Bubbles", 1041: "East shelter", 1042: "West shelter", 1044: "Blockade and scouts",
    1046: "Ginyu", 1053: "Training mallet", 1054: "Gregory", 1211: "Android 18",
    1246: "Patrol drone", 1254: "Future Gohan", 1276: "Krillin", 1327: "Dinosaur", 1346: "Gravity drive",
}


def sheets():
    for path in sorted((CONTENT / "legacy-art/sprites").glob("*/sprite.json")):
        data = json.loads(path.read_bytes())
        number = data["sprite_index"]
        png = path.with_name("sheet.png")
        custom = CONTENT / "legacy-art-overrides/sprites" / path.parent.name / "sheet.png"
        image = custom if custom.is_file() else png
        box = data["body_box"]
        if number in PLAYERS:
            # The field uses the Buu player's box, independent of ALFE graphics.
            stock = 104 if number in (904, 905) else 98 if number < 912 else 261 if number in (914, 916, 917) else 260
            meta = next((CONTENT / "base/sprites").glob(f"{stock:03}_*/sprite.json"))
            box = json.loads(meta.read_bytes())["body_box"]
        frames = [[f["x"], f["y"], f["w"], f["h"], f["anchor"]["x"], f["anchor"]["y"],
                   f.get("adaptation") or f.get("fallback")]
                  for f in data["frames"]]
        actions = {key: {direction: [[p["frame"], p["duration_frames"]] for p in steps]
                         for direction, steps in a["directions"].items()}
                   for key, a in data["animations"].items()}
        game = "I" if 1000 <= number < 1200 else "II"
        label = PLAYERS.get(number) or FEATURED.get(number) or f'Actor {data["source"]["actor"]}'
        yield dict(index=number, label=label, game=game, image="../" + quote(image.relative_to(ROOT).as_posix()),
                   custom=image == custom, frames=frames, actions=actions, box=box, player=number in PLAYERS)


def main():
    items = list(sheets())
    if len(items) not in (71, 72, 84):
        raise SystemExit("Run wf-legacy --campaign-art and verify the generated pack first.")
    template = Path(__file__).with_name("era_review.html").read_text(encoding="utf8")
    out = ROOT / "checks/era-review.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(template.replace("/*ART*/", json.dumps(sorted(items, key=lambda s: s["index"]),
                   separators=(",", ":")).replace("<", "\\u003c")), encoding="utf8")
    print(out)


if __name__ == "__main__":
    main()
