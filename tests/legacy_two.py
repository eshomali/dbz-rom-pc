"""Replay the Legacy II run from a completed I slot, recover and save in III."""
from datetime import datetime
import json
from pathlib import Path
import sys

from campaign import CONTINUE, ROOT, SAVE, SELECT, TITLE, check, hashes, run
from eras import checksum
from legacy_one import ARGS, play, read
from regression import INPUTS


def check_story(rows):
    # Observe the foreground marker and actual fighter together, including
    # the two different visits to the forest and the arena handoff.
    seen = []
    expected = [(10293, 46, 1), (10304, 191, 1), (10305, 191, 4), (10327, 263, 1)]
    expected += [(10357 + n, area, 0) for n, area in enumerate((263, 61, 113, 227, 46, 320, 278, 306, 263))]
    expected += [(10328, 323, 0), (10329, 324, 0), (10330, 325, 1), (10334, 325, 1),
                 (10335, 325, 1), (10336, 326, 10)]
    for row in rows:
        if not row["field"] or not row["players"]:
            continue
        for flag, area, leader in expected:
            if flag not in row["story"]["flags"] or row["field"]["area"] != f"ii.area.{area:03}":
                continue
            check(row["story"]["current"] == leader, f"Wrong leader at marker {flag}")
            if area == 323:
                check(row["players"][0]["lv"] >= 40, "Underlevelled at the Games")
            if not seen or seen[-1] != flag:
                seen.append(flag)
    check(seen == [flag for flag, _, _ in expected], f"Missing or reordered story markers {seen}")


def check_rounds(rows):
    # Verify the live type, room and leader together after each fade. The
    # three Juniors differ only in their encounter slot and their opponent.
    expected = [(608, 229, 10), (620, 296, 10), (820, 298, 10), (1020, 298, 10),
                (624, 304, 9), (824, 304, 9), (638, 324, 0), (838, 325, 0),
                (640, 325, 1), (840, 325, 10), (1040, 325, 4), (1240, 325, 9),
                (642, 325, 1), (644, 325, 1)]
    sequence = []
    island = []
    for row in rows:
        field = row["field"]
        if not field or field["transition"] or 10100 not in row["story"]["flags"]:
            continue
        if field["area"] == "ii.passage.297":
            check(sequence and sequence[-1] == (620, 296, 10), "Wrong approach to No. 17 pursuit")
            check(row["story"]["current"] == 10 and not row["enemies"], "Island spawned a fourth fight")
            island.append(row)
        for enemy in row["enemies"]:
            if enemy["ty"] not in {x[0] for x in expected}:
                continue
            phase = (enemy["ty"], int(field["area"].split(".")[-1]), row["story"]["current"])
            if not sequence or sequence[-1] != phase:
                sequence.append(phase)
    check(sequence == expected, f"Wrong sequence of staged fights {sequence}")
    check(len(island) >= 5, "Missing playable island pursuit")
    first, last = (r["players"][0] for r in (island[0], island[-1]))
    check(last["x"] > first["x"] and last["y"] > first["y"], "No southeast flight")
    check(len({str(r["camera"]) for r in island}) >= 3, "Camera did not follow the pursuit")
    check(len({(p["hp"], p["ep"], p["form"]) for r in island for p in r["players"]}) == 1,
          "Island changed Piccolo's condition")


