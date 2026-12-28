"""Exercise guided doors in fresh Windows processes using only controller inputs.

Run without arguments for Legacy I. Pass a guided second.txt and, optionally,
a completed Legacy I test slot under checks to include West City.
"""
from datetime import datetime
from pathlib import Path
import sys

from campaign import CONTINUE, QUICK, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import SEARCH, play, read

ISLAND, HOUSE, LANDING = ("i.area.00", "i.area.01", "i.area.02")

# Start at the island pad, go around the west side of the building and
# approach its actual door. The north wall blocks a direct southeast walk.
DOOR = "D12,N8,L49,N7,D74,N6,R70,N10,U24,N6,R16,N6,U6,N20"
BEACH = "D24,N6,L24,N6,D48,N6,R64,N18"
# Used only after finishing the five opening objectives to restart the
# same walk with the landing route unlocked.
REVISIT = "E3,N6,D3,N6,D3,N6,D3,N6,A3,N160"


def at(row, area, rect):
    field = row["field"]
    if not field or field["area"] != area or field["transition"] or not row["players"]:
        return False
    x0, y0, x1, y1 = rect
    hero = row["players"][0]
    return x0 <= hero["x"] + 8 < x1 and y0 <= hero["y"] + 4 < y1


def ready(rows, area, flag):
    row = rows[-1]
    check(row["field"] and row["field"]["area"] == area, f"Expected {area}, got {row['field']}")
    check(not row["field"]["busy"] and not row["field"]["transition"], "Arrival did not finish")
    check(row["players"] and row["players"][0]["state"] == "idle", "No idle player after travel")
    check(flag in row["story"]["flags"], "Travel changed the active objective")


def locked(rows, area, rect, flag):
    # Both probes end in at least 18 neutral frames, A3 and N180. Require
    # idle samples across the press so a missing door (a punch) fails too.
    ready(rows, area, flag)
    probe = [r for r in rows if r["dump"] >= rows[-1]["dump"] - 190]
    check(all(at(r, area, rect) and r["players"][0]["state"] == "idle" for r in probe),
          f"Expected a locked door at {area} {rect}")


def walk_next(out):
    # Hold R only on the last A of the dialogue. After the east pickup,
    # go around the front stairs on foot, with no Flight or rest in between.
    talk, pause = SEARCH.rsplit(",A3,", 1)
    stay = f"{talk},rA3,{pause}"
    stairs = "L60,N8,U30,N8,R24,N6,U6,N20"
    route = f"N160,{SEARCH},{SEARCH},{stay},{stairs},A3,N180,{stay}"
    rows = play(out / "manual", "walk-next", QUICK, route, 8)
    check(any(at(r, ISLAND, (304, 200, 328, 224)) and 10203 in r["story"]["flags"]
              for r in rows), "East pickup did not leave the player on the island")
    check(any(at(r, HOUSE, (112, 128, 128, 144)) and 10203 in r["story"]["flags"]
              for r in rows), "Could not walk indoors for the next objective")
    ready(rows, HOUSE, 10204)
    print("PASS opt-in walking after island and indoor objectives", flush=True)


def crossing(rows, source, destination, arrival_x):
    # Compare the last position before the fade with the first one after
    # it. This stretch of street has room for the same lane on both sides.
    stable = [r for r in rows if r["field"] and not r["field"]["transition"] and r["players"]]
    for start, end in zip(stable, stable[1:]):
        if start["field"]["area"] == source and end["field"]["area"] == destination:
            before, after = start["players"][0], end["players"][0]
            check(abs(after["x"] - arrival_x) <= 8 and abs(after["y"] - before["y"]) <= 8,
                  f"Wrong arrival lane from {source} to {destination}")
            return
    raise RuntimeError(f"Missing crossing from {source} to {destination}")


def passage(profile, slot, bulma):
    # Passage 66 borders both West City and Big Mouth. Meet Bulma first so
    # both ends are open, then make a fresh save on the West City pad.
    revisit = "E3,N6," + "D3,N6," * 3 + "R3,N6," * 5 + "A3,N170"
    rows = play(profile, "meeting", CONTINUE, f"N160,E2,{bulma},{revisit},{SAVE},N100", 20)
    ready(rows, "ii.area.064", 10295)
    checkpoint = slot.with_suffix(".sav.checkpoint")
    read(slot, "ii.area.064")
    read(checkpoint, "ii.area.064")
    before = slot.read_bytes(), checkpoint.read_bytes()

    # A passage has no save pad. Stop a process inside it and verify both
    # generations, then repeat the trip and return to visit the shop.
    east = "N160,R50,N10,A3,N180"
    rows = play(profile, "passage", CONTINUE, east, 10)
    ready(rows, "ii.passage.066", 10295)
    crossing(rows, "ii.area.064", "ii.passage.066", 4)
    check((slot.read_bytes(), checkpoint.read_bytes()) == before, "Passage replaced a save")
    return f"{east},A3,N180,{revisit}"


