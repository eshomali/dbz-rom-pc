"""Replay earned inputs and check actual native-scale Windows framebuffer glyphs."""
import argparse
import ast
import json
from pathlib import Path
import re
import tempfile

from PIL import Image

from campaign import CONTINUE, EXE, ROOT, SAVE, check
from journal import keys, receipts
from legacy_one import read
from r4_replay import digest, private
from r7_journal import seed
from r8_storage import run
from replay_trace import commands


GOLD, ICE, PAPER = (255, 209, 88), (131, 234, 255), (255, 252, 240)
GRAY, INK = (155, 172, 191), (9, 22, 49)
CRATES = ROOT / "engine/crates"
FONT = (CRATES / "wf-render/src/font.rs").read_text(encoding="utf8")
GLYPHS = {ast.literal_eval(char): tuple(ast.literal_eval(bits))
          for char, bits in re.findall(r"\(('(?:\\.|.)'), (\[[^]]+\])\)", FONT)}
GLYPHS[" "] = (0,) * 7
OPTIONAL = (CRATES / "wf-core/src/legacy/optional.rs").read_text(encoding="utf8")


def labels(name):
    # Use the same titles and dialogue as the game. Positions, colors, button
    # labels, page counts and timing are independently specified below.
    block = OPTIONAL.split("pub const " + name + ":", 1)[1].split(" = ", 1)[1].split("];", 1)[0]
    return ast.literal_eval(block.lstrip("&") + "]")


