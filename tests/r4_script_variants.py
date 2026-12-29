"""Replay the extra R4 button branches from two privately verified earned saves."""

import argparse
import json
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r4_replay import capture, check, commands, digest, private, test_binary


def prefix(source, end):
    """Cut a controller stream without adding an edge on the last frame."""
    result = []
    for token in source.split(","):
        _, count = next(commands(token))
        if count >= end:
            result.append(token.rstrip("0123456789") + str(end))
            return ",".join(result)
        end -= count
        result.append(token)
    raise ValueError("Missing scripted fusion challenge")


def retry(controls):
    # At the first s469 challenge repeat A, letting both wrong dances run and
    # split again. Enter the correct sixth sequence, then finish the scene.
    return (prefix(controls, 108007) + "," + "A,N3," * 897 +
            "A,N191,U,N,B,N,L,N,D,N,D,N64" + ",A,N3" * 525)


def travel():
    # Switch to Gohan on the 20-1 pad and fly to the Lookout. Walk to its
    # travel pad via the left corridor of 6-2 and select the Earth return.
    return ("N115,A3,N40,D3,N12,A3,N80,R3,N20,A3,N62,LD3,L46,U5,N3,A2,N60," +
            "A,N4," * 27 + "RUB20,N160,U140,L9,U55,N153,U18,L19,U5,L14,U5,L9,U5,L5,"
            "U5,L4,U5,L5,U10,L4,U15,L9,U5,L5,U3,N30,U36,N90,R26,D5,U2,N3,A2,N210,A3,N350")


def run(report, output, binary):
    report, output = private(report), private(output)
    ledger = json.loads(report.read_bytes())
    check(ledger["schema"] == 1 and not ledger["pending"], "Use a complete earned wall report")
    by_name = {data["directory"]: data for data in ledger["runs"].values()}
    output.mkdir(parents=True)
    for name, branch in (("run017", "retry"), ("run020", "travel")):
        src = report.parent / name
        record = by_name[name]
        check(digest(src/"start.sav") == record["start"] and digest(src/"buttons.txt") == record["buttons"],
              "Mismatched earned slot or button stream")
        buttons = output / (branch + ".txt")
        text = retry((src/"buttons.txt").read_text(encoding="ascii").strip()) if branch == "retry" else travel()
        buttons.write_text(text, encoding="ascii")
        dest = output / branch
        capture(binary, dest, buttons, src/"start.sav")
        rows = [json.loads(line.partition("R4 script ")[2]) for line in
                (dest/"stderr.log").read_text(errors="replace").splitlines() if "R4 script " in line]
        check(rows and all(r["probe"] is False for r in rows), "Missing controller dispatches")
        with (dest/"trace.jsonl").open("rb") as f:
            f.seek(max(0, (dest/"trace.jsonl").stat().st_size - 65536))
            last = json.loads(f.readlines()[-1])
        check(not last["running"] and not last["menu"] and not last["busy"], "Story did not resume")
        if branch == "retry":
            results = [r["gfx"] for r in rows if r["event"] == 502 and r["op"] == 78 and r["target"] >= 0]
            check(results == [127, 127, 127, 127, 128, 126] and last["area"][:2] == [20, 5]
                  and 136 in last["story_flags"], "Failed dance did not recover")
        else:
            check(any(r["event"] == 512 and r["leader"] == 1 and r["gfx"] == 115 for r in rows)
                  and last["area"][:2] == [6, 14] and last["current"] == 1, "Missing companion on return")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--earned", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    run(args.earned, args.out, (args.exe or test_binary()).resolve(strict=True))