def west_city(out, controls, source):
    # Replay the native test's real inputs up to West City. Its first
    # fighter switch immediately follows the conversation with Bulma.
    controls = controls.resolve(strict=True)
    slot = Path("saves/legacy-one/slot1.sav")
    fixture = (source or controls.parent / slot).resolve(strict=True)
    check(fixture.is_relative_to(ROOT / "checks"), "Use a test fixture under checks")
    read(fixture, "ii.future.training")
    switch = ",E2,N5," + "D2,N5," * 4 + "R2,N5,R2,N5,A2,"
    prefix, marker, _ = controls.read_text(encoding="ascii").strip().partition(switch)
    check(marker, "Expected a Legacy II route with a West City fighter switch")
    arrival, bulma = prefix.rsplit(",E2,", 1)
    profile = out / "second"
    (profile / slot).parent.mkdir(parents=True)
    (profile / slot).write_bytes(fixture.read_bytes())
    city, shop = "ii.area.064", "ii.area.091"
    rows = play(profile, "west-city", CONTINUE, f"{arrival},N70,{SAVE},N150", 60)
    ready(rows, city, 10294)
    saved = read(profile / slot, city)
    check(saved["progress"]["quests"].get("ii.city") == "active", "Already met Bulma")
    before = (profile / slot).read_bytes()

    # Walk to Circuit Shack before and after completing ii.city.
    walk = "L154,N10,U110,N45,A3,N180"
    door = (432, 304, 442, 322)
    rows = play(profile, "locked-shop", CONTINUE, f"N160,{walk}", 10)
    locked(rows, city, door, 10294)
    check(not any(r["field"] and r["field"]["area"] == shop for r in rows), "Early shop entry")
    check((profile / slot).read_bytes() == before, "Locked door overwrote West City save")

    # The interior has a save pad past the counter. Loading there must not
    # require or grant the optional data chip quest.
    detour = passage(profile, profile / slot, bulma)
    route = f"{detour},{walk},U32,N8,R58,N8,U87,N15,{SAVE},N100"
    rows = play(profile, "open-shop", CONTINUE, route, 10)
    crossing(rows, city, "ii.passage.066", 4)
    crossing(rows, "ii.passage.066", city, 668)
    check(any(at(r, city, door) and 10295 in r["story"]["flags"] for r in rows),
          "Missed open Circuit Shack")
    check(any(at(r, shop, (64, 320, 98, 346)) for r in rows), "No Circuit Shack arrival")
    ready(rows, shop, 10295)
    inside = read(profile / slot, shop)
    checkpoint = read((profile / slot).with_suffix(".sav.checkpoint"), shop)
    check(checkpoint["progress"] == inside["progress"], "Stale checkpoint after passage")
    expected = dict(saved["progress"]["quests"])
    expected.update({"ii.city": "complete", "ii.mayor": "active"})
    check(inside["progress"]["quests"] == expected, "Shop entry changed quest progress")
    before = (profile / slot).read_bytes()

    rows = play(profile, "leave-shop", CONTINUE, "N160,D87,N8,L58,N8,D32,N10,A3,N180", 10)
    check(any(at(r, shop, (160, 176, 176, 192)) for r in rows), "Wrong interior reload position")
    ready(rows, city, 10295)
    check(at(rows[-1], city, (432, 320, 456, 344)), "Wrong West City return position")
    check((profile / slot).read_bytes() == before, "Return trip overwrote Circuit Shack save")
    print("PASS West City passage, checkpoints, Circuit Shack lock, save, reload and return")


def main(controls=None, source=None):
    out = ROOT / "checks" / "8c-travel" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    print("Isolated run", out, flush=True)
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"

    # A normal A operates the entry door, then saves at the adjacent indoor
    # pad. No objective, Flight command or progress setter grants access.
    rows = play(profile, "enter", QUICK, f"N160,{DOOR},A3,N180,{SAVE},N100", 12)
    check(any(at(r, ISLAND, (240, 128, 280, 168)) for r in rows), "Missed Kame House door")
    ready(rows, HOUSE, 10200)
    saved = read(slot, HOUSE)
    check(saved["progress"]["quests"] == {"i.island.roshi": "active"}, "Unexpected quest progress")
    before = slot.read_bytes()

    # Exercise a normal exit at the southern threshold and a forced exit
    # where the indoor pad and the door overlap. Both lead to the same beach.
    for name, menu, prefix, leave in (
        ("continue", CONTINUE, "", "D20,N8,A3"),
        ("title", TITLE, SELECT + ",N215,", "D11,N8,rA3"),
    ):
        route = f"{prefix}N160,{leave},N180,{BEACH},A3,N180"
        rows = play(profile, name, menu, route, 8)
        check(any(at(r, HOUSE, (112, 128, 128, 144)) for r in rows), "Wrong indoor reload position")
        check(any(at(r, ISLAND, (240, 144, 280, 184)) for r in rows), "Wrong island door arrival")
        locked(rows, ISLAND, (281, 217, 343, 255), 10200)
        check(not any(r["field"] and r["field"]["area"] == LANDING for r in rows), "Early departure")
        check(slot.read_bytes() == before, "Travel overwrote the indoor save")

    # Complete the opening normally. Revisit the island, walk to the very
    # same gate and verify the interaction now reaches the landing site.
    unlocked = out / "unlocked"
    route = "N160," + (SEARCH + ",") * 5 + f"{REVISIT},{DOOR},{BEACH},A3,N180"
    rows = play(unlocked, "departure", QUICK, route, 12)
    check(any(at(r, ISLAND, (281, 217, 343, 255)) and 10205 in r["story"]["flags"]
              for r in rows), "Missed unlocked departure")
    ready(rows, LANDING, 10205)
    check(at(rows[-1], LANDING, (624, 368, 656, 400)), "Wrong landing destination")
    print("PASS Kame House, both load paths, locked and unlocked landing", flush=True)
    walk_next(out)
    if controls:
        west_city(out, controls, source)


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
