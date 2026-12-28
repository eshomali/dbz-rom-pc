"""Compare ALFE opening conditions and the Windows roster at each II story window."""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import tempfile

from tools.inventory import legacy2
from tools.inventory.rom import Invalid, read_image, require
from . import balance, optional, r2_variants, second, story_second
from .readiness_cases import register


# Earliest guided milestone to check. Physical reachability needs a separate
# walk test. The original flags use a different namespace from Classic.
AFTER = {
    8: "home", 13: "road", 28: "return", 55: "return", 67: "report", 97: "city", 98: "cargo",
    173: "ship", 184: "south", 205: "south", 211: "track", 217: "track", 230: "track", 250: "trail",
    268: "union", 272: "shell", 288: "imperfect", 310: "absorb17", 317: "broadcast", 323: "wishes",
}
# Use route milestones for the journal links only. A projected milestone
# does not claim the original script ran on the new campaign.
FLAG_LINKS = {
    9: "dream", 11: "home", 12: "road", 60: "dino", 64: "camp", 77: "gero", 85: "nineteen",
    113: "trail", 126: "pod", 129: "union", 136: "imperfect", 138: "imperfect", 140: "blueprints",
    151: "absorb18", 158: "dende", 191: "wishes", 195: "victory",
}
# The trilogy_table pre-handoff segment in wf-core/src/progression/curve.rs.
LEVELS = [5 * n * (n - 1) for n in range(1, 61)]
FIGHTERS = ("Gohan", "Piccolo", "Vegeta", "Future Trunks", "Goku", "Hercule")


def opening(code, point):
    """Recover the edited ground from the call, independently of the label."""
    ops = [i for i, v in enumerate(code) if v == (2, 71)]
    require(len(ops) == 1 and ops[0] >= 4, "missing unique terrain edit")
    args = code[ops[0] - 4:ops[0]]
    require(all(op == 0 for op, _ in args), "computed opening bounds")
    rect = [v for _, v in args]
    x, y = point
    require(rect[0] <= x < rect[2] and rect[1] <= y < rect[3], "display outside opening")
    flags = []
    for i, op in enumerate(code):
        if op == (2, 27):
            require(i and code[i-1][0] == 0, "computed gate flag")
            flags.append(code[i-1][1])
    require(len(flags) <= 1, "multiple opening flags")
    return rect, flags[0] if flags else None


def condition(image, area, local, slot, display):
    header = legacy2.AREAS + 56 * area
    if area == 67:
        optional._ending(image)  # Match both the character check and the ending callback.
        ref, obj, code = optional._single([
            (ref, obj, code) for ref, obj, code in optional._triggers(image, area, 0xC2C3)
            if image.word(ref) and second._level_condition(image, image.pointer(ref)) == (5, 50, None)
        ], "guest")
        return (5, 50, None), code, second._xy(image, obj + 8) + second._xy(image, obj + 12)

    entries = [image.pointer(p) for p in image.indirect(header + 24, image.byte(header + 5), 4)]
    matches = [p for p in entries if image.byte(p + 4) == local]
    if (area, local) == (250, 11):
        require(not matches and slot == 255 and display == 30, "changed alternate sign")
        return None, None, None
    obj = optional._single(matches, "gate handler")
    require(image.pointer(obj + 8) == 0xF9A3, "changed opening handler")
    predicate = image.pointer(obj)
    if (area, local) == (8, 0):
        # Current character, Gohan, equality, return. The visible 1 is not a level test.
        require(list(story_second.instructions_at(image, predicate)) ==
                [(2, 11), (0, 0), (11, None), (17, None)], "changed Gohan identity check")
        value = (0, None, None)
    else:
        value = second._level_condition(image, predicate)
        require(value is not None, "unrecognized opening predicate")
    return value, image.pointer(obj + 12), None


