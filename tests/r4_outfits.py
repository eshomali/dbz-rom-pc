"""Test exact installed player motions in the guided Legacy I and II campaigns."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay_trace import Trace
from r4_script_variants import prefix
from r4_branches import INVENTORY, ROOT, check, commands, digest, private, run, targets


PLAYERS = (*range(900, 906), *range(912, 919))
SHEETS = (*PLAYERS, 1046, 1053)
STEP = "E2,N5,A2,N133,A2,N5,B2,N5,A2,N5,A2,N131"
GUARD = "r15,N6,R3,N3,R55,N42"
STRIKES = "R8," + "A2,N15," * 12 + "N25"
SKILL = "l2,N3,"
POWER = SKILL * 2 + "B4,N220"
FLURRY = "RA4,R4," * 75 + "N180"


def branch(at, label, buttons):
    return {"at": at, "label": label, "steps": list(commands(buttons))}


def plans(approach):
    first = [
        branch(16640, "mallet", "r180"),
        branch(43831, "swap", "r180"),
        branch(41597, "duel", "N1200"),
    ]
    second = []
    # At the start of each room, before taking Flight. Use the actual
    # pad saves for both additional transformed chamber appearances.
    rests = {918: 125, 917: 3071, 912: 4574, 903: 6604, 901: 8462,
             900: 19468, 915: 32718, 913: 37135, 902: 40482,
             905: 47240, 904: 49864}
    for sheet, tick in rests.items():
        moving = GUARD + "," + STRIKES + ",B5,N70"
        if sheet not in (904, 905, 917):
            moving += ",N1120"
        second.append(branch(tick, f"field_{sheet}", moving))
        if 900 <= sheet <= 905:
            second.append(branch(tick, f"skill_{sheet}", SKILL + "B32,N140"))
        if sheet in (912, 913, 915, 917, 904, 905):
            second.append(branch(tick, f"change_{sheet}", POWER))
    second += [
        branch(8462, "kid_fight", ",".join([STEP, STEP, "N2900"])),
        branch(3509, "scout", FLURRY),
        branch(47240, "beam", SKILL*3 + "B38,N160"),
        branch(49864, "power_again", POWER + ",N800,B6,N215"),
        branch(49864, "base_beam", POWER + "," + SKILL + "B38,N160"),
    ]
    # Pick up the level-up animation on both bodies with the same XP.
    close = "A2,N5,B2,N5,A2,N5,A2,N127,"
    route = approach + ",E2,N5,A2,N133,"
    second += [
        branch(SPLIT, "level_913", route + close + "N15," + "RA4,R4," * 150 + "N180"),
        branch(SPLIT, "level_914", route + POWER + "," + close + FLURRY),
    ]
    # Let actual enemies win. The native KO code drops some transformed
    # forms before selecting the fallen body. Check its actual presentation before the retry prompt.
    for sheet, at, duration in [(918, 670, 5180), (912, 4948, 3100),
                                (903, 6978, 3800), (900, 19842, 5100),
                                (915, 33092, 5800), (913, 37509, 4200),
                                (902, 40856, 5500), (904, 50238, 3400)]:
        second.append(branch(at, f"ko_{sheet}", f"N{duration}"))
    out = {"one": first, "two": second}
    for tag, sheet in (("perfectProof", 914), ("chamberProof", 916)):
        out[tag] = [
            branch(520, f"field_{sheet}", GUARD + "," + STRIKES + "," + SKILL + "B4,N70"),
            branch(520, f"change_{sheet}", "B4,N180"),
            branch(690, f"fight_{sheet}", FLURRY),
        ]
    return {name: sorted(rows, key=lambda b: b["at"]) for name, rows in out.items()}


SPLIT = 24468
REST = "E2,N5,D2,N5,A2,N127"


def battle(trace, expected):
    """Fight the next opponent using only the live controller trace."""
    state = trace.state
    check(state["enemies"] and state["enemies"][0][1] == expected, f"Missing opponent {expected}")
    current = state["current"]
    level = state["party"][current][3]
    for i in range(250):
        if not state["enemies"]:
            break
        x, y, hp, ep = state["player"][:4]
        check(hp > 0, f"KO fighting {expected}")
        ex, ey = state["enemies"][0][2:4]
        dx, dy = ex-x, ey-y
        horizontal = "R" if dx > 0 else "L"
        vertical = "D" if dy > 0 else "U"
        direction = vertical if abs(dy) > max(7, abs(dx)) else horizontal
        if i % 30 == 29:
            buttons = "L20" if dx > 0 else "R20"
        elif abs(dx) > 10 and abs(dy) > 8:
            buttons = vertical + str(min(12, abs(dy)-4))
        elif abs(dx) + abs(dy) < 27:
            buttons = direction + "A2," + direction + "6"
        elif ep >= 5:
            buttons = direction + "B3," + direction + "8"
        else:
            buttons = direction + "8"
        state = trace.play(buttons)
    state = trace.play("N56")
    check(not state["enemies"], f"Still fighting {expected}")
    if state["party"][current][3] > level:
        trace.play("A2,N15," * 12 + "N14")
    trace.play("A2,N150")


def approach(fixture, output, binary):
    """Earn just enough extra XP for both Perfect Cell looks to level up."""
    def go(keys):
        trace.play(",".join(k+"2,N5" for k in keys) + ",N150")

    controls = (fixture/"buttons.txt").read_text(encoding="ascii").strip()
    with Trace(output, fixture/"start.sav", binary) as trace:
        trace.play(prefix(controls, SPLIT))
        trace.play("N2")
        go("EDDDDLA")  # Flight, Party, last (Trunks)
        check(trace.state["current"] == 9 and trace.state["player"][-1] == 7760, "Wrong initial party")
        for foe, advance in ((608, 0), (609, 0), (612, 2), (616, 3), (619, 2), (620, 0), (622, 1)):
            for _ in range(advance):
                trace.play(STEP)
            trace.play(REST + "," + STEP)
            battle(trace, foe)
            if foe == 609:
                check(trace.state["party"][9][-1] == 8404, "Missed two 127 XP awards or 390 team XP")
            if foe == 620:
                battle(trace, 820)
                battle(trace, 1020)
        trace.play(STEP)
        check(trace.state["area"] == [99, 90, 1] and trace.state["player"][-1] == 10640,
              "Wrong route into the Perfect Cell fight")
        go("EUARRA")  # Journal, Sparring, Round 1
        trace.play("R50,N6")
        go("ALRAA")
        check(trace.state["current"] == 9 and trace.state["player"][-2:] == [47, 11140],
              "Missing sparring award")
        return ",".join(trace.buttons[1:])


def record(fixture, output, binary, inventory):
    replay = approach(fixture/"two", output/"earn", binary)
    for name, branches in plans(replay).items():
        run(fixture/name, branches, output/name, binary=binary, each=True, everything=True,
            frames=True, inventory=inventory)


# Form IDs are controller identities, distinct from the era atlas number.
FORMS = {900: 10, 901: 10, 902: 10, 903: 10, 904: 17, 905: 16,
         912: 55, 913: 55, 914: 56, 915: 55, 916: 56, 917: 56, 918: 55,
         1046: 0, 1053: 2}
ACTOR = {1, 2, 5, 8, 10}
TELEGRAPHS = {23, 24, 25}
RESERVED = {
    14: "Guided victory confirms a quest. The level-up scene uses raw 13. Neither requests raw 14.",
    15: "No guided player input, loadout, enemy hold or field scene selects the raw 15 pose.",
    16: "World-map flight only. Guided Flight changes rooms without entering the 3D world.",
    17: "World-map turn only. Guided rooms never use the 3D flight controller.",
    20: "No matching skill. Trunks has 7/4 and then 20. Gohan uses 7/17, later 20/15 and 6. Skill 20 transforms.",
    21: "No bear hug or scripted hold in the guided encounter trees.",
    22: "No stone attack, scripted pose or custom skill requesting raw 22 in these rooms.",
}


def exclusion(sheet, raw):
    """Scope is the installed campaign with standard controls and no mods."""
    if sheet == 1053 and raw in TELEGRAPHS:
        return "Enemy-only attack cue. The mallet is player-only and resolves to 1/2/5/8/10."
    if sheet not in PLAYERS:
        return None
    form = FORMS[sheet]
    if raw == 9 and form in (16, 17, 56):
        return "The powered controller sheet lacks raw 9. ctl_idle tests has_anim before boredom."
    if raw == 11:
        if form in (16, 17, 56):
            return "Already transformed. Skill 20 here reverts with raw 12."
        if sheet in (901, 902, 903):
            return "This outfit ends before mastery grants Gohan the transformation skill."
        if sheet == 918:
            return "Before ii.loss Trunks has only skills 7 and 4."
    if raw == 12 and form in (10, 55):
        return "No lower form. Only the powered outfit starts reversion."
    if raw == 18 and form in (16, 56):
        return "KO removes this form (flag 0x40) before setting raw 18 on the lower form."
    if raw == 19 and sheet not in (900, 904, 905):
        return ("Before mastery Gohan has no beam. Skill 17 uses raw 13." if sheet < 912 else
                "Neither Trunks loadout has a charging beam. Both skills 7 and 4 use raw 4.")
    return RESERVED.get(raw)


def check_selectors():
    """Check the reviewed controller rules behind the exclusions."""
    source = ROOT/"engine/crates/wf-core/src"
    reviewed = {
        "legacy/art.rs": (
            'done(s, "i.bubbles") && !done(s, "i.gregory") => 1053',
            'done(s, "i.ginyu") && !done(s, "i.restore") => 1046',
            'active(s, "ii.second.chamber") || active(s, "ii.mastery") => 902',
            "4..=7 | 15 | 20 | 22 => 5", "8 | 9 | 19 => 8", "10 | 16..=18 => 10"),
        "legacy/journey.rs": (
            ' "ii.loss" => unlock(s, FutureTrunks, key, 56, &[7, 4, 20])',
            "s.set_loadout(id, &[7, skill])", "unlock(s, Gohan, key, 16, &[7, 17, 20, 15])",
            "s.set_loadout(Gohan, &[7, 6, 20, 15])"),
        "eras.rs": ("s.set_loadout(FutureTrunks, &[7, 4])",),
        "legacy/third.rs": ("[(21, 55), (22, 56)]",),
        "legacy/install.rs": ("on_enter: None, on_leave: None,", "foe.ai = combat::ai(goal, stage);"),
        "player.rs": (
            "if pr(w, i).has_anim(w, 9)", "if f.flags & 0x40 != 0 && w.data.form(f.down).is_some()",
            "p(w, i).form = f.down; } p(w, i).ap.raw = 18;", "4 | 7 | 23 => 4,",
            "1 | 2 | 3 | 6 | 11 | 15 | 16 => 19,", "17 => 13,", "if id == 20 { return if f.ss {",
            "set_anim_id(w, i, 24);", "pl.ap.raw = 11;"),
        "fieldworld.rs": ("(17, if f.rev", "(16, if f.rev"),
    }
    for path, terms in reviewed.items():
        code = " ".join((source/path).read_text(encoding="utf8").split())
        check(all(term in code for term in terms), f"Recheck the motion selectors in {path}")
    base = ROOT/"userdata/content/base"
    for form, gfx, flags, down in ((16, 104, 81, 10), (17, 104, 17, 10), (22, 261, 81, 21)):
        f = json.loads(next((base/"forms").glob(f"{form}_*.json")).read_bytes())
        check((f["gfx_id"]-9, f["flags"], f["transform_down"]) == (gfx, flags, down),
              f"Review powered form {form}")
        sprite = json.loads(next((base/"sprites").glob(f"{gfx}_*/sprite.json")).read_bytes())
        check(9 not in {a["raw_index"] for a in sprite["animations"].values()}, "Review powered idle")


def verify(folder, fixture, expected, binary, inventory, names):
    def slot(root):
        path = root/"start.sav"
        return digest(path) if path.is_file() else None

    proof = json.loads((folder/"proof.json").read_bytes())
    check(proof["schema"] == 1 and proof["repeated"] is True and proof["observer"] == digest(binary)
          and proof["inventory"] == digest(inventory), "Unverified observer or stale motion inventory")
    original = json.loads((fixture/"verified.json").read_bytes())
    check(original["verified"] and original["trace"] == digest(fixture/"trace.jsonl")
          and proof["buttons"] == digest(fixture/"buttons.txt") == original["buttons"], "Changed fixture")
    check(proof["slot"] == slot(fixture) == slot(folder) == slot(folder/"repeat"), "Changed initial slot")
    for key, path in (("samples", "pixels.jsonl"), ("plan", "plan.json"), ("results", "results.jsonl")):
        check(proof[key] == digest(folder/path) == digest(folder/"repeat"/path), f"Changed {path}")
    plan = json.loads((folder/"plan.json").read_bytes())
    inputs = list(commands((fixture/"buttons.txt").read_text(encoding="ascii").strip()))
    check(plan["base"] == [list(pair) for pair in inputs] and plan["branches"] == expected
          and plan["frames"] and plan["each"] and plan["targets"] == sorted(map(list, names)), "Wrong plan")
    ends = {"base": (0, sum(n for _, n in inputs))}
    ends.update({b["label"]: (b["at"], b["at"] + sum(n for _, n in b["steps"])) for b in expected})
    results = list(map(json.loads, (folder/"results.jsonl").read_bytes().splitlines()))
    check(len(results) == len(ends) and {r["label"]: r["tick"] for r in results} ==
          {k: stop for k, (_, stop) in ends.items()}, "Incomplete branch replay")
    with (fixture/"trace.jsonl").open("rb") as stream:
        stream.seek(max(0, stream.seek(0, 2)-65536))
        endpoint = json.loads(stream.readlines()[-1])
    check(results[-1]["label"] == "base" and endpoint == results[-1]["end"], "Changed base endpoint")
    for r in results:
        if r["label"] in ("level_913", "level_914"):
            end = r["end"]
            check(end["player"][4] == (55 if r["label"] == "level_913" else 56)
                  and end["player"][-2:] == [48, 11285] and end["last"][1] == "s003", "Wrong XP branch")
    shots = list(map(json.loads, (folder/"pixels.jsonl").read_bytes().splitlines()))
    for r in shots:
        lo, hi = ends[r["label"]]
        check(lo < r["tick"] <= hi, "Action outside branch")
    check(proof["records"] == len(shots) and proof["frames"] == sum(b-a for a, b in ends.values())
          and proof["branches"] == len(expected), "Wrong replay totals")
    return dict(proof, run=folder.name), shots


def role(row):
    sheet, raw, kind, ctl = (row[k] for k in ("sheet", "raw", "kind", "controller"))
    if kind == "enemy":
        check(sheet == 1046 and row["ty"] == 551, "Unexpected outfit enemy")
        return "enemy"
    check(kind == "player" and row["ty"] == FORMS[sheet], "Wrong player form")
    if sheet in PLAYERS:
        check(ctl == raw, "Wrong player action")
    else:
        sources = {1: {1, 5, 6, 7, 11, 12, 13, 14, 21}, 2: {2, 3}, 5: {4, 5, 6, 7, 15, 20, 22},
                   8: {8, 9, 19}, 10: {10, 16, 17, 18}}
        check(ctl in sources.get(raw, set()), "Wrong special body remap")
    return kind


def audit(fixture, output, binary, inventory):
    from r4_opponents import match
    check_selectors()
    data = json.loads(inventory.read_bytes())
    names, outstanding = targets(data, True), targets(data)
    earn = (output/"earn/buttons.txt").read_text(encoding="ascii").strip().split(",")
    source = (fixture/"two/buttons.txt").read_text(encoding="ascii").strip()
    count = len(prefix(source, SPLIT).split(","))
    check(list(commands(",".join(earn[:count]))) == list(commands(prefix(source, SPLIT))),
          "Wrong approach prefix")
    expected = json.loads(json.dumps(plans(",".join(earn[count:]))))
    observed, runs = {}, []
    for key, branches in expected.items():
        proof, draws = verify(output/key, fixture/key, branches, binary, inventory, names)
        runs.append(proof)
        for r in draws:
            sheet, raw = r["sheet"], r["raw"]
            if sheet not in SHEETS or r["kind"] == "actor":
                continue
            check(r["area"][0] == 99 and r["file"], "Unverified guided frame")
            current = role(r)
            quality = match(r, data["sheets"][str(sheet)])
            slot = sheet, raw, current
            if slot not in observed or observed[slot][0] < quality:
                observed[slot] = quality, dict(r, run=key)
    rows = []
    for (sheet, raw), name in sorted(names.items()):
        if sheet not in SHEETS:
            continue
        roles = ["player"] if sheet != 1046 or raw in ACTOR else []
        if sheet == 1046:
            roles.append("enemy")
        reason = exclusion(sheet, raw)
        shots = [observed[sheet, raw, k][1] for k in roles if (sheet, raw, k) in observed]
        check(not reason or not shots, f"Observed an action previously excluded: {sheet}/{raw}")
        for witness in shots:
            root = output/witness["run"]
            path = private(root/witness["file"])
            check(path.is_relative_to(root/"pixels") and digest(path) == digest(root/"repeat"/witness["file"]),
                  "Changed motion witness")
        status = "excluded" if reason else "verified" if len(shots) == len(roles) else "open"
        rows.append(dict(sheet=sheet, raw=raw, action=name, roles=roles, status=status,
                         reason=reason or ("Exact visible action in both runs" if status == "verified"
                                           else "Missing exact visible action"),
                         outstanding=(sheet, raw) in outstanding, shot=shots[0] if shots else None, shots=shots))
    check(len(rows) == 302 and set((r["sheet"], r["raw"], r["kind"]) for item in rows
                                   for r in item["shots"]) == set(observed), "Unexpected scope")
    def counts(items):
        return dict(actions=len(items), **{s: sum(r["status"] == s for r in items)
                                         for s in ("verified", "excluded", "open")})
    summary = dict(**counts(rows), outstanding=counts([r for r in rows if r["outstanding"]]),
                   frames=sum(r["frames"] for r in runs), branches=sum(r["branches"] for r in runs))
    result = dict(schema=1, summary=summary, rows=rows, runs=runs)
    (output/"report.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(summary))
    check(not summary["open"], "Missing selectable player actions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "audit"))
    parser.add_argument("--fixtures", type=Path, default=ROOT/"checks/r4close/resolved")
    parser.add_argument("--root", type=Path, default=ROOT/"checks/r4next/outfits")
    parser.add_argument("--exe", type=Path, default=ROOT/"checks/r4next/actions2.exe")
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    args = parser.parse_args()
    paths = private(args.fixtures), private(args.root), args.exe.resolve(strict=True), private(args.inventory)
    if args.command == "run":
        record(*paths)
    audit(*paths)


if __name__ == "__main__":
    main()
