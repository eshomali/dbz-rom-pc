"""Exercise Legacy I with fresh Windows profiles and the local converted pack."""
from datetime import datetime
import json
from pathlib import Path
import sys

from campaign import CONTENT, CONTINUE, QUICK, ROOT, SAVE, SELECT, TITLE, check, run
from eras import checksum

ARGS = ("--campaign", "legacy-one")
FLY = "E3,N6,A3,N148"
SEARCH = FLY + ",R22,N10,A3,N10,A3,N148"


def read(path, room):
    doc = json.loads(path.read_bytes())
    check(doc.pop("checksum") == checksum(doc), "Bad campaign checksum")
    check(doc["campaign"] == "legacy-one" and doc["room"] == room, f"Wrong save location in {path}")
    return doc


def play(profile, name, menu, buttons, every=75):
    folder = profile.parent / name
    folder.mkdir()
    script = folder / "buttons.txt"
    script.write_text(buttons, encoding="ascii")
    frames = sum(int(k.lstrip("UDLRAESBrlN") or "1") for k in buttons.split(","))
    frames = (frames + every - 1) // every * every
    run(profile, *ARGS, "--launcher-keys", menu, "--input-file", script, "--frames", str(frames),
        "--size", "480x320", "--dump", folder, "--dump-every", str(every))
    rows = [json.loads(line) for line in (folder / "state.jsonl").read_bytes().splitlines()]
    check(len(rows) == frames // every and rows[-1]["outcome"] == "Running", name)
    return rows


def main():
    out = ROOT / "checks" / ("one-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir()
    print("Isolated run", out, flush=True)
    # The north magazine used to intercept X at the island's save point.
    pad_profile = out / "pad-profile"
    rest = "E3,N6,D3,N6,A3,N148"
    play(pad_profile, "island-pad", QUICK, f"N155,{SEARCH},{rest},{SAVE},N100")
    island = read(pad_profile / "saves/legacy-one/slot1.sav", "i.area.00")
    check(island["progress"]["quests"].get("i.island.north") == "active",
          "Saving must not collect a nearby item")

    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    checkpoint = slot.with_suffix(".sav.checkpoint")
    play(profile, "magazines", QUICK, "N155," + (SEARCH + ",") * 3 + SAVE + ",N100", 50)
    opening = read(slot, "i.area.01")
    check(opening["progress"]["quests"] == {
        "i.island.roshi": "complete", "i.island.north": "complete",
        "i.island.east": "complete", "i.house.book": "active",
    }, "Missing opening progress")
    before = slot.read_bytes()
    for name, menu, prefix in [("continue", CONTINUE, ""), ("title", TITLE, SELECT + ",N215,")]:
        row = play(profile, name, menu, prefix + "N155," + SEARCH + ",N70")[-1]
        check(row["field"]["area"] == "i.area.00" and 10204 in row["story"]["flags"], "Wrong return")
        check(slot.read_bytes() == before, "Travel overwrote the manual save")
    record = read(checkpoint, "i.area.00")
    check(record["progress"]["quests"]["i.house.book"] == "complete", "Lost the house magazine")
    original = checkpoint.read_bytes()
    record["progress"]["quests"]["i.frieza.final"] = "complete"
    record["checksum"] = checksum(record)
    checkpoint.write_text(json.dumps(record), encoding="utf8")
    run(profile, *ARGS, "--recover-slot", "1", error="invalid Legacy I progress")
    check(slot.read_bytes() == before, "Invalid progress replaced a healthy slot")
    checkpoint.write_bytes(original)
    run(profile, *ARGS, "--recover-slot", "1")
    check(slot.read_bytes() == original, "Wrong checkpoint restored")
    check({p.name for p in (profile / "saves").iterdir()} == {"legacy-one"}, "Other campaign affected")

    if len(sys.argv) == 2:
        # Replay the complete route captured by the Rust test in a second process.
        long_profile = out / "complete"
        controls = Path(sys.argv[1]).read_text(encoding="ascii").strip()
        rows = play(long_profile, "adventure", QUICK, controls + ",N120," + SAVE + ",N100", 120)
        final = long_profile / "saves/legacy-one/slot1.sav"
        doc = read(final, "ii.future.training")
        check(doc["history"] == ["era.i-to-ii"] and doc["story"]["current"] == 9, "Future leader")
        check(doc["story"]["zenie"] == 7 * 125 + 40, "Side rewards or crossing bonus")
        check("legacy.earned_xp" in doc["progress"]["events"] and
              [doc["story"]["chars"][i]["rec"]["xp"] for i in (0, 9)] == [4505, 4350],
              "Expected Goku's full-route XP including the egg delivery and Trunks' starting XP")
        check({k for k in doc["progress"]["rewards"] if k.startswith("catchup.")} == {"catchup.era.i-to-ii.9"},
              "Automatic level grant outside recruitment")
        check(len(doc["progress"]["quests"]) == 84 and
              set(doc["progress"]["quests"].values()) == {"complete"}, "Unfinished quests")
        check(any(r["field"]["area"] == "i.area.30" and r["players"][0]["skills"] == [7]
                  for r in rows if r["field"] and r["players"]), "Body swap failed to block the beam")
        check(any(r["field"]["area"] == "i.area.40" and 15 in r["players"][0]["skills"]
                  for r in rows if r["field"] and r["players"]), "Beam was not restored")
        check(all(20 not in r["players"][0]["skills"] for r in rows
                  if r["field"] and r["players"] and r["field"]["area"] < "i.area.40"),
              "Super Saiyan learned too early")
        # The original I slot always records 21. With II installed the
        # live game reserves 21 for Kid Trunks and renders Future Trunks as 55.
        future = 55 if (CONTENT / "legacy-two/pack.json").is_file() else 21
        check(doc["story"]["chars"][9]["form"] == 21, "Changed original I form encoding")
        check({0, 2, 3, future} <= {r["players"][0]["form"] for r in rows if r["players"]}, "Forms")
        check(all(r["field"] for r in rows), "Unexpected title screen")
        saved = final.read_bytes()
        last = play(long_profile, "trunks", CONTINUE, "N280")[-1]
        check(last["story"]["current"] == 9 and last["players"][0]["form"] == future, "Lost Trunks")
        check(final.read_bytes() == saved, "Continue changed the handoff")
    print("PASS", out)


if __name__ == "__main__":
    main()
