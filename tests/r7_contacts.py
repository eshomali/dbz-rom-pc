"""Walk every Legacy II collection contact from Revisit, then try the Journal after Continue."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from campaign import ROOT, SAVE, check
from journal import keys, receipts
from legacy_one import read
from r4_replay import private
from r5_fields import cross, go, save
from r5_patrols import prefix, SLOT
from r6_continuous import play
from r7_journal import seed, select
from replay_trace import Trace, test_binary


def routes(log, report, alternate):
    # Use the independently recorded walks to choose a real pad, sequence
    # of doors and switches. Re-walk each with the live collision grid.
    table = (ROOT / "engine/crates/wf-core/src/legacy/second.rs").read_text("utf8")
    areas = [int(n) for n in re.findall(r'\((\d+), "', table.split("pub const AREAS:")[1].split("];")[0])]
    check(len(areas) == 59, "Check the Revisit roster")
    arrivals = {}
    for line in log.splitlines():
        if line.startswith("R2 padII "):
            a, x, y = map(int, line.split()[2:])
            arrivals[a, x, y] = [a]
        elif line.startswith("R2 actionII "):
            a, x, y, u, v = map(int, line.split()[2:])
            if (a, x, y) in arrivals:
                arrivals[a, u, v] = [*arrivals[a, x, y], (u, v, a+1)]
        elif line.startswith("R2 walkII "):
            a, x, y, u, v, b, j, k, *_ = map(int, line.split()[2:])
            if (a, x, y) in arrivals:
                arrivals.setdefault((b, j, k), [*arrivals[a, x, y], (u, v, b+1)])

    alternatives = {225: (273, 96, 472), 227: (179, 152, 120), 234: (308, 296, 80), 235: (271, 240, 56)}
    result = {}
    for stop in report[:39] + report[42:46]:
        flag = stop["receipt"]
        area = stop["source"]["area"]
        x, y = stop["target"]
        if flag == 224:
            x, y = 1200, 168
        if alternate and flag in alternatives:
            area, x, y = alternatives[flag]
        room = 43 + areas.index(area) if area in areas else 102 + area
        path = min((v for (a, _, _), v in arrivals.items() if a == room), key=len)
        result[flag] = (path.copy(), (x, y))
    # Gohan's wall at 205. Take the northern approach and cross the
    # landing-site lane in 55. The southern entrance ends at a ledge.
    result[228][0].append((176, 328, 308))
    result[294][0][-1] = (0, 296, 158)
    result[294][0].append((248, 177, 158))
    check(len(result) == 43, "Missing contacts")
    return result


def tour(out, source, exe, script, goals, wallet, release):
    out.mkdir()
    with Trace(out / "walk", source, exe) as t:
        t.play(script)
        check(t.state["area"] == [99, 1, 1], "Expected Kame Island")
        for flag, (route, point) in goals.items():
            pad = route[0]
            choice = "R"*pad if pad < 52 else "L"*(102-pad)
            t.play(keys("EDDD" + choice + "A") + "N170")
            check(t.state["area"] == [99, pad+1, 1], f"Missed Revisit {pad} for {flag}")
            for x, y, dest in route[1:]:
                cross(t, x, y, dest, quiet=True)
            go(t, *point, quiet=True)
            # Decline once, accept, then attempt another interaction.
            t.play("N10,lB2,N5,B2,N12,lB2,N5,A2,N25,lB2,N5,B2,N10")
        t.play(keys("EDDDA") + "N175")
        save(t)
    doc = read(out / "walk" / SLOT, "i.area.00")
    expected = {f"optional.{flag}" for flag in goals}
    check(receipts(doc) == expected, f"Incorrect receipts {expected ^ receipts(doc)}")
    check(doc["story"]["zenie"] == wallet+500, "Missing or duplicate hand-in")
    check(len(doc["progress"]["quests"]) == 166, "Lost a quest")
    print("PASS", out.name, len(expected), "ordinary contacts, +500 Z", flush=True)
    if release:
        slot = seed(out, source)
        frames = play(out, "release", ",".join(t.buttons))
        check(read(slot, "i.area.00") == doc, "Release differs from observed walk")
        with Trace(out / "check-locks", slot, exe) as cold:
            cold.play("N195")
            for page, count in [(0, 30), (1, 9), (3, 4)]:
                for i in range(count):
                    # Wait long enough to enter the outing if the receipt
                    # is missing. A quick B could otherwise hide a bad lock.
                    cold.play(select(page, i) + "N155")
                    check(cold.state["area"] == [99, 1, 1], f"Reopened page {page} stop {i}")
                    cold.play(keys("B").rstrip(","))
            cold.play(SAVE + ",N180")
        play(out, "retry", ",".join(cold.buttons))
        after = read(slot, "i.area.00")
        check(after == read(out / "check-locks" / SLOT, "i.area.00"), "Release differs on retry")
        check(after["progress"] == doc["progress"] and after["story"]["zenie"] == wallet+500
              and after["story"]["play_frames"] > doc["story"]["play_frames"], "Duplicate on Continue")
        print("PASS", out.name, frames, "release frames and cold Journal attempts", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path, help="Private r7_journal.py --epilogue output")
    parser.add_argument("log", type=Path, help="Full -TestLegacyThree log with R2 padII and walkII lines")
    parser.add_argument("report", type=Path, help="Private r7_second report.json")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    journal = private(args.journal)
    start = private(journal / "plan" / SLOT)
    original = start.read_bytes()
    rows = [json.loads(r.removeprefix("R6 journal ")) for r in (journal / "generator.log").read_text("utf8").splitlines()
            if r.startswith("R6 journal ")]
    check(rows[0]["id"] == rows[0]["receipts"] == 0, "Expected a fresh deferred route")
    controls = prefix(journal / "plan/return.txt", rows[0]["frame"])
    evidence = private(args.log).read_text("utf8")
    audit = json.loads(private(args.report).read_bytes())["journal"]
    for key in ("WF_MUSEUM_PILOT", "WF_LEGACY_TEST_CONTENT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(key, None)
    folder = Path(tempfile.mkdtemp(dir=ROOT/"checks", prefix="r7-field-"))
    print(folder, flush=True)
    for alternate in (False, True):
        tour(folder / ("alternate" if alternate else "main"), start, args.exe or test_binary(), controls,
             routes(evidence, audit, alternate), rows[0]["z"], args.release)
    check(start.read_bytes() == original, "Changed the source save")
