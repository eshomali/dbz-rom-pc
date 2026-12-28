"""Check the optional conversation reader in an isolated packaged Windows game."""
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

from PIL import Image

import campaign
from campaign import CONTENT, QUICK, ROOT, SAVE, check, run
from legacy_one import ARGS, play, read


def opening(out, enabled):
    # Approach, inspect, change page, back out and complete the same objective.
    arrive = "N159,E2,N5,A2,N127,R16,N6,A2,N21,"
    read_two = "l2,N18,A2,N18,B2,N18," if enabled else "l2,N58,"
    rest = "E3,N6,D3,N6,A3,N148,"
    rows = play(out / "profile", "start", QUICK,
                arrive + read_two + "A2,N198," + rest + SAVE + ",N105", 20)
    check(rows[-1]["field"]["area"] == "i.area.00", "Left island on first conversation")

    def panel(frame):
        with Image.open(out / "start" / f"f{frame:06}.png") as img:
            view = img.convert("RGB")
            # The objective and reader have different frame heights. Compare only
            # their filled region, independent of the moving field behind them.
            top = 98 if enabled else 114
            check(view.getpixel((9, top)) == (23, 53, 87), "Missing opening panel")
            return view.crop((9, top, 231, 153)).tobytes()

    before, first, second, after = map(panel, (340, 360, 380, 400))
    check(before == after, "Back did not restore the objective")
    check(len({before, first, second}) == (3 if enabled else 1), "Wrong reader page transitions")
    slot = out / "profile/saves/legacy-one/slot1.sav"
    doc = read(slot, "i.area.00")
    check(doc["progress"]["quests"] == {"i.island.roshi": "complete", "i.island.north": "active"},
          "Opening dialogue skipped or repeated an objective")
    return doc["progress"], doc["fingerprint"]


def main():
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r3-reader-"))
    print("Private output", out, flush=True)
    expected = opening(out, True)
    # Test an old installation without changing the owner's content or saves.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        content = Path(tmp) / "content"
        shutil.copytree(CONTENT, content, ignore=shutil.ignore_patterns(
            ".legacy-previous-*", "mods", "dialogue.json", "dialogue-index.json", "dialogue-ending.json"))
        with patch.object(campaign, "CONTENT", content):
            old = out / "old"
            old.mkdir()
            check(opening(old, False) == expected, "Optional reader changed campaign identity or progress")
            for name, label in [("dialogue", "dialogue"), ("dialogue-index", "dialogue index"),
                                ("dialogue-ending", "ending")]:
                path = Path("legacy-one") / (name + ".json")
                (content / path).write_bytes(b"{}")
                run(old / "profile", *ARGS, "--launcher-keys", QUICK, "--frames", "2",
                    error=f"Legacy I {label} differs from the US source")
                shutil.copyfile(CONTENT / path, content / path)
    print("PASS opening pages, back, skip, old pack and all three damaged files")


if __name__ == "__main__":
    main()
