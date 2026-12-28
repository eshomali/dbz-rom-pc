"""Fresh-process Trilogy checks against the generated event-test fixtures."""
from datetime import datetime
from pathlib import Path
import sys

from campaign import CONTINUE, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import play, read


def flight(row):
    return "E3,N8," + "D3,N8," * row + "A3,N175,"


def nested_visit(root, source):
    # Take a two-step path, close at its midpoint, go home, then resume.
    profile = root / "nest" / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    slot.write_bytes((source / "clear.sav").read_bytes())
    path = "E3,N175," + flight(2) + flight(0) + "A3,N8,A3,N175," + flight(1) + SAVE + ",N200"
    play(profile, "first", CONTINUE, "N175," + path)
    half = read(slot, "i.area.04")
    q = half["progress"]["quests"]
    check(q.get("i.detour.egg") == "complete" and q.get("i.detour.nest") == "active", "Lost first step")
    play(profile, "resume", CONTINUE, "N175," + flight(4) + path)
    done = read(slot, "i.area.04")
    check(done["progress"]["quests"] == {**q, "i.detour.nest": "complete"}, "Wrong resumed quest")
    check(done["story"]["zenie"] == half["story"]["zenie"] + 125, "Wrong side quest reward")
    print("Passed partial quest and reward")


def main(source):
    source = source.resolve(strict=True)
    check(source.is_relative_to(ROOT / "checks"), "Use the event test's isolated output")
    root = ROOT / "checks" / ("third-windows-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    print("Isolated run", root.name, flush=True)
    for name, room, area in [("earth", "iii.field.2.8.1", "2-8"), ("clear", "iii.field.4.1.1", "4-1")]:
        profile = root / name / "profile"
        slot = profile / "saves/legacy-one/slot1.sav"
        slot.parent.mkdir(parents=True)
        slot.write_bytes((source / f"{name}.sav").read_bytes())
        before = read(slot, room)
        for action, menu, prefix in [("launcher", CONTINUE, ""), ("title", TITLE, SELECT + ",N220,")]:
            state = play(profile, action, menu, prefix + "N195")[-1]
            check(state["field"]["area"] == area, f"{name} {action} Continue")
            check(state["story"]["current"] == before["story"]["current"], "Wrong leader")
            check(read(slot, room) == before, "Continue changed the slot")
        if name == "earth":
            check("iii.seven_years" in before["progress"]["events"], "No time jump")
            check(before["story"]["current"] == 1, "Gohan missing")
            play(profile, "save", CONTINUE, "N185," + SAVE + ",N200")
            now = read(slot, room)
            check(now["story"]["play_frames"] > before["story"]["play_frames"], "No Earth save")
            check(now["progress"] == before["progress"], "Save changed history")
            check(slot.with_suffix(".sav.bak").read_bytes() == (source / "earth.sav").read_bytes(),
                  "Wrong Earth backup")
        else:
            check("iii.credits" in before["progress"]["events"], "Credits marker missing")
            # Enter the earlier campaigns via the new gate and save on the island.
            enter = "N170,E3,N175"
            play(profile, "visit", CONTINUE, enter + "," + SAVE + ",N200")
            visit = read(slot, "i.area.00")
            check(visit["chapter"] == "III  Revisit", "Wrong chapter during revisit")
            check(visit["progress"] == before["progress"], "Visit changed history")
            back = "N175,E3,N8," + "D3,N8," * 4 + "A3,N180"
            state = play(profile, "back", CONTINUE, back)[-1]
            check(state["field"]["area"] == "4-1", "Could not return to West City")
            if "i.detour.egg" not in before["progress"]["quests"]:
                nested_visit(root, source)
        check({p.name for p in (profile / "saves").iterdir()} == {"legacy-one"}, "Wrong profile")
        print(f"Passed {name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
