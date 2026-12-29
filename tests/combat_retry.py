"""Save on the Plateau, lose the fight, and restart via native Windows Continue."""
from datetime import datetime
from pathlib import Path
import re
import sys

from campaign import CONTINUE, QUICK, ROOT, SAVE, check, hashes
from legacy_one import play, read

ROOM = "i.area.23"


def route(controls):
    controls = controls.resolve(strict=True)
    check(controls.is_relative_to(ROOT / "checks"), "Use the native test's isolated recording")
    text = controls.read_text(encoding="ascii").strip()
    # The full Legacy I route rests before every fight. Find the tenth
    # approach by its Flight menu selections, independent of fight length.
    rests = list(re.finditer(r"(?:^|,)E2,N5,D2,N5,A2,N\d+,", text))
    check(len(rests) >= 10, "Expected a full Legacy I recording")
    split = rests[9].end()
    # The current full route opens and cancels the conversation before
    # committing. Older recordings launch the fight on the first visit.
    approach = re.match(r"E2,N5,A2,N\d+,(?:R\d+,N6,)?(?:A2,N5,B2,N5,)?A2,N5,A2,N\d+", text[split:])
    check(approach, "Missing Plateau approach")
    return text[:split], "N180," + approach.group()


def first_round(rows, saved):
    ready = [r for r in rows if r["field"] and r["field"]["area"] == ROOM
             and not r["field"]["transition"] and r["players"]]
    before = next((r for r in ready if 10234 in r["story"]["flags"]), None)
    check(before and not before["enemies"], "Restarted inside a fight")
    record = saved["story"]["chars"][0]["rec"]
    p = before["players"][0]
    check((p["lv"], p["hp"], p["ep"]) == (record["level"], record["hp"], record["ep"]),
          "Continue changed the pre-battle fighter")
    check(all(10101 not in r["story"]["flags"] and 10103 not in r["story"]["flags"] for r in ready),
          "An unfinished battle reached victory or round two")
    opening = next((r for r in ready if 10100 in r["story"]["flags"] and r["enemies"]), None)
    check(opening and 10434 in opening["story"]["flags"], "Missing round-one flag")
    check(opening["story"]["current"] == 0 and opening["field"]["zenie"] == saved["story"]["zenie"],
          "Unexpected party or reward")
    foes = opening["enemies"]
    check(len(foes) == 1 and foes[0]["ty"] == 534 and foes[0]["hp"] == foes[0]["hp_max"] > 0,
          "Wrong or damaged first opponent")
    return opening["players"][0], foes[0]


def main(controls):
    arrival, approach = route(controls)
    out = ROOT / "checks" / ("combat-retry-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir()
    print("Isolated run", out, flush=True)
    profile = out / "profile"
    slot = profile / "saves/legacy-one/slot1.sav"
    checkpoint = slot.with_suffix(".sav.checkpoint")

    play(profile, "plateau", QUICK, f"{arrival}N90,{SAVE},N100", 120)
    saved = read(slot, ROOM)
    book = saved["progress"]
    check(book["quests"].get("i.nappa") == "complete" and book["quests"].get("i.vegeta") == "active",
          "Expected the Plateau pad after Nappa")
    check("catchup.i.vegeta.0" not in book["rewards"], "Already credited the encounter")
    original = hashes([slot, checkpoint])

    loss = play(profile, "loss", CONTINUE, approach + ",N7200", 30)
    first = first_round(loss, saved)
    check(any(r["players"] and r["players"][0]["hp"] == 0 and r["field"]
              and r["field"]["area"] == ROOM for r in loss), "Did not witness a knockout")
    check(hashes([slot, checkpoint]) == original, "KO replaced a save or checkpoint")

    retry = play(profile, "retry", CONTINUE, approach + ",N60", 30)
    check(first_round(retry, saved) == first, "Retry changed the opening combat state")
    check(hashes([slot, checkpoint]) == original, "Retry changed a save or checkpoint")
    check({p.name for p in (profile / "saves").iterdir()} == {"legacy-one"}, "Changed another campaign")
    print("PASS Plateau manual save, knockout and fresh-process retry")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
