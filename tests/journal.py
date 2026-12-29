"""Windows Journal replay and a reserve recovery check on an old II departure."""
from datetime import datetime
from pathlib import Path
import sys

from PIL import Image

from campaign import CONTINUE, ROOT, SAVE, check
from legacy_one import play, read
from replay_trace import Trace


def profile_for(source, label):
    check(source.resolve(strict=True).is_relative_to(ROOT / "checks"), "Use isolated fixtures only")
    out = ROOT / "checks" / ("journal-" + label + datetime.now().strftime("-%Y%m%d-%H%M%S-%f"))
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    slot.write_bytes(source.read_bytes())
    print("Profile", profile, flush=True)
    return profile, slot


def keys(words):
    return "".join(f"{key}2,N6," for key in words)


def receipts(doc):
    return {key for key in doc["progress"]["rewards"] if key.startswith("optional.")}


def fight(t, travel):
    home = t.state["area"]
    field = t.play(travel + "N145,R45,N8,A2,N5,R36")
    check(field["area"][0] == 99 and field["area"][1] in (640, 641, 642, 647, 648, 649, 650, 651),
          f"Ring did not open, ended in {field['area']}")
    for _ in range(150):
        if t.play("RA1,R5")["fade"] != field["fade"]:
            break
    check(t.play("N165")["area"] == home, "Did not win the bout")


def training(source):
    original = source.read_bytes()
    start = read(source, "ii.area.263")
    check(start["progress"]["quests"]["ii.depart"] == "active" and not receipts(start), "Use a pre-Journal save")
    profile, slot = profile_for(source, "practice")
    # Generate controller inputs on a separate copy. The release must then
    # reproduce the wins from the original departure without the observer.
    with Trace(profile.parent / "plan", source) as t:
        t.play("N200")
        for index in range(3):
            fight(t, keys("EUARR" + "D" * index + "A"))
        t.play(SAVE + ",N160")
    play(profile, "rounds", CONTINUE, ",".join(t.buttons), 50)
    won = read(slot, "ii.area.263")
    check(receipts(won) == {"optional.212", "optional.213", "optional.214"}, "Missing training round")
    team = (0, 1, 4, 9, 10)
    xp = lambda doc: [doc["story"]["chars"][i]["rec"]["xp"] for i in team]
    check(xp(won) == [v + 1500 for v in xp(start)], "Wrong team award")
    cap = 12250
    count = (cap - min(xp(won)[1:]) + 499) // 500
    check(0 < count <= 25, "Use a departure with a reserve below level 50 after training")
    repeat = keys("EUARRDDA") + "N145,R45,N8," + keys("ADRAUAA") + "N145,"
    play(profile, "practice", CONTINUE, "N200," + repeat * count + SAVE + ",N160", 50)
    ready = read(slot, "ii.area.263")
    check(xp(ready) == [xp(won)[0]] + [max(v, cap) for v in xp(won)[1:]], "Practice must stop at 50")
    check(ready["progress"] == won["progress"], "Practice repeated a unique reward")
    check(ready["story"]["zenie"] == won["story"]["zenie"], "Practice paid money")
    # Try a fourth prize once nobody needs practice. X must leave the selection open.
    play(profile, "closed", CONTINUE, "N200," + keys("EUARRDDAB") + SAVE + ",N160", 50)
    closed = read(slot, "ii.area.263")
    check(closed["story"]["play_frames"] > ready["story"]["play_frames"] and
          closed["story"]["chars"] == ready["story"]["chars"] and ready["progress"] == closed["progress"],
          "Ring failed to close")
    check(original == source.read_bytes(), "Changed old save")
    print("PASS archived reserve training", count, "extra rounds", xp(ready), flush=True)
    return slot


def campaign(controls, source):
    original = source.read_bytes()
    earlier = read(source, "ii.future.training")
    profile, slot = profile_for(source, "full")
    route = controls.read_text(encoding="ascii").strip()
    # Leave the final confirmation on screen for at least one dump. The
    # controls used to work even when the renderer skipped padless fields.
    before, pair, after = route.rpartition("A2,N5,A2,")
    check(pair and before.endswith(","), "Missing finale confirmation")
    route = before + "A2,N80,A2," + after
    rows = play(profile, "journal", CONTINUE, route + ",N120," + SAVE + ",N180", 65)
    completed = read(slot, "ii.area.263")
    expected = {1, 33, 56, 134, 196, 206, 211, 212, 213, 214, 302, 303, 305, 306}
    expected.update(range(218, 243), range(291, 299), range(400, 405))
    check(receipts(completed) == {f"optional.{n}" for n in expected}, "Journal progress mismatch")
    check(completed["story"]["zenie"] == earlier["story"]["zenie"] + 400 + 750 - 125 + 1000,
          "Wrong payout at departure")
    panels = []
    for number, row in enumerate(rows, 1):
        if row["field"] and row["field"]["area"] == "ii.journal.196":
            path = profile.parent / "journal" / f"f{65 * number:06}.png"
            with Image.open(path) as image:
                pixels = image.convert("RGB")
                # The finale uses a continuous 220-pixel gold rule. The guest
                # label alone and the map's banner are both much shorter.
                panels.append(any(all(pixels.getpixel((x, y)) == (255, 209, 88) for x in range(11, 229))
                                  for y in (29, 108)))
    check(any(panels), "Finale confirmation panel missing from actual frame")
    # Continue from the pad in a second process and take the II -> III exit.
    end = play(profile, "crossing", CONTINUE, "N200," + keys("EA") + "N150," + keys("AA") + "N240", 30)
    check(end[-1]["field"]["area"] == "1-1", "No Snake Way arrival")
    checkpoint = slot.with_suffix(".sav.checkpoint")
    cross = read(checkpoint, "iii.snake_way")
    check(receipts(cross) == receipts(completed) and cross["story"]["zenie"] == completed["story"]["zenie"] + 100,
          "Missing or replayed bonus at the crossing")
    check(earlier["fingerprint"] == cross["fingerprint"], "Changed base binding")
    check(source.read_bytes() == original, "Touched original save")
    print("PASS saved 52 steps, reloaded and crossed to Snake Way", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        training(Path(sys.argv[1]))
    else:
        campaign(Path(sys.argv[1]), Path(sys.argv[2]))