def capture(exe, root, name, source, buttons, interval):
    folder = root / name
    seed(folder, source)
    controls = folder / "buttons.txt"
    buttons = buttons.strip(",")
    controls.write_text(buttons, encoding="ascii")
    frames = sum(n for _, n in commands(buttons))
    frames += -frames % interval
    print("Playing", name, frames, flush=True)
    log = run(exe, folder / "profile", "--launcher-keys", CONTINUE,
              "--input-file", controls, "--frames", str(frames), "--size", "240x160",
              "--dump", folder, "--dump-every", str(interval))
    (folder / "log.txt").write_text(log, encoding="utf8")
    with (folder / "state.jsonl").open(encoding="utf8") as stream:
        areas = {r["dump"]: (r.get("field") or {}).get("area") for r in map(json.loads, stream)}
    check(len(areas) == frames // interval, f"{folder}: incomplete dump")
    return areas


def shot(folder, frame):
    path = folder / f"f{frame:06}.png"
    with Image.open(path) as image:
        check(image.size == (240, 160), f"{path}: wrong size {image.size}")
        rgb = image.convert("RGB")
        rgb.filename = str(path)
        return rgb


def glyph(image, x, y, color):
    pixels = image.load()
    return tuple(sum(16 >> dx for dx in range(5) if pixels[x + dx, y + dy] == color)
                 for dy in range(7))


def expect(image, x, y, text, color):
    check(x + len(text) * 6 <= 240, f"{image.filename}: clipped {text}")
    for i, ch in enumerate(text.upper()):
        check(glyph(image, x + 6 * i, y, color) == GLYPHS[ch],
              f"{image.filename}: damaged or missing {text!r} at character {i + 1} ({x + 6 * i},{y})")


def recap(folder):
    expect(shot(folder, 208), 20, 129, "ARROWS  X GO  A SCENES  Z BACK", PAPER)
    for frame in (216, 224, 232):
        expect(shot(folder, frame), 14, 145, "< > SCENE    X NEXT    Z BACK", ICE)
    expect(shot(folder, 240), 19, 24, "FLIGHT", GOLD)


def journal(folder):
    expect(shot(folder, 208), 20, 142, "ARROWS  PICK    X  GO    Z  BACK", PAPER)
    expect(shot(folder, 216), 22, 126, "JOURNAL", GOLD)
    frame = 224
    for page, count in zip(labels("PAGES"), COUNTS, strict=True):
        title = f"<  {page}  >"
        for index in range(1, count + 1):
            image = shot(folder, frame)
            expect(image, 19, 16, "JOURNAL", GOLD)
            expect(image, 120 - len(title) * 3, 33, title, PAPER)
            expect(image, 19, 134, "LT/RT PAGE   UP/DN PICK   Z BACK", PAPER)
            counter = f"{index}/{count}"
            left = 220 - 6 * len(counter)
            expect(image, left, 106, counter, ICE)
            color = next((c for c in (GOLD, GRAY, ICE) if any(glyph(image, 21, 69, c))), None)
            expect(image, 21, 69, "OK" if color == ICE else f"{index:02}", color)
            # Title and travel/lock hint must be present with clear separation
            # from the card edge and page counter, including the longest rows.
            for x, y, end, tint in [(43, 69, 221, color), (19, 106, left, GOLD)]:
                pixels = image.load()
                right = max((u for u in range(x, end) if any(pixels[u, v] == tint
                             for v in range(y, y + 7))), default=-1)
                check(x < right < end - 2, f"{image.filename}: missing or crowded line at {y}")
            frame += 8


def practice(folder):
    for frame in (468, 589, 603, 652):
        image = shot(folder, frame)
        expect(image, 17, 140, "X Fight   A+X Practice", PAPER)
        expect(image, 163, 140, "Z  CANCEL", PAPER)
    # Allow all 120 ticks to expire. On the second try press the requested
    # directions and confirm. Each accepted key must restart the countdown.
    for start, end, step in [(469, 589, 0), (604, 636, 0), (636, 644, 1), (644, 652, 2)]:
        for frame in range(start, end):
            image = shot(folder, frame)
            expect(image, 174, 113, "Z  STOP", ICE)
            for n, label in enumerate(("LT", "RT", "X")):
                expect(image, 24 + 30 * n, 130, label, ICE if n < step else INK if n == step else PAPER)
                check((image.getpixel((17 + 30 * n, 126)) == GOLD) == (n == step),
                      f"{image.filename}: wrong drill key highlighted")
            # The rendered state already includes this tick. The last pixel
            # disappears at zero, before the next input times the drill out.
            width = 206 * (119 - frame + start) // 120
            check(all((image.getpixel((17 + x, 146)) == ICE) == (x < width) for x in range(206)),
                  f"{image.filename}: wrong drill time bar")


def west(folder):
    expect(shot(folder, 8720), 60, 130, "S+X  Go  Passage 066", ICE)
    image = shot(folder, 8940)
    expect(image, 72, 130, "X  Go  West City", ICE)
    expect(image, 192, 146, "FLIGHT", ICE)
    expect(shot(folder, 8970), 19, 10, "FLIGHT", GOLD)
    expect(shot(folder, 9190), 66, 130, "X  Go  Passage 066", ICE)


def ending(folder):
    expect(shot(folder, 93240), 19, 134, "S+X  Explore as Hercule    Z BACK", PAPER)
    expect(shot(folder, 34960), 52, 145, "X  Fly after No. 17", PAPER)
    for frame, (speaker, line) in zip((93400, 93480, 93520), labels("FINALE"), strict=True):
        image = shot(folder, frame)
        expect(image, 17, 113, speaker, GOLD)
        expect(image, 175, 113, "X  NEXT", ICE)
        for i, row in enumerate(line.splitlines()):
            expect(image, 17, 128 + 10 * i, row, PAPER)
    image = shot(folder, 93560)
    expect(image, 170, 113, "X  FINISH", ICE)
    expect(image, 155, 138, "+500 Z", PAPER)


COUNTS = [30, 9, 3, 10, 13, 9, 10, 30]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path, help="Private directory with second.txt, journal.txt and saves/")
    parser.add_argument("departure", type=Path, help="Earned Legacy II departure before Journal")
    parser.add_argument("--exe", type=Path, default=EXE)
    args = parser.parse_args()
    source = private(args.legacy / "saves/legacy-one/slot1.sav")
    departure = private(args.departure)
    binary = args.exe.resolve(strict=True)
    inputs = (source, departure, binary)
    before = [digest(path) for path in inputs]
    read(source, "ii.future.training")
    check(not receipts(read(departure, "ii.area.263")), "Expected a pre-Journal departure")
    out = private(ROOT / "checks/r9/visual")
    out.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=out))
    print("Private evidence", root, before, flush=True)
    route = private(args.legacy / "journal.txt").read_text(encoding="ascii").strip()
    start, marker, rest = route.rpartition("A2,N5,A2,")
    check(marker and start.endswith(","), "Expected a complete Journal input replay")
    # Hold the final confirmation open long enough to sample the reward.
    full = start + "A2,N80,A2," + rest + ",N120," + SAVE + ",N180"
    areas = capture(binary, root, "full", source, full, 40)
    check(areas[34960] == "ii.passage.297" and areas[93560] == "ii.journal.196",
          "Missed island chase or finale")
    ending(root / "full")
    completed = read(root / "full/profile/saves/legacy-one/slot1.sav", "ii.area.263")
    check(len(receipts(completed)) == 52, "Incomplete Journal")
    print("PASS island crossing, three speeches, reward and saved return", flush=True)

    capture(binary, root, "first", source, "N200," + keys("ElARBB") + "N32", 8)
    recap(root / "first")
    route = "EUA" + "R".join("D" * (count - 1) for count in COUNTS) + "B"
    capture(binary, root, "pages", departure, "N200," + keys(route) + "N32", 8)
    journal(root / "pages")
    capture(binary, root, "pause", departure, "N200,S3,N85,l3,N100,R3,N80,L3,N65,B3,N70", 8)
    print("PASS Flight, recap, eight tabs and 114 selections. Inspect pause 344 and 424.", flush=True)

    drill = ("N200," + keys("EUARRA") + "N165,R45,N10,lA2,N133,lA2,N30," +
             keys("LRA") + "N25," + keys("B") + "N175")
    areas = capture(binary, root, "drill", departure, drill, 1)
    check(areas[469] == "ii.journal.212" and areas[867] == "ii.area.263", "Wrong ring or return")
    practice(root / "drill")
    print("PASS drill timeout, retry, three keys and cancel", flush=True)

    # Leave the earned route immediately after meeting Bulma and revisit
    # West City. Take the east exit and open Flight inside the padless map.
    original = private(args.legacy / "second.txt").read_text(encoding="ascii").strip()
    prefix, switch, _ = original.partition(",E2,N5," + "D2,N5," * 4 + "R2,N5,A2,")
    check(switch, "Expected a fighter switch after meeting Bulma")
    visit = "E3,N6," + "D3,N6," * 3 + "R3,N6," * 5 + "A3,N170"
    areas = capture(binary, root, "west", source,
                    prefix + "," + visit + ",R50,N10,A3,N180,E3,N12,B3,N32,A3,N180", 10)
    check(areas[8940] == "ii.passage.066" and areas[9190] == "ii.area.064", "Wrong passage or return")
    west(root / "west")
    check(before == [digest(path) for path in inputs], "Source or binary changed")
    print("PASS West City, padless passage, Flight, return and unchanged inputs", flush=True)


if __name__ == "__main__":
    main()