def source_cases(image):
    records = {k: v for (game, k), v in register().items() if game == "legacy2"}
    result = []
    for area in range(327):
        header = legacy2.AREAS + area * 56
        for i, pos in enumerate(image.indirect(header + 32, image.byte(header + 7), 8)):
            key = f"{area:03}.{i:03}"
            require(key in records and area in AFTER, "unregistered II door")
            record = records.pop(key)
            point = second._xy(image, pos)
            local, display, slot = map(image.byte, (pos + 4, pos + 6, pos + 7))
            test, code, trigger = condition(image, area, local, slot, display)
            row = dict(id=key, key=record["Key"], area=area, local=local, point=point, display=display,
                       source_slot=slot, after="ii." + AFTER[area])
            if test is None:
                require(result[-1]["id"] == "250.000" and result[-1]["point"] == point,
                        "alternate sign no longer shares a door")
                row.update(kind="alternate", paired="250.000")
            else:
                who, minimum, clear = test
                rect, opened = opening(list(story_second.instructions_at(image, code)), point)
                require(who == slot and FIGHTERS[slot] == record["Fighter"], "gate character mismatch")
                require((not minimum and not record["Reference level"] and display == 1)
                        or minimum == display and str(display) == record["Reference level"],
                        "source minimum changed")
                row.update(kind="level" if minimum else "identity", fighter=FIGHTERS[slot],
                           minimum=minimum, clear=clear, set=opened, opening=rect, trigger=trigger)
            result.append(row)
    require(not records and len(result) == 22, "incomplete II door register")
    shared = [r["area"] for r in result if r.get("set") == 282]
    require(shared == [272, 288], "shared trophy opening changed")
    return result


def switches(image):
    # These local actions have their own conditions and can reset on retries.
    # Do not equate the ordered successes with ordinary story completion.
    found = {}
    for area, flag in [(47, 165), (48, 166), (40, 182), (38, 183), (39, 184), (156, 204)]:
        matches = []
        for ref, obj, addr in optional._triggers(image, area, 0xC2C3):
            code = list(story_second.instructions_at(image, addr))
            if any(i and x == (2, 27) and code[i-1] == (0, flag) for i, x in enumerate(code)):
                matches.append((ref, obj, code))
        ref, obj, code = optional._single(matches, "local switch")
        before = []
        if area in (40, 38, 39):
            optional._condition(image, image.pointer(ref), 165, 166)
            before = [165, 166]
        if area != 156:
            require(code[:2] == [(0, flag), (2, 20)], "missing switch check")
        else:
            require(image.word(ref) == 0x20000 | flag, "missing local switch check")
        found[flag] = dict(area=area, rect=second._xy(image, obj + 8) + second._xy(image, obj + 12),
                           requires=before, clear=flag)
    for area, flag in [(148, 201), (153, 202), (154, 203)]:
        ref, obj, event = optional._single([v for v in optional._triggers(image, area, 0xD7E1)
                                           if image.word(v[0]) == 0x20000 | flag], "local button")
        require(story_second._arguments(image, event, 5, 27) == [(flag,)], "local door callback")
        found[flag] = dict(area=area, rect=second._xy(image, obj + 8) + second._xy(image, obj + 12),
                           requires=[], clear=flag)
    return found


def zero_binding(area, target):
    if (area, target) == (103, 102):
        return "same as direct exit"
    require((area, target) in r2_variants.CITY, "unverified II zero tag")
    return "after ii.city"


def selectors(image):
    """Resolve zero tags only after checking the surrounding source records."""
    r2_variants.inspect(image)
    zones = {(image.byte(p), image.byte(p + 1)): i for i, p in enumerate(
        image.records(legacy2.AREAS, 327, 56))}
    variants = {31: [-182], 32: [182, -183, -184], 33: [182, 183, -184], 34: [182, 183, 184]}
    result = []
    for area in range(327):
        header = legacy2.AREAS + area * 56
        for pair in image.indirect(header + 16, image.byte(header + 3), 8):
            obj = image.pointer(pair + 4)
            if image.pointer(obj) not in (0xC233, 0xD9C3):
                continue
            target = zones[(image.byte(obj + 17), image.byte(obj + 18))]
            tag = image.word(pair)
            if tag == 0:
                checks = []
            elif tag >> 16 in (1, 2):
                checks = [(tag & 0xffff) * (1 if tag >> 16 == 1 else -1)]
            else:
                require(area in (28, 35, 36, 37) and target in variants, "unknown route predicate")
                checks = variants[target]
                optional._condition(image, image.pointer(pair), *checks)
            result.append(dict(area=area, to=target, zero_tag=tag == 0, set=[f for f in checks if f > 0],
                               clear=[-f for f in checks if f < 0],
                               adaptation=zero_binding(area, target) if not tag else None))
    require(len(result) == 69 and sum(r["zero_tag"] for r in result) == 8, "missing II conditional exits")
    return result


