"""Exercise alternate quest orders with controller inputs on the installed Windows build."""
import argparse
from pathlib import Path
import tempfile

from campaign import CONTINUE, ROOT, SAVE, check
from journal import fight, keys, receipts, training
from legacy_one import play, read
from r4_replay import private
from r6_continuous import revisit
from r6_journal import EXPECTED, PAGES, SLOT, TEAM
from replay_trace import Trace, test_binary


def seed(folder, source):
    slot = folder / "profile" / SLOT
    slot.parent.mkdir(parents=True)
    slot.write_bytes(source.read_bytes())
    return slot


def select(page, index):
    return keys("EUA" + "R" * page + "D" * index + "A")


def trophy(index, *, upgraded=True):
    party = (0, 1, 3, 2)[index]
    switch = keys("EDDDD" + "R" * party + "A") + "N160,"
    approach = "" if upgraded else "R45,N8,"
    return switch + select(3, index) + "N160," + approach + keys("AA") + "N160,"


def trades(out, source):
    """Use a pre-Journal departure that already finished the independent ship trip."""
    original = source.read_bytes()
    start = read(source, "ii.area.263")
    check(not receipts(start) and start["progress"]["quests"].get("ii.cooler") == "complete",
          "Use an earned pre-Journal departure after Cooler")
    folder = out / "trades"
    slot = seed(folder, source)
    expected = set()

    def visit(page, index, allowed=True):
        script = select(page, index)
        if not allowed:
            return script + keys("B")
        expected.add(f'optional.{PAGES[("ii.absorb18", "ii.ship")[page]][index]}')
        return script + "N155,R45,N8," + keys("AA") + "N160,"

    def save(label, script, payment):
        previous = read(slot, "ii.area.263")
        play(folder / "profile", label, CONTINUE, "N200," + script + SAVE + ",N175", 100)
        doc = read(slot, "ii.area.263")
        check(doc["story"]["play_frames"] > previous["story"]["play_frames"] and receipts(doc) == expected,
              f"Wrong receipts on {label}: {receipts(doc) ^ expected}")
        check(doc["story"]["zenie"] == start["story"]["zenie"] + payment and
              doc["progress"]["quests"] == start["progress"]["quests"], f"Wrong payment on {label}")
        print("PASS", label, len(expected), "receipts", flush=True)

    # Both trades are rejected before the actual delivery. Take the bait
    # route first and keep the autograph unpaid until after Continue.
    script = visit(0, 0) + visit(0, 4, False) + visit(0, 5, False) + visit(0, 3, False)
    script += visit(0, 2) + visit(0, 5, False) + visit(0, 3) + visit(0, 5)
    script += visit(1, 0) + "".join(visit(1, i) for i in (7, 1, 5, 2, 6, 4))
    save("six", script + visit(1, 8, False), 0)
    script = visit(0, 5, False) + visit(0, 1) + visit(0, 4) + visit(1, 8, False) + visit(1, 3)
    save("seven", script, 0)
    save("ship", visit(1, 8), 250)
    save("duplicate", visit(1, 8, False) + visit(0, 4, False) + visit(1, 3, False), 250)
    check(source.read_bytes() == original, "Changed pre-Journal save")


