"""Earn two pad saves, reload both, and reach the two remaining Future Trunks looks."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import capture, check, private, test_binary
from r4_script_variants import prefix


def run(fixture, out, binary):
    fixture, out = private(fixture), private(out)
    out.mkdir(parents=True)
    source = (fixture/"second.txt").read_text(encoding="ascii").strip()
    slot = fixture/"saves/legacy-one/slot1.sav"
    # Continue, close the pad, select Super Saiyan with two L taps and B,
    # then move into contact and attack. No direct form or story writes.
    battle = out/"controls.txt"
    battle.write_text("N159,E2,N5,A2,N131,l2,N3,l2,N3,B4,N220,A2,N5,B2,N5,A2,N5,A2,N127,"
                      "R10,RA4,R4,RA4,R4,RA4,N25", encoding="ascii")
    for key, stop, room, body in (("chamber", 32718, 83, 915), ("perfect", 37135, 90, 913)):
        save = out/(key+".txt")
        save.write_text(prefix(source, stop)+",A3,N40,A3,N80,A2,N90", encoding="ascii")
        pad = out/"saves"/key
        proof = capture(binary, pad, save, slot)
        check(proof["slot"] and proof["area"] == [99, room, 1], "Did not reach the expected pad")
        start = pad/"saves/legacy-one/slot1.sav"
        first, second = out/"baseline"/key, out/"verified"/key
        capture(binary, first, battle, start)
        capture(binary, second, battle, start, compare=first)
        def screens(folder):
            return {f.name: f.read_bytes() for f in (folder/"pixels").glob("*.png")}
        check(screens(first) == screens(second), "Repeat changed the framebuffer")
        shots = [json.loads(line) for line in (second/"pixels.jsonl").read_bytes().splitlines()]
        players = [s for s in shots if s["kind"] == "player" and s["area"] == [99, room, 1]]
        check(players and players[0]["sheet"] == body
              and any(s["sheet"] == body+1 and s["tick"] >= 690 for s in players),
              "No transformed body after the pad reload")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="Extended guided run with second.txt and the I handoff")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    run(args.fixture, args.out, (args.exe or test_binary()).resolve(strict=True))
