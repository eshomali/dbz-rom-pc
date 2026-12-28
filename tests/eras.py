"""Phase 5. Native era crossings, Windows replacement failure, recovery and Classic parity."""
from datetime import datetime
from hashlib import sha1
import json
import os
import re

from campaign import CONTINUE, EXE, QUICK, ROOT, SAVE, SELECT, TITLE, check, hashes, run
from regression import INPUTS, opening, play as play_classic
from trials import BEACH, EDIT, GOALS, HOUSE, REPORT, SPAR, SWITCH, TRAINING

ARGS = ("--campaign", "era-test")
FIRST, SECOND = "era.i-to-ii", "era.ii-to-iii"
NOTE = "N145,R44,N30,A3,N170"
PREPARE = f"{BEACH},{EDIT},L46,U65,N135,L44,N40,{SAVE}"
TO_PAD = f"U26,L39,N40,{SAVE}"
RETURN = (f"{SELECT},N215,R39,D26,N36,{SWITCH},{SPAR},R25,D22,N24,{REPORT},"
          f"R9,U75,N140,L44,N40,{SAVE}")


def play(out, name, menu, buttons, *, step=30, frames=None, error=None):
    print(name, flush=True)
    capture = out / name
    capture.mkdir()
    source = capture / "controls.txt"
    source.write_text(buttons, encoding="ascii")
    if frames is None:
        frames = sum(int(re.fullmatch(r"[A-Za-z]+(\d+)", part)[1]) for part in buttons.split(","))
        frames = ((frames + step - 1) // step) * step
    run(out / "profile", *ARGS, "--launcher-keys", menu, "--input-file", source,
        "--frames", str(frames), "--size", "480x320", "--dump", capture,
        "--dump-every", str(step), error=error)
    if not error:
        rows = [json.loads(v) for v in (capture / "state.jsonl").read_text(encoding="utf8").splitlines()]
        check(len(rows) == frames // step and rows[-1]["outcome"] == "Running", name + " incomplete")
        return rows


def checksum(body):
    return sha1(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read(path, chapter, room, spawn, cash):
    doc = json.loads(path.read_bytes())
    check(doc.pop("checksum") == checksum(doc), "Bad checksum")
    check((doc["schema"], doc["campaign"], doc["chapter"], doc["room"], doc["spawn"]) ==
          (3, "era-test", chapter, room, spawn), f"Wrong destination in {path.name}")
    book, s = doc["progress"], doc["story"]
    chars, members = s["chars"], book["roster"]
    phase = chapter.split(".")[0]
    history = {"i": [], "ii": [FIRST], "iii": [FIRST, SECOND]}[phase]
    check(doc["history"] == history and set(history) <= set(book["events"]), "Crossing history")
    check(s["zenie"] == cash and s["supplies"][1] == 2, "Lost items or duplicated money")
    check(s["equipment"] == [1] and not any(c["equip"][0] == 1 for c in chars), "Equipment reset")
    check(book["quests"]["i.island.advice"] == "active", "Optional quest dropped")
    check(len(book["rewards"]) == len(set(book["rewards"])), "Repeated grant")
    current = 9 if chapter == "ii.future" else 0
    check(s["current"] == current and [i for i, c in enumerate(chars) if c["flags"] & 1] == [current],
          "Wrong active fighter")
    goku = chars[0]["rec"]
    expected = {"i": (3, 30, 8, 0), "ii": (30, 4350, 14, 9), "iii": (60, 17700, 22, 19)}
    check(tuple(goku[k] for k in ("level", "xp", "str_", "points")) == expected[phase],
          f"Lost Goku's build in {chapter}: {goku}")
    if phase != "i":
        check("future_trunks" in members and "kid_trunks" not in members and chars[9]["form"] == 21
              and chars[9]["rec"]["xp"] == 4350, "Trunks identities or XP")
        check("20" in members["goku"]["learned"], "Transformation unlock lost")
    if cash >= 70:
        check(all(book["quests"][q] == "complete" for q in GOALS), "Missing quest history")
        check(chars[1]["rec"]["xp"] == (4380 if phase == "ii" else 14850), "Gohan XP")
        check(members["goku"]["loadout"] == ([7, 20, 15, 14] if phase == "ii" else [7, 15, 14]),
              "Move list did not follow story")
    if phase == "iii":
        check(chars[0]["form"] == 2 and book["quests"]["ii.earth.depart"] == "complete",
              "Missing halo or open finale")
    return doc


def interrupted(out, name, slot, checkpoint):
    before = hashes([slot, checkpoint])
    # The Windows CRT permits a reader but denies delete sharing. This blocks
    # the final rename after the verified temp and backup have been written.
    with checkpoint.open("rb"):
        play(out, name, CONTINUE, NOTE, error="checkpoint:")
    check(before == hashes([slot, checkpoint]), "Interrupted write changed the last good save")
    backup = checkpoint.with_suffix(".checkpoint.bak")
    check(backup.read_bytes() == checkpoint.read_bytes(), "Publication did not reach the rename")
    check(not list(slot.parent.glob("*.tmp-*")), "Leaked temporary file")


def recover(out, slot, checkpoint):
    before = slot.read_bytes()
    run(out / "profile", *ARGS, "--recover-slot", "1")
    check(slot.read_bytes() == checkpoint.read_bytes(), "Wrong recovery")
    check(any(p.read_bytes() == before for p in slot.parent.glob("*.before-restore-*")),
          "Recovery discarded the previous manual save")


def fight():
    """Leave the mansion, defeat the first group, gain a level and beat the cave guard."""
    talk = "A2,N21,"
    blast = "B6,N22,"
    walk = "N120,D105,N165,U12,N50,"
    to_field = walk + talk * 86 + "N90,D86,R350,N45," + talk * 76 + "N80,D24,R92,N80,"
    opening = to_field + talk * 22 + "N40,R65,D48,R8," + blast * 22 + "N130,"
    bend = opening + "R60,U58,R43,U110,N65,U39,N60," + talk * 6 + "A2,N18,U55,R217,D89,N92,"
    clearing = bend + talk * 10 + "N10,D154,R221,N65," + talk * 46 + "N10,D124,R190,N65,"
    boss = clearing + talk * 18 + "N10,R8," + "B6,N20," * 22 + "N45," + "A3,N6," * 92
    won = boss + "N70,N130," + talk * 34 + "N120,"
    back = won + "L42,N115,L159,U125,L34,U60,N34,U64,D4," + "A3,N5," * 85
    return back + "N120,D23,L160,D74,N80,D85,L205,N95,D16,L297,U165,N120,U45,N50," + SAVE


def check_thresholds(out, slot):
    # Exercise the same decoder used for recovery with copies at both sides
    # of level 61. The first Classic increment is 675 XP.
    profile = out / "thresholds"
    checkpoint = profile / "saves/era-test/slot1.sav.checkpoint"
    checkpoint.parent.mkdir(parents=True)
    for xp, level, valid in [(18374, 60, True), (18374, 61, False), (18375, 61, True)]:
        doc = json.loads(slot.read_bytes())
        doc.pop("checksum")
        doc["story"]["chars"][0]["rec"].update(level=level, xp=xp)
        doc["checksum"] = checksum(doc)
        checkpoint.write_text(json.dumps(doc), encoding="utf8")
        run(profile, *ARGS, "--recover-slot", "1", error=None if valid else "inconsistent era or party")
        recovered = checkpoint.with_suffix("")
        check((recovered.read_bytes() == checkpoint.read_bytes()) == valid, "Incorrect XP recovery decision")


def main():
    check(os.name == "nt", "Run on Windows to exercise sharing violations")
    out = ROOT / "checks" / ("eras-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    profile = out / "profile"
    profile.mkdir(parents=True)
    print("Isolated run", out, flush=True)
    slot = profile / "saves/era-test/slot1.sav"
    checkpoint = slot.with_suffix(".sav.checkpoint")
    backup = slot.with_suffix(".sav.checkpoint.bak")

    play(out, "before-future", QUICK, PREPARE)
    read(slot, "i.earth", HOUSE, [52, 128], 10)
    check(not checkpoint.exists(), "Ordinary doorway created a crossing checkpoint")
    manual = slot.read_bytes()
    # Seed the isolated profile with a valid older checkpoint to obstruct.
    checkpoint.write_bytes(manual)
    interrupted(out, "interrupt-first", slot, checkpoint)
    play(out, "first", CONTINUE, NOTE)
    future = read(checkpoint, "ii.future", TRAINING, [200, 664], 50)
    check(slot.read_bytes() == manual == backup.read_bytes(), "Manual save overwritten")
    play(out, "repeat-first", CONTINUE, NOTE)
    check(read(checkpoint, "ii.future", TRAINING, [200, 664], 50) == future, "First crossing changed")
    recover(out, slot, checkpoint)
    play(out, "future-pad", CONTINUE, "N150," + TO_PAD)
    read(slot, "ii.future", TRAINING, [142, 627], 50)
    before_return = checkpoint.read_bytes()
    rows = play(out, "before-other-world", TITLE, RETURN)
    check(any(row["enemies"] and row["story"]["current"] == 1 for row in rows), "No Gohan spar")
    read(slot, "ii.earth", HOUSE, [52, 128], 70)
    check(checkpoint.read_bytes() == before_return, "Lost the first crossing checkpoint")
    manual = slot.read_bytes()
    interrupted(out, "interrupt-second", slot, checkpoint)
    play(out, "second", CONTINUE, NOTE)
    snake = read(checkpoint, "iii.other_world", "iii.snake_way", [144, 152], 170)
    check(backup.read_bytes() == before_return and slot.read_bytes() == manual, "Lost the earlier saves")
    play(out, "repeat-second", CONTINUE, NOTE)
    check(read(checkpoint, "iii.other_world", "iii.snake_way", [144, 152], 170) == snake,
          "Second crossing changed")
    recover(out, slot, checkpoint)
    check(slot.read_bytes() != manual, "No recovered slot")

    # Reuse Classic's controls from the first downward movement after the
    # title and prologue. The carried fighter needs no Classic initialization.
    path = (INPUTS / "story-first-save.txt").read_text(encoding="ascii").strip()
    check(path.count(",D19,") == 1, "Classic route changed")
    tail = "N220,D19," + path.split(",D19,", 1)[1]
    route = play(out, "other-world", CONTINUE, tail, frames=220 + 21695 - 7826, step=110)
    mansion = read(slot, "iii.other_world", "iii.grand_kai", [272, 338], 170)
    check(mansion["progress"] == snake["progress"] and mansion["story"]["play_frames"] >
          snake["story"]["play_frames"] > future["story"]["play_frames"], "Lost time or history")
    check_thresholds(out, slot)
    saved = hashes([slot, checkpoint])
    after = play(out, "mansion-continue", CONTINUE, "N120,D105,N165,U12,N50")
    check(after[1]["field"]["area"] == "1-10" and after[-1]["field"]["area"] == "1-11",
          "Cannot leave the mansion after load")
    check(saved == hashes([slot, checkpoint]), "Continue wrote the saves")
    check(not list((profile / "saves").glob("slot*")), "Leaked into Classic")

    # Win the first scripted fight that guards the cave, then return west
    # and use the mansion pad again. There is no save injection on this route.
    combat = play(out, "cave-guard", CONTINUE, fight(), step=55)
    arena = [r for r in combat if (r["field"] or {}).get("area") == "1-15"]
    check(any(r["enemies"] for r in arena) and not arena[-1]["enemies"]
          and 10 in arena[-1]["story"]["flags"], "Missing cave victory callback")
    check(any(r["shots"] for r in arena) and any(r["players"][0]["state"] == "punch" for r in arena),
          "Combat controls")
    check(slot.with_suffix(".sav.bak").read_bytes() != slot.read_bytes(), "Missing previous manual save")
    check(hashes([slot.with_suffix(".sav.bak"), checkpoint]) == saved, "Unexpected checkpoint rotation")
    won = json.loads(slot.read_bytes())
    rec = won["story"]["chars"][0]["rec"]
    check((rec["level"], rec["xp"], rec["str_"], rec["points"], won["story"]["zenie"]) ==
          (61, 19000, 22, 22, 185), "Post-fight XP, build or wallet")
    check(won["progress"] == mansion["progress"] and won["spawn"] == [270, 338], "Lost journal or position")
    saved = hashes([slot, checkpoint])
    resumed = play(out, "victory-continue", CONTINUE, "N150")[-1]
    hero = resumed["players"][0]
    check(10 in resumed["story"]["flags"] and resumed["field"]["area"] == "1-10"
          and (hero["lv"], hero["hp"], hero["ep"]) == (61, rec["hp"], rec["ep"]),
          "Reloaded the wrong outcome or stats")
    check(hashes([slot, checkpoint]) == saved, "Reload wrote a slot")

    # Even a correctly checksummed record cannot skip a required outcome.
    invalid = json.loads(slot.read_bytes())
    invalid.pop("checksum")
    invalid["progress"]["events"].remove("ii.goku.sacrifice")
    invalid["checksum"] = checksum(invalid)
    bad = out / "inconsistent"
    damaged = bad / "saves/era-test/slot1.sav"
    damaged.parent.mkdir(parents=True)
    damaged.write_text(json.dumps(invalid), encoding="utf8")
    run(bad, *ARGS, "--launcher-keys", CONTINUE, "--frames", "10", error="inconsistent era or party")

    print("Classic comparison", flush=True)
    classic = out / "classic"
    (classic / "profile").mkdir(parents=True)
    reference = play_classic(classic, TITLE, "story-first-save", 21695, 330)
    trail = opening(route)
    check(trail == opening(reference), "Opening flags, triggers or route diverged")
    result = dict(passed=True, executable=hashes([EXE])[0], opening=trail, manual=saved[0],
                  crossing=saved[1], history=won["history"], zeni=won["story"]["zenie"], level=rec["level"])
    (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print("PASS", out / "result.json")


if __name__ == "__main__":
    main()