def late_capsule(out, source):
    """Finish the circuit before speaking to the original missable NPC."""
    folder = out / "late"
    slot = seed(folder, training(source))
    start = read(slot, "ii.area.263")
    paid = receipts(start) | {f"optional.{n}" for n in PAGES["ii.depart"][:-1]}
    with Trace(folder / "plan", slot) as t:
        t.play("N210," + "".join(trophy(i, upgraded=False) for i in range(4)).rstrip(","))
        check(t.state["area"][:2] == [99, 81], "Expected the Legacy II departure pad after four trophies")
        for i in range(4, 9):
            fight(t, select(3, i))
        t.play(SAVE + ",N175")
    profile = folder / "profile"
    play(profile, "circuit", CONTINUE, ",".join(t.buttons), 50)
    check(receipts(read(slot, "ii.area.263")) == paid, "Guest wins lost")
    finale = select(3, 9) + "N155,R45,N8,A2,N50,A2,N50,A2,N70,A2,N60,"
    play(profile, "cancel", CONTINUE, "N200," + finale + keys("B") + "N150," + SAVE + ",N170", 35)
    cancelled = read(slot, "ii.area.263")
    check(receipts(cancelled) == paid and cancelled["story"]["zenie"] == start["story"]["zenie"],
          "Cancelled finale paid")
    play(profile, "finish", CONTINUE, "N200," + finale + keys("A") + "N150," + SAVE + ",N170", 35)
    won = read(slot, "ii.area.263")
    paid.add("optional.196")
    check(receipts(won) == paid and won["story"]["zenie"] == start["story"]["zenie"] + 500, "Missing ending")
    # After a cold Continue, reject a second payout and claim 221 for the first time.
    get = "N155,R45,N8," + keys("AA") + "N150,"
    late = select(3, 9) + keys("B") + select(0, 0) + get + select(0, 7) + get
    play(profile, "late-npc", CONTINUE, "N200," + late + select(0, 7) + keys("B") + SAVE + ",N180", 50)
    done = read(slot, "ii.area.263")
    check(receipts(done) == paid | {"optional.206", "optional.221"} and
          done["story"]["zenie"] == won["story"]["zenie"], "Lost or duplicated the late NPC")
    print("PASS 221 after 196, cancelled finale, five guest wins and cold reload", flush=True)


def orders(out, source):
    original = source.read_bytes()
    start = read(source, "ii.area.263")
    paid = EXPECTED - {f"optional.{n}" for n in PAGES["ii.depart"]}
    check(receipts(start) == paid, "Use the earned pre-trophy departure from r6_journal.py")
    records = lambda doc: [doc["story"]["chars"][i]["rec"] for i in TEAM]
    for last in range(4):
        folder = out / f"last-{last}"
        slot = seed(folder, source)
        ids = PAGES["ii.depart"][:4]
        branch = "N200," + "".join(trophy(i) for i in range(4) if i != last)
        branch += select(3, 4) + keys("B") + SAVE + ",N180"
        first = play(folder / "profile", "three", CONTINUE, branch, 75)
        partial = read(slot, "ii.area.263")
        missing = f"optional.{ids[last]}"
        full = paid | {f"optional.{n}" for n in ids}
        check(receipts(partial) == full - {missing}, f"Expected three trophies before {missing}")
        check(not any(r["field"] and r["field"]["area"] == "ii.journal.400" for r in first), "Early circuit")
        # After Continue try the last trophy twice, walk into the circuit,
        # leave before fighting, then try the still locked level-50 finale.
        branch = "N200," + trophy(last) + select(3, last) + keys("B")
        branch += select(3, 4) + "N180," + keys("B") + "N165," + select(3, 9) + keys("B") + SAVE + ",N180"
        second = play(folder / "profile", "four", CONTINUE, branch, 45)
        done = read(slot, "ii.area.263")
        check(receipts(done) == full and done["story"]["play_frames"] > partial["story"]["play_frames"],
              f"Fourth trophy not saved for {missing}")
        areas = {r["field"]["area"] for r in second if r["field"]}
        check("ii.journal.400" in areas and "ii.journal.196" not in areas, f"Guest gate failed for {missing}")
        check(done["story"]["zenie"] == start["story"]["zenie"] and records(done) == records(start),
              "Trophy replaced a hero or paid twice")
        print("PASS last trophy", ids[last], flush=True)
    check(source.read_bytes() == original, "Changed departure")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--departure", type=Path, help="Earned Legacy II save with 42 paid Journal stops")
    parser.add_argument("--before", type=Path, help="Pre-Journal II departure after Cooler")
    parser.add_argument("--late", type=Path, help="Archived pre-Journal departure with an under-level reserve")
    parser.add_argument("--epilogue", type=Path, help="West City credits save from r6_continuous.py")
    parser.add_argument("--exe", type=Path, help="Matching test binary for observing inputs")
    args = parser.parse_args()
    if not any((args.departure, args.epilogue, args.before, args.late)):
        parser.error("Choose a departure or a postgame save")
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r7-journal-"))
    print(out, flush=True)
    if args.departure:
        orders(out, private(args.departure))
    if args.before:
        trades(out, private(args.before))
    if args.late:
        late_capsule(out, private(args.late))
    if args.epilogue:
        seed(out, private(args.epilogue))
        print("PASS earned postgame, field checks and Continue",
              revisit(out, (args.exe or test_binary()).resolve(strict=True), field_checks=True))
