"""Verify additional III roster tracks by branching from earned controller histories."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

if __package__:
    from .r4_branches import INVENTORY, ROOT, check, commands, digest, private, run
    from .r4_matches import knockdowns
else:
    from r4_branches import INVENTORY, ROOT, check, commands, digest, private, run
    from r4_matches import knockdowns

SOURCE = ROOT / "checks/r4close/stable"
OUTPUT = ROOT / "checks/r4finish/roster"
REVIEW = ROOT / "checks/r4next/review/motions.json"
BINARY = ROOT / "checks/r4next/actions5.exe"
BASE = ROOT / "userdata/content/base"
REQUIRED = {
    (93, 18), (102, 15), (102, 17), (103, 17), (105, 16), (110, 16),
    (111, 13), (111, 16), (112, 15), (115, 13), (115, 15), (115, 16),
    (120, 18), (261, 16), (271, 17), (274, 13), (274, 15), (275, 18),
}


def splice(text, start, end):
    """Controller packets covering [start, end), including partial packets."""
    pos = 0
    for mask, length in commands(text.strip()):
        ticks = min(pos + length, end) - max(pos, start)
        if ticks > 0:
            yield mask, ticks
        pos += length
        if pos >= end:
            return
    raise ValueError("Earned input ends before splice")


def plans(source, routes):
    def buttons(n, a, b):
        return list(splice((source/f"run{n:03}"/"buttons.txt").read_text("ascii"), a, b))

    def act(at, label, seq):
        return dict(at=at, label=label, steps=list(commands(seq)) if isinstance(seq, str) else seq)

    power = "l2,N3,B3,N220,"
    jump = "N5," + power + "A3,N180"
    # During the first costume outing leave before the later forced change.
    yield "run000", 0, [act(49473, "saiyaman", "N8,U30,L117,A3,N175,UL190")]
    yield "run001", 1, [act(65, "bank", "N4,R102,D50,A3,N185,UL170")]
    yield "gohanjump", 1, [act(9904, "go", "N4," + power + "D2,N2,A3,N245")]
    yield "run008", 8, [act(32121, "goten",
        list(commands("N4," + power + "U15")) + buttons(8, 32121, 32250)
        + list(commands("UA2,U4," * 32 + "N120")))]
    yield "run013", 13, [
        act(156713, "vegeta", "N4," + power + "A2,N4," * 50 + "N200"),
        act(305457, "gogeta", "N20200"),
    ]
    # SS3 halo Goku carries the transformation through s059 and the return
    # to the field. Walk south to the s067 trigger while it is still active.
    yield "kai", 13, [act(308289, "kai", "N5," + power * 2 + "U142," + "A1,N3," * 1800 +
                          "D87," + "A1,N3," * 250 + "N10")]
    yield "run014", 14, [act(9937, "gotenks", "N4,B3,N222,l2,N3,B4,N3100")]
    yield "run017", 17, [act(122217, "ss3", "N4," + power * 2 + "L32," + "DLA1,DL3," * 72 + "N145")]
    yield "run018", 18, [act(2569, "vegeta", "N4," + power + "R69,D40,A3,N185,UL170")]
    yield "run019", 19, [act(12276, "vegito", "U48,N7600")]
    yield "run031", 31, [act(401, "jump", jump)]
    # Choose Trunks at the save point, then take the same route to the ledge.
    yield "swap", 31, [act(65, "trunks",
        list(commands("N4,A3,N40,D3,N12,A3,N80,R3,N20,A3,N81"))
        + buttons(31, 65, 401) + list(commands(jump)))]

    # These long flight and walking sequences are private controller recordings.
    # Only use their button suffix. No state from the recording enters the run.
    for i, at in ((12, 16641), (18, 2569), (19, 90)):
        text = private(routes/f"ledB{i}"/"buttons.txt").read_text("ascii").strip()
        length = sum(ticks for _, ticks in commands(text))
        yield f"ledge{i}", i, [act(at, "ledge", list(splice(text, at, length)))]


def flight_checks(base=BASE, core=ROOT/"engine/crates/wf-core/src"):
    """Fail closed if the mounted scripts change the bounds of our flight analysis."""
    player = (core/"player.rs").read_text("utf8")
    flight = (core/"fieldworld.rs").read_text("utf8")
    table = re.search(r"pub const ANIM_RAW:[^=]+=\s*\[([^\]]+)\]", player)
    check(table and 17 not in [int(i) for i in re.findall(r"\d+", table.group(1))]
          and "(17, if f.rev" in flight, "Check raw 17 selectors again")
    forms = {f["index"]: f for f in
             (json.loads(p.read_bytes()) for p in (base/"forms").glob("[0-9]*.json"))}
    for index, down in ((18, 15), (29, 27)):
        check(forms[index]["flags"] & 1 and forms[index]["transform_down"] == down,
              "Changed powered form")
    code = {p.stem: p.read_text("utf8") for p in (base/"scripts").glob("*/*.rhai")}
    entries = {k for k, text in code.items() if re.search(r"\bwarp(?:_fade)?\(\s*0,\s*50,", text)}
    check(entries == {"s134", "s218", "s463", "s479", "s515", "inline_0x08079190"},
          "Revisit all world-map entrances")
    for name in ("s134", "s515"):
        body = code[name]
        check("is_super_saiyan() != 0 && (not_flag(73) != 0 || get_flag(75) != 0)" in body
              and body.index("play_anim(0, 24)") < body.index("warp_fade(0, 50,"),
              "Changed flight reversion")
    for key, required in {
        "s341": ["set_form(30)", "clear_char_flag2(1)", "set_flag(73)"],
        "s344": ["set_flag(75)", "set_form(27)"],
        "s218": ["set_form(36)", "set_character(5)"],
        "s463": ["set_form(3)", "play_anim(0, 24)"],
        "s478": ["set_character(0)", "jump: 456"],
        "s456": ["jump: 479"],
        "inline_0x080732EE": ["get_flag(128) != 0 && not_flag(129) != 0", "warp_fade(6, 5,"],
        "s223": ["set_character(3)", "set_char_flag2(2)", "clear_char_flag2(1)", "set_flag(128)"],
        "s221": ["set_flag(129)"],
    }.items():
        check(all(token in code[key] for token in required), f"Recheck {key}")
    return {
        (105, 17): "Banking needs 0-50. s134/s515 revert 18 to 15. The 73..75 exception "
                   "belongs to Vegeta 30. Other entrances select Goku, the children or Gotenks.",
        (274, 17): "Banking needs 0-50. s515 reverts 29 to 27. s344 sets 75 before 27 "
                   "exists. The 6-5 shortcut is in the children's 128-before-129 chapter.",
    }


def verify_run(path, fixture, branches, binary):
    proof = json.loads((path/"proof.json").read_bytes())
    check(proof["repeated"] is True and proof["observer"] == digest(binary)
          and proof["inventory"] == digest(INVENTORY), "Wrong or unverified observer")
    check(proof["buttons"] == digest(fixture/"buttons.txt") and
          proof["slot"] == digest(fixture/"start.sav") == digest(path/"start.sav"),
          "Wrong controller source or starting slot")
    for field, name in (("samples", "pixels.jsonl"), ("plan", "plan.json"), ("results", "results.jsonl")):
        check(digest(path/name) == digest(path/"repeat"/name) == proof[field], "Unrepeated run")
    plan = json.loads((path/"plan.json").read_bytes())
    check(plan["branches"] == json.loads(json.dumps(branches)) and
          plan["base"] == list(map(list, splice((fixture/"buttons.txt").read_text("ascii"),
                                               0, branches[-1]["at"]))), "Unexpected controller plan")
    return list(map(json.loads, (path/"pixels.jsonl").read_bytes().splitlines()))


def accepts(row, sheet):
    directions = ("down", "up", "left", "right")
    return (0 <= row["dir"] < 4 and row["kind"] == "player" and row["ty"] in sheet["forms"] and
            row["raw"] == row["controller"] and row["pixels"] > 0 and row["file"] and
            any(a["raw_index"] == row["raw"] and any(
                s["frame"] == row["frame"] and s["flip"] == row["flip"]
                for s in a["directions"].get(directions[row["dir"]], []))
                for a in sheet["animations"].values()))


def report(source, output, binary, review, routes):
    pending = {(r["sheet"], r["raw"]): r["reason"] for r in json.loads(review.read_bytes())["rows"]
               if r["status"] == "open" and r["group"] == "Roster"}
    # The corrected baseline reopens six reactions covered by battle tests.
    for _, _, _, pair in knockdowns():
        pending.pop(pair, None)
    check(len(pending) == 41, "Use original R4 roster review")
    excluded = flight_checks()
    sheets = json.loads(INVENTORY.read_bytes())["sheets"]
    runs, seen = [], {}
    for name, i, branches in plans(source, routes):
        path = output/name
        for row in verify_run(path, source/f"run{i:03}", branches, binary):
            key = row["sheet"], row["raw"]
            if key not in pending or not accepts(row, sheets[str(key[0])]):
                continue
            check(key not in excluded, "Counterexample to flight exclusion")
            file = row["file"]
            check(digest(private(path/file)) == digest(private(path/"repeat"/file)), "Image changed")
            seen.setdefault(key, f"{name} {row['label']} tick {row['tick']}, form {row['ty']}, "
                                  f"{row['pixels']} changed pixels in {row['area'][0]}-{row['area'][1]}.")
        runs.append(path.relative_to(ROOT).as_posix())
    check(REQUIRED <= seen.keys(), f"Missing earned campaign poses {sorted(REQUIRED - seen.keys())}")
    rows = [dict(sheet=k[0], raw=k[1],
                 status="visible" if k in seen else "excluded" if k in excluded else "open",
                 reason=seen.get(k, excluded.get(k, reason))) for k, reason in sorted(pending.items())]
    return dict(rows=rows, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=BINARY)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--routes", type=Path, default=OUTPUT)
    parser.add_argument("--review", type=Path, default=REVIEW)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    source, output = private(args.source), private(args.out)
    routes = private(args.routes)
    if args.replay:
        for name, index, branches in plans(source, routes):
            run(source/f"run{index:03}", branches, output/name,
                binary=args.exe, stop=branches[-1]["at"])
    data = report(source, output, args.exe, private(args.review), routes)
    (output/"report.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    print(Counter(r["status"] for r in data["rows"]))


if __name__ == "__main__":
    main()
