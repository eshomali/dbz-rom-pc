"""Two clean Windows launches across an unfinished hand-in, then a final reload."""
from pathlib import Path
import tempfile

from campaign import CONTINUE, QUICK, ROOT, SAVE, check
from legacy_one import FLY, SEARCH, play, read


def main():
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r3-pieces-"))
    print("Private output", out, flush=True)
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    rest = "E3,N6,D3,N6,A3,N148,"
    talk = FLY + ",R22,N10,A3,N10,"
    # Pick east first. Read its own conversation and back out, give it,
    # then select the same one again. Neither reading nor a repeat pays.
    play(profile, "east", QUICK, "N155," + (SEARCH + ",") * 4 + talk +
         "R3,N8,R3,N8,l3,N8,B3,N8,A3,N8,L3,N8,A3,N8,B3,N8," + rest + SAVE + ",N100", 50)
    first = read(slot, "i.area.00")
    book = first["progress"]
    check(book["quests"]["i.island.return"] == "active", "premature departure")
    check([x for x in book["events"] if x.startswith("i.part.")] == ["i.part.book.east"],
          "lost partial delivery or duplicate")
    play(profile, "finish", CONTINUE, "N155," + talk + "L3,N8,A3,N8,A3,N190," + rest + SAVE + ",N100")
    final = read(slot, "i.area.02")
    done = final["progress"]
    check(done["quests"]["i.island.return"] == "complete" and done["quests"]["i.landing"] == "active",
          "incomplete return or skipped arrival")
    check(not any(x.startswith("i.part.") for x in done["events"]), "stale pieces")
    # The guided curve pays no fight XP at the island. Compare the whole
    # outcome to the normal hand-in instead of applying the GBA XP scale.
    other = out / "standard"
    play(other, "together", QUICK, "N155," + (SEARCH + ",") * 5 + "N42," + rest + SAVE + ",N100")
    together = read(other / "saves/legacy-one/slot1.sav", "i.area.02")
    check(done == together["progress"] and final["story"]["chars"] == together["story"]["chars"],
          "partial hand-in and regular hand-in gave different progress")
    row = play(profile, "reload", CONTINUE, "N180")[-1]
    check(row["field"]["area"] == "i.area.02" and read(slot, "i.area.02") == final, "bad reload")
    print("PASS partial return, duplicate, saved progress, departure, reload")


if __name__ == "__main__":
    main()
