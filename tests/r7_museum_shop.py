"""Use ordinary purchases and resales to test every exhibit price to the last Z."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from campaign import ROOT, check
from r4_replay import digest, private
from r5_ledger_play import segment
from replay_trace import Trace, test_binary
from tools.audit.r4_natural import ORIGIN, ROUTES

# West City supply menu in the order displayed after the story. For the two
# later shops, preserve the steak for trading and the first shop's exhibit.
BASKETS = {
    50: (30000, [0, 0, 0, 16, 0, 3, 0, 0, 0]),
    66: (25000, [1, 1, 1, 9, 1, 1, 1, 1, 1]),
    67: (50000, [1, 1, 3, 3, 1, 1, 1, 1, 1]),
}
ENTRY = re.compile(r"ShopItem \{ category: (\d+), item: (\d+), price: (\d+), flag: (\d+) \}")


def offers(t):
    r = t.send("details")
    check(r["menu"] == "Shop" and "sell: false" in r["screen"], "Not at the buy list")
    return [tuple(map(int, v)) for v in ENTRY.findall(r["screen"])]


def budget(t, short):
    # The starting wallet is a multiple of five. One pair of half-price
    # resales loses exactly one extra Z to integer rounding.
    t.play("B3,N60,D4,N9,A3,N75")
    check(offers(t)[6] == (1, 65, 6545, 0), "Gear offer")
    t.play("D2,N5," * 6 + ("A2,N11,A2,N30" if short else "A2,N30"))
    check(t.state["zenie"] == 128595 - (2 if short else 1) * 6545, "Gear purchase")
    if short:
        t.play("B3,N70,B3,N80,D3,N6,A3,N90")
        t.play("D2,N5," * 8 + "A2,N11,A2,N30")
        check(t.state["zenie"] == 115505 + 2 * 3272 and 65 not in t.state["equipment"], "Resale")
        t.play("B3,N70,A3,N78,A2,N75")
    else:
        t.play("B3,N70,A2,N75")
    check(t.state["zenie"] == 122050 - short and offers(t)[-1] == (0, 50, 30000, 1), "Supply list")


def purchase(t, recording, item, short):
    price, counts = BASKETS[item]
    t.play(segment(recording, 0, 119545))
    check(t.state["area"][:2] == [0, 92] and t.state["zenie"] == 128595
          and not t.state["supplies"][item], "Wrong shop or seed")
    budget(t, short)
    t.play(",".join((("D2,N5," if i else "") + "A2,N12," * n).rstrip(",")
                    for i, n in enumerate(counts) if i or n))
    if item != 50:
        check(t.state["supplies"][50] == 1 and all(e[:2] != (0, 50) for e in offers(t)), "Stock 50")
        t.play(segment(recording, 119669, 135533))
        check(t.state["area"][:2] == [7, 2] and [259, 3] in t.state["nodes"], "Missed vendor")
        if item == 67:
            t.play("D2,N5")
    before = t.send("details")
    row = 9 if item == 67 else 8
    expected = (0, item, price, 1)
    check(before["zenie"] == price - short and f"], sel: {row}," in before["screen"]
          and offers(t)[row] == expected and not before["supplies"][item], "Wrong price or selection")
    owned = before["supplies"].copy()
    owned[item] = int(not short)
    for _ in range(2):
        r = t.play("A2,N30")
        check(r["zenie"] == (price - 1 if short else 0) and r["supplies"] == owned
              and r["equipment"] == before["equipment"] and r["story_flags"] == before["story_flags"],
              "Payment or inventory changed unexpectedly")
        check((expected in offers(t)) == short, "Wrong single-copy stock")
    return dict(item=item, price=price, wallet=before["zenie"], after=r["zenie"],
                owned=owned[item], frames=r["frame"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Private R4 first/museum directory")
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    binary = args.exe or test_binary()
    recording = private(args.recording)
    seed = private(recording / "start.sav")
    check(digest(seed) == ORIGIN and digest(private(recording / "buttons.txt")) == ROUTES["museum"][1],
          "Use the original earned recording")
    for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
        os.environ.pop(flag, None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks/r7/museum"
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=root))
    print("Private traces", out, flush=True)
    report = dict(executable=digest(binary), origin=ORIGIN, cases=[])
    for item in BASKETS:
        for short in (True, False):
            name = f"{item}-" + ("short" if short else "exact")
            with Trace(out / name, seed, binary) as t:
                result = purchase(t, recording, item, short)
            print("PASS", name, result, flush=True)
            report["cases"].append(dict(result, trace=digest(t.directory / "trace.jsonl")))
    check(digest(seed) == ORIGIN, "Source save changed")
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
