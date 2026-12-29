"""Staged economy boundaries. Only starting values are edited in disposable copies."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from campaign import ROOT, SAVE, check
from eras import checksum
from journal import keys, receipts
from legacy_one import read
from r4_replay import private
from r6_journal import EXPECTED, PAGES, SLOT, TEAM, ordinary
from replay_trace import Trace, test_binary

LIMIT = 2**32 - 1
LEVEL_50 = 12250
FOOD = (1, 3, 7)
BUY = keys("EDDDDDA") + "N160,"
PRACTICE = keys("EUARRDDA") + "N155,"
PRIZE = keys("EUARRR" + "D" * 9 + "A") + "N155,"
POINTS = ("level", "xp", "points")


def run(out, name, doc, commands, binary):
    seed = out / (name + ".sav")
    seed.write_text(json.dumps({**doc, "checksum": checksum(doc)}), encoding="utf-8")
    with Trace(out / name, seed, binary) as t:
        t.play("N200," + commands + SAVE + ",N160")
    end = read(out / name / SLOT, "ii.area.263")
    check(end["story"]["play_frames"] > doc["story"]["play_frames"], f"No save at {name}")
    return end


def summary(doc):
    return [[doc["story"]["chars"][i]["rec"][k] for k in POINTS] for i in TEAM]


def level_below_cap(xp):
    return max(lv for lv in range(1, 51) if 5 * lv * (lv - 1) <= xp)


def shop(out, source, binary):
    for n, (price, item) in enumerate(zip((125, 350, 1550), FOOD)):
        for money in (price - 1, price):
            doc = read(source, "ii.area.263")
            story = doc["story"]
            story["zenie"] = money
            for k in FOOD[:n]:
                story["supplies"][k] = 255
            story["supplies"][item] = 254
            # When funds are short, Buy leaves the menu open.
            purchase = money == price
            moves = BUY if purchase else BUY + keys("B")
            end = run(out, f"shop-{money}", doc, moves, binary)
            expected = story["supplies"].copy()
            expected[item] += purchase
            check(end["story"]["supplies"] == expected and end["story"]["zenie"] == (0 if purchase else money),
                  f"Wrong deduction or stack at {money} Z")
            check(end["progress"] == doc["progress"] and summary(doc) == summary(end), "Shop changed progress")
    doc = read(source, "ii.area.263")
    doc["story"]["zenie"] = LIMIT
    for k in FOOD:
        doc["story"]["supplies"][k] = 255
    end = run(out, "full", doc, BUY + keys("B"), binary)
    check(end["story"]["supplies"] == doc["story"]["supplies"] and end["story"]["zenie"] == LIMIT,
          "Purchase charged a full bag")
    print("PASS staged shop, short funds and final units for three stacks, full bag", flush=True)


def reserves(out, source, binary):
    doc = read(source, "ii.area.263")
    check(receipts(doc) == EXPECTED - {f"optional.{i}" for i in PAGES["ii.depart"]},
          "Use a pre-trophy departure with all three sparring prizes")
    # Stagger all four shortfalls, including exactly one XP and exactly 500.
    for i, xp in zip(TEAM[1:], (12249, 11750, 11650, 10899)):
        rec = doc["story"]["chars"][i]["rec"]
        level = level_below_cap(xp)
        rec["points"] += ordinary(level) - ordinary(rec["level"])
        rec["level"], rec["xp"] = level, xp
    expected = summary(doc)
    for n in range(5):
        if n == 0:
            # Cancel before accepting a completed drill.
            commands = PRACTICE + keys("ADRAUAB") + "N165,"
        elif n == 4:
            # Once all four are at 50 the third ring remains closed.
            commands = keys("EUARRDDAB")
        else:
            commands = PRACTICE + keys("ADRAUAA") + "N165,"
            for row in expected[1:]:
                xp = min(LEVEL_50, row[1] + 500)
                level = level_below_cap(xp)
                row[:] = [level, xp, row[2] + ordinary(level) - ordinary(row[0])]
        end = run(out, f"reserve-{n}", doc, commands, binary)
        check(summary(end) == expected and end["progress"] == doc["progress"], f"Repeat reward in round {n}")
        check(end["story"]["zenie"] == doc["story"]["zenie"], "Practice paid money")
        doc = end
    print("PASS staged practice, simultaneous deficits 1, 500, 600, 1351 XP, closure and cancellation", flush=True)


def wallet(out, source, binary):
    doc = read(source, "ii.area.263")
    check(receipts(doc) == EXPECTED - {"optional.196"}, "Use the pre-finale departure")
    doc["story"]["zenie"] = LIMIT - 1
    won = run(out, "prize", doc, PRIZE + keys("AAAAA") + "N165,", binary)
    check(won["story"]["zenie"] == LIMIT and receipts(won) == EXPECTED, "Uncapped finale reward")
    # Make room for a duplicate, then attempt to collect a second time after Continue.
    spent = run(out, "spend", won, BUY, binary)
    check(spent["story"]["zenie"] == LIMIT - 125, "Failed to spend after saturation")
    closed = run(out, "reclaim", spent, PRIZE + keys("B"), binary)
    check(closed["story"]["zenie"] == LIMIT - 125 and closed["progress"] == won["progress"],
          "Regained a saturated bonus after spending")
    print("PASS staged wallet, capped finale, spend and attempted duplicate after Continue", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="private output directory from r6_journal.py")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    folder = private(args.run)
    exe = args.exe or test_binary()
    output = ROOT / "checks/r6/journal" / ("limits-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    output.mkdir(parents=True)
    print(output, flush=True)
    departure, finale = folder / "departure" / SLOT, folder / "finale" / SLOT
    original = (departure.read_bytes(), finale.read_bytes())
    shop(output, departure, exe)
    reserves(output, departure, exe)
    wallet(output, finale, exe)
    check(original == (departure.read_bytes(), finale.read_bytes()), "Changed a source slot")