def main(controls, source=None):
    controls = controls.resolve(strict=True)
    fixture = source or controls.parent / "saves/legacy-one/slot1.sav"
    check(fixture.resolve(strict=True).is_relative_to(ROOT / "checks"), "Use a test fixture under checks")
    earlier = read(fixture, "ii.future.training")
    check(earlier["chapter"] == "II  Future" and "expansion" not in earlier and
          earlier["progress"]["quests"]["ii.training"] == "complete",
          "Expected an original completed Legacy I slot")
    out = ROOT / "checks" / ("two-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    print("Isolated run", out, flush=True)
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    checkpoint = slot.with_suffix(".sav.checkpoint")
    old = fixture.read_bytes()
    slot.write_bytes(old)
    route = controls.read_text(encoding="ascii").strip()
    rows = play(profile, "second", CONTINUE, route, 60)
    check_story(rows)
    check_rounds(rows)
    check(slot.read_bytes() == old, "Playthrough overwrote the Legacy I slot")
    check(rows[-1]["field"]["area"] == "1-1", "No Snake Way arrival")
    check({0, 1, 4, 9, 10} <= {r["story"]["current"] for r in rows}, "Missing fighter")
    check({2, 16, 17, 56, 28, 54} <= {r["players"][0]["form"] for r in rows if r["players"]}, "Forms")
    crossing = read(checkpoint, "iii.snake_way")
    check(crossing["fingerprint"] == earlier["fingerprint"] and len(crossing["expansion"]) == 40,
          "Invalid pack binding")
    check(crossing["history"] == ["era.i-to-ii", "era.ii-to-iii"] and crossing["spawn"] == [144, 152],
          "Wrong crossing or spawn")
    book, story = crossing["progress"], crossing["story"]
    check(len(book["quests"]) == 166 and set(book["quests"].values()) == {"complete"}, "Journal")
    check(set(book["roster"]) == {"goku", "gohan", "vegeta", "piccolo", "future_trunks"}, "Roster")
    check({"ii.goku.return", "ii.cell.games", "ii.gohan.victory", "ii.goku.sacrifice", "ii.future.resolved",
           "ii.absorb17", "ii.absorb18", "ii.awaken", "iii.other_world",
           "ii.timeline", "ii.radar", "ii.balls.returned"} <= set(book["events"]), "Events")
    check({"collect.ii.sleeve", "collect.ii.egg", "collect.ii.chip", "collect.ii.rescue"} <= set(book["rewards"]),
          "Lost collectible")
    check({f"collect.ii.ball.{i}" for i in range(1, 8)} <= set(book["rewards"]), "Missing Dragon Ball")
    check(story["current"] == 0 and story["chars"][0]["form"] == 2 and
          story["chars"][0]["skills"] == [7, 15, 14] and story["chars"][0]["rec"]["level"] >= 60 and
          story["chars"][1]["rec"]["level"] >= 55, "Other World party")
    if "legacy.earned_xp" in earlier["progress"]["events"]:
        # Older I slots predate the egg hand-in's five XP. Both retain
        # their actual starting XP and earn the same 13,354 in II.
        start_xp = earlier["story"]["chars"][0]["rec"]["xp"]
        check(start_xp in (4500, 4505), "Use the full Legacy I test route")
        check([story["chars"][i]["rec"]["xp"] for i in (0, 1, 4, 9, 10)]
              == [start_xp + 13354, 15124, 14067, 15178, 14597], "Wrong full-route XP distribution")
        check({k for k in book["rewards"] if k.startswith("catchup.")} ==
              {"catchup.era.i-to-ii.9", "catchup.ii.home.1", "catchup.ii.home.4", "catchup.ii.home.10"},
              "Automatic level grant outside recruitment")
    check(story["zenie"] == earlier["story"]["zenie"] + 400 + 6*125 - 125 + 100, "Spent or granted twice")
    check(story["supplies"][1] == earlier["story"]["supplies"][1]+1, "Shop item missing")
    check(story["equipment"] == earlier["story"]["equipment"], "Changed equipment")
    saved = checkpoint.read_bytes()
    for name in ("outcome", "binding"):
        bad = json.loads(saved)
        bad.pop("checksum")
        if name == "outcome":
            bad["progress"]["events"].remove("ii.goku.sacrifice")
        else:
            bad["expansion"] = "0"*40
        bad["checksum"] = checksum(bad)
        checkpoint.write_text(json.dumps(bad), encoding="utf8")
        run(profile, *ARGS, "--recover-slot", "1",
            error="invalid Legacy II progress" if name == "outcome" else "inconsistent Trilogy record")
        check(slot.read_bytes() == old, "Corrupt checkpoint replaced a healthy slot")
    checkpoint.write_bytes(saved)
    run(profile, *ARGS, "--recover-slot", "1")
    check(slot.read_bytes() == saved and any(p.read_bytes() == old for p in slot.parent.glob("*.before-restore-*")),
          "Lost a save generation")
    path = (INPUTS / "story-first-save.txt").read_text(encoding="ascii").strip()
    tail = "N220,D19," + path.split(",D19,", 1)[1]
    play(profile, "other-world", CONTINUE, tail, 120)
    mansion = read(slot, "iii.grand_kai")
    check(mansion["progress"] == book and mansion["story"]["play_frames"] > story["play_frames"],
          "Lost history at mansion")
    before = hashes([slot, checkpoint])
    for name, menu, prefix in [("continue", CONTINUE, ""), ("title", TITLE, SELECT + ",N215,")]:
        end = play(profile, name, menu, prefix + "N120,D105,N165,U12,N50")[-1]
        check(end["field"]["area"] == "1-11" and hashes([slot, checkpoint]) == before, "Mansion reload")
    check({p.name for p in (profile / "saves").iterdir()} == {"legacy-one"}, "Wrote another campaign")
    print("PASS", out)


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
