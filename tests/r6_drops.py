"""Leave two Colossus drops behind and recover a missed train exhibit by playing."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from campaign import ROOT, check
from earth import walk
from r4_replay import digest, private
from r5_ledger_play import segment
from replay_trace import Trace, test_binary
from tournament import free
from tools.audit.r4_natural import ORIGIN, ROUTES


def colossi(t, src):
    start = t.play(segment(src, 0, 1462))
    check(start["area"] == [20, 4, 1] and [e[1] for e in start["enemies"]] == [100, 100]
          and 185 in start["story_flags"] and 186 not in start["story_flags"],
          "Expected the two Colossi before Goku's wall")
    t.play(segment(src, 1462, 1987))
    won = t.send("details")
    check(not won["enemies"] and won["party"][0][4] == start["party"][0][4] + 472530
          and len(won["pickups"]) == 2 and all("Zenie" in p[0] for p in won["pickups"]),
          "Missing Colossus XP or unclaimed currency")
    walk(t, 376, 90, live=True)
    t.play("U4,A1,N4," + "A1,N4," * 40 + "U100,N80")
    end = t.send("details")
    check(186 in end["story_flags"] and end["area"] == [20, 5, 1] and free(end)
          and end["player"][2] > 0 and not end["pickups"]
          and start["zenie"] == won["zenie"] == end["zenie"], "Loot collected or gate blocked")
    return dict(frames=end["frame"], wallet=end["zenie"], level=end["player"][6])


def train(t, src):
    start = t.play(segment(src, 0, 65427))
    check(start["area"] == [11, 24, 1] and any(e[1] == 41 for e in start["enemies"])
          and 171 in start["story_flags"] and 252 not in start["story_flags"]
          and not start["supplies"][78], "Expected the postgame train encounter")

    def defeated(count, owned):
        r = t.send("details")
        drops = [p for p in r["pickups"] if p[0] == {"Supply": 78}]
        check(r["last"][1] == "inline_0x08083D88" and r["party"][0][4] == start["party"][0][4] + count * 34405
              and r["supplies"][78] == owned and len(drops) == 1 - owned, "Wrong reward or duplicate")
        return r["last"][0]

    def rematch(leave, enter, owned):
        r = t.play(leave)
        check(r["area"] == [11, 23, 1] and r["supplies"][78] == owned, "Wrong inventory on exit")
        r = t.play(enter)
        check(r["area"] == [11, 24, 1] and any(e[1] == 41 and e[4] > 0 for e in r["enemies"])
              and not t.send("details")["pickups"], "No rematch or stale floor item")
        t.play("RA1,R3," * 44 + "N80")

    t.play(segment(src, 65427, 65526))
    missed = defeated(1, 0)
    rematch("L120,N60", "R30,N80,R35,N90", 0)
    recovered = defeated(2, 0)
    t.play("UR14,R26,N50,UR15,N30,DR6,N30,A,N45,R12,N20")
    check(t.state["supplies"][78] == 1, "Could not pick up replacement")
    rematch("A,N60,D15,L120,N60", "R65,N100", 1)
    repeat = defeated(3, 1)
    check(missed < recovered < repeat and free(t.state), "No second and third defeat")
    return dict(frames=t.state["frame"], callbacks=[missed, recovered, repeat])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("colossi", type=Path, help="R5 retries directory for case 54")
    parser.add_argument("museum", type=Path, help="R4 natural recording directory first/museum")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    binary = args.exe or test_binary()
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r6/drop"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    report = {"exe": digest(binary)}
    for case, folder, slot, inputs in (
        (colossi, args.colossi, "c71f64754340690897aa449517e494b3e09b5fe61555d22698e154e40d3ea925",
         "284c6662e0273d0af43548c83d6b3681458bf2a24efb6905c29e1b37b0e7db29"),
        (train, args.museum, ORIGIN, ROUTES["museum"][1]),
    ):
        src = private(folder)
        source = private(src / "start.sav")
        check(digest(source) == slot and digest(private(src / "buttons.txt")) == inputs,
              "Use the original earned recording")
        with Trace(out / case.__name__, source, binary) as t:
            result = case(t, src)
        check(digest(source) == slot, "Changed source")
        report[case.__name__] = dict(result, trace=digest(t.directory / "trace.jsonl"))
        print("PASS", case.__name__, result, flush=True)
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