def state_before(row, flag):
    milestone = FLAG_LINKS[flag]
    return row["Objective"] == "ii." + milestone


def window(case, rows):
    """First possible roster and XP dates, without assuming access to a map."""
    after = case["after"]
    if case["kind"] == "alternate":
        return dict(status="same threshold", paired=case["paired"])
    if case["fighter"] == "Hercule":
        return dict(status="guest circuit", after=after, initial=40, drills=5, gain=2,
                    requires=[302, 303, 305, 306], receipt=196)
    start = next((i+1 for i, row in enumerate(rows) if row["Objective"] == after), None)
    if start is None:
        require(after == "ii.ship", "missing story milestone")
        return dict(status="deferred to postgame", after=after)
    end = len(rows)
    if case.get("clear") in FLAG_LINKS:
        end = next(i+1 for i, row in enumerate(rows) if state_before(row, case["clear"]))
    if case["area"] == 272:
        end = next(i+1 for i, row in enumerate(rows) if state_before(row, 136))
    who = case["fighter"]
    xp_goal = LEVELS[(case["minimum"] or 1) - 1]
    choices = []
    for row in rows[start:end]:
        party = row["Available"].split(",")
        if who not in party and not (who == "Future Trunks" and "Trunks" in party):
            continue
        xp = row[who + " XP before"]
        require(type(xp) is int and xp >= 0, "missing leader XP")
        choices.append(dict(step=row["Step"], objective=row["Objective"], xp=xp,
                            level=bisect_right(LEVELS, xp), shortfall=max(0, xp_goal - xp)))
    first = choices[0] if choices else None
    ready = next((v for v in choices if not v["shortfall"]), None)
    if ready:
        status = "earned"
    elif case["area"] == 272:
        status = "shared opening available in 288"
    elif not choices:
        status = "leader unavailable"
    else:
        status = "practice needed"
    return dict(status=status, first=first, qualified=ready, xp_goal=xp_goal,
                steps_to_qualify=ready["step"] - first["step"] if ready else None)


def audit(image, lines):
    rows = source_cases(image)
    travel = selectors(image)
    local = switches(image)
    log = balance.measurements(lines)["progress"]
    for route in ("Full", "Main"):
        visits = [r for r in log if r["Route"] == route and r["Objective"].startswith("ii.")]
        for row in rows:
            row[route] = window(row, visits)
    return dict(gates=rows, switches=local, selectors=travel, projected_flags=FLAG_LINKS,
                scope="Source checks and measured XP windows. First eligible objective assumes map access. "
                      "Actual approach, trigger, escapability and new campaign gates need separate play tests.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    try:
        game, _, image = read_image(args.image)
        require(game == "legacy2", "expected Legacy II")
        report = audit(image, args.log.read_text(encoding="utf-8-sig").splitlines())
        (balance.ROOT / "checks").mkdir(exist_ok=True)
        dest = Path(tempfile.mkdtemp(prefix="r2-levels-", dir=balance.ROOT / "checks")) / "levels.json"
        dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    except (Invalid, OSError, ValueError, TypeError, KeyError, StopIteration) as exc:
        parser.error(str(exc) if isinstance(exc, Invalid) else "unreadable source, measurements or output")
    print(f"Checked 22 II signs, 69 selectors, 9 switches and two routes. Open checks/{dest.parent.name}/levels.json")


if __name__ == "__main__":
    main()
