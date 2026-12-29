"""Finish the last three Journal pages on an earned 52-entry departure save."""
from pathlib import Path
import sys

from campaign import CONTINUE, SAVE, check
from journal import keys, profile_for, receipts
from legacy_one import play, read

PAGES = [
    [4, 48, 34, 57, 58, 62, 65, 66, 23, 24, 22, 208, 210],
    [144, 154, 156, 157, 45, 215, 216, 217, 195],
    [91, 97, 112, 114, 117, 115, 118, 1116, 119, 123],
]
DRILLS = {97: "LUR", 112: "URD", 117: "LA", 118: "UA", 119: "RA", 123: "RDL",
          215: "ULA", 216: "DRLA", 217: "RUALA"}


def open_entry(page, index):
    return keys("EUA" + "R" * (page + 4) + "D" * index + "A")


def visit(page, index):
    item = PAGES[page][index]
    select = ""
    if 215 <= item <= 217:
        select = keys("EDDDD" + "R" * (item - 215) + "A") + "N155,"
    return select + open_entry(page, index) + "N155," + keys("A" + DRILLS.get(item, "") + "A") + "N155,"


def campaign(source):
    original = source.read_bytes()
    start = read(source, "ii.area.263")
    expected = receipts(start)
    check(len(expected) == 52 and "optional.1" in expected, "Use the 52-outing Journal save")
    profile, slot = profile_for(source, "memories")
    # Each launch must retain the previous page. Stop after taking the first
    # part and try to take another one before returning to the relay.
    for name, page, indices in [("friends", 0, range(13)), ("lessons", 1, range(9)),
                                ("holding", 2, range(4)), ("installed", 2, range(4, 10))]:
        route = "N190," + "".join(visit(page, n) for n in indices)
        expected.update(f"optional.{PAGES[page][n]}" for n in indices)
        if name == "holding":
            route += open_entry(2, 5) + keys("B")
        play(profile, name, CONTINUE, route + SAVE + ",N145", 55)
        saved = read(slot, "ii.area.263")
        check(receipts(saved) == expected, f"Wrong receipts after {name} {receipts(saved) ^ expected}")
        check(saved["progress"]["quests"] == start["progress"]["quests"], "Changed the story")
        check(saved["story"]["zenie"] == start["story"]["zenie"], "Paid twice")
        print("Passed", name, len(expected), flush=True)
    buttons = "N200," + keys("EA") + "N150," + keys("AA") + "N240"
    result = play(profile, "crossing", CONTINUE, buttons, 30)
    check(result[-1]["field"]["area"] == "1-1", "Wrong crossing")
    end = read(slot.with_suffix(".sav.checkpoint"), "iii.snake_way")
    check(receipts(end) == expected and len(expected) == 84, "Lost a Journal entry on crossing")
    check(source.read_bytes() == original, "Source slot changed")
    print("PASS all 84 receipts after Snake Way arrival")


if __name__ == "__main__":
    campaign(Path(sys.argv[1]))
