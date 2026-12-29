"""Control-only Legacy II stat capsules, on-foot enemy drops, persistence and replay."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from campaign import CONTINUE, ROOT, SAVE, check
from earth import walk
from journal import keys
from legacy_one import play, read
from r4_replay import private
from r5_fields import EXTRAS, cross, fight, go, save
from r5_patrols import SLOT
from replay_trace import Trace, test_binary

IDS = (*range(244, 272), 1190, 190)
ITEMS = (9, 3, 2, 5, 9, 3, 9, 10, 4, 7, 3, 4, 6, 5, 8, 2, 5, 8, 2, 9, 3, 2, 6, 8, 6, 2, 3, 10, 7, 4)
TEAM = (0, 1, 10, 4, 9)
FIELDS = ("str_", "pow", "end", "points")


def seed(folder, slot):
    target = folder / SLOT
    target.parent.mkdir(parents=True)
    target.write_bytes(slot.read_bytes())
    return target


def stats(doc):
    return [[c["rec"][key] for key in FIELDS] for c in doc["story"]["chars"]]


def expected(doc, claims):
    target = stats(doc)
    for index, actor in claims:
        stat, tier = divmod(ITEMS[index] - 2, 3)
        amount = (1, 3, 5)[tier]
        earned = 0 if IDS[index] == 190 else min(amount, max(0, 100 - target[actor][stat]))
        target[actor][stat] += earned
        target[actor][3] += amount - earned
    return target


def deny(index):
    return keys("EUAL" + "D"*index + "AB")


def reach_guard(t, post, locked=True):
    t.play("N185," + deny(29) + "N15" if locked else "N185")
    if post:
        t.play(keys("EDDD" + "L"*11 + "A") + "N175")
    check(t.state["area"] == [99, 92, 1], "Snow Pass")
    for x, y, dest in EXTRAS["capsule"][2]:
        cross(t, x, y, dest, quiet=True)
    go(t, 144, 184)


def guard(folder, source, post, exe, release):
    # The 322 enemy must actually fall. The slot is written at a pad
    # before picking up anything. No quest, roster, or flag manipulation.
    room = "i.area.00" if post else "ii.area.320"
    old = read(source, room)
    events = set(old["progress"]["events"])
    check(old["progress"]["quests"].get("ii.cooler") == "complete"
          and not {"ii.patrol.322.0", "ii.field.322"} & events, "Use the earned pre-guard save after Cooler")
    check("optional.4" not in old["progress"]["rewards"] and old["story"]["current"] == 0, "Expected Goku and unread book")
    plan = folder / "guard"
    with Trace(plan, source, exe) as t:
        reach_guard(t, post)
        check(t.state["enemies"] and t.state["enemies"][0][1] == 4500 + 322*16, "Missing first guard")
        fight(t)
        save(t)
    saved = read(plan / SLOT, room)
    check(set(saved["progress"]["events"]) - events == {"ii.patrol.322.0"}, "Guard receipt")
    check(saved["progress"]["rewards"] == old["progress"]["rewards"], "Guard paid before pickup")
    if release:
        slot = seed(folder / "profile", source)
        play(folder / "profile", "live-guard", CONTINUE, ",".join(t.buttons), 100)
        check(read(slot, room) == saved, "Release and observer differ at the guard")
    return plan / SLOT


def complete(folder, source, post, exe, release):
    room = "i.area.00" if post else "ii.area.320"
    start = read(source, room)
    plan = folder / "plan"
    seed(plan, source)
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env["WF_R7_COLLECT"] = str(plan)
    with (folder / "collect.log").open("wb") as log:
        subprocess.run([exe, "--exact", "legacy_test::collect::capsules", "--ignored",
                        "--nocapture", "--test-threads=1"], env=env, cwd=ROOT, check=True,
                       stdout=log, stderr=subprocess.STDOUT, timeout=180)
    controls = (plan / "collect.txt").read_text("ascii")
    if release:
        slot = folder / "profile" / SLOT
        play(folder / "profile", "live", CONTINUE, controls, 100)
    else:
        slot = folder / "replay" / SLOT
        with Trace(folder / "replay", source, exe) as t:
            t.play(controls)
    saved = read(slot, room)
    delta = set(saved["progress"]["rewards"]) - set(start["progress"]["rewards"])
    check(delta == {f"optional.{i}" for i in IDS[:-1]}, "Wrong stat receipts")
    check(set(saved["progress"]["events"]) - set(start["progress"]["events"]) == {"ii.field.322"},
          "Guard drop did not preserve its original receipt")
    check(stats(saved) == expected(start, ((i, TEAM[i % 5]) for i in range(30))), "Wrong stat gains")
    check(start["progress"]["quests"] == saved["progress"]["quests"], "Changed story")
    for k in ("supplies", "equipment", "zenie", "current"):
        check(saved["story"][k] == start["story"][k], f"Changed {k}")
    # Cold Continue, every pickup should be disabled. Also claim the book
    # once, revisit it and confirm its separate memory receipt.
    book = keys("EUARRRRA") + "N155," + ("" if post else "R45,N8,") + keys("AA") + "N170,"
    again = "N185," + "".join(deny(i) for i in range(30)) + book + keys("EUARRRRAB") + SAVE + ",N170"
    if release:
        play(folder / "profile", "live-again", CONTINUE, again, 100)
    else:
        with Trace(folder / "again", slot, exe) as t:
            t.play(again)
        slot = folder / "again" / SLOT
    after = read(slot, room)
    check(stats(after) == stats(saved) and after["story"]["play_frames"] > saved["story"]["play_frames"],
          "Duplicate stat item or cold reload failed")
    check(set(after["progress"]["rewards"]) == set(saved["progress"]["rewards"]) | {"optional.4"},
          "Book receipt missing or incorrect")
    print("PASS", "postgame reverse" if post else "II forward", "30 claims, 4 cancels, cold repeat and book", flush=True)
    return slot


def replacement(folder, source, post, exe):
    room = "i.area.00" if post else "ii.area.320"
    old = read(source, room)
    check({"ii.patrol.322.0", "ii.field.322"} <= set(old["progress"]["events"])
          and "optional.190" not in old["progress"]["rewards"], "Expected an earned 322 receipt")
    with Trace(folder, source, exe) as t:
        reach_guard(t, post)
        check(t.state["enemies"] and t.state["enemies"][0][1] == 4500 + 322*16 + 1, "Missing replacement")
        fight(t)
        go(t, 144, 184)
        t.play("N8,A2,N25,A2,N25")
        save(t)
    after = read(folder / SLOT, room)
    check(after["story"]["play_frames"] > old["story"]["play_frames"] and stats(after) == stats(old),
          "Replacement changed stats or did not save")
    for k in ("events", "rewards"):
        check(after["progress"][k] == old["progress"][k], f"Replacement changed {k}")
    print("PASS", folder.name, "shared receipt and replacement without extra payout", flush=True)


def direct(folder, source, post, exe, release):
    room = "i.area.00" if post else "ii.area.320"
    with Trace(folder / "onfoot", source, exe) as t:
        reach_guard(t, post, locked=False)
        check(not t.state["enemies"], "Guard returned before the pickup")
        t.play("N8,A2,N25,A2,N25")
        save(t)
    original = read(source, room)
    slot = folder / "onfoot" / SLOT
    loaded = read(slot, room)
    check("ii.field.322" in loaded["progress"]["events"] and stats(loaded) == expected(original, [(29, 0)]),
          "Area 322 paid incorrectly on foot")
    if release:
        live = seed(folder / "field-profile", source)
        play(folder / "field-profile", "live-onfoot", CONTINUE, ",".join(t.buttons), 100)
        check(read(live, room) == loaded, "Release differs at the dropped capsule")
    with Trace(folder / "direct-again", slot, exe) as t:
        t.play("N185," + deny(29) + SAVE + ",N175")
    after = read(folder / "direct-again" / SLOT, room)
    check(stats(after) == stats(loaded) and after["story"]["play_frames"] > loaded["story"]["play_frames"],
          "Guard field and Journal claims did not share a receipt")
    print("PASS direct guard and cold repeat", flush=True)
    return slot


def fields(folder, source, exe, release):
    # Revisit choices are zero based. Lower-case l holds the quiet walk
    # button while following a path. The shoulder chord uses the capsule.
    # Paths are normal (x, y, arrival) controls, including the lab
    # switch and the long way round onto the right banks of 202 and 235.
    lobby = [(240, 92, 249), (8, 112, 255), (88, 152, 256)]
    hill = [(144, 348, 280), (348, 124, 285), (276, 160, 286), (260, 148, 287), (96, 88, 299)]
    north = [(292, 572, 317), (540, 352, 314), (372, 332, 313), (124, 300, 312), (404, 292, 306)]
    camp = [(0, 480, 217), (0, 352, 219), (0, 280, 220)]
    east = [(224, 152, 120), (120, 388, 110)]
    ice = [(0, 168, 333), (0, 120, 336)]
    cases = [
        (64, lobby + [(68, 488, 256), (56, 488, 265)], [(244, 120, 104), (245, 104, 136)]),
        (50, [(400, 552, 155), (352, 236, 160)], [(246, 216, 480)]),
        (47, east + [(0, 288, 118)], [(247, 104, 88)]),
        (64, [(0, 596, 171), (160, 720, 181), (160, 184, 181), (144, 72, 182)], [(248, 56, 208), (249, 192, 216)]),
        (73, [(0, 168, 333), (128, 252, 334)], [(250, 384, 656)]),
        (47, east + [(240, 480, 119)], [(253, 80, 96), (251, 128, 96), (252, 144, 96)]),
        (69, hill, [(254, 120, 112)]),
        (72, north + [(128, 4, 308), (176, 328, 308), (168, 4, 309), (0, 124, 310), (208, 4, 311)],
         [(255, 128, 176)]),
        (72, [], [(256, 160, 440)]),
        (69, hill + [(536, 284, 300), (176, 4, 301), (252, 4, 303), (236, 112, 304)], [(258, 64, 264)]),
        (69, hill + [(536, 284, 300), (176, 4, 301), (252, 4, 303), (236, 112, 304), (200, 332, 305)],
         [(257, 408, 312)]),
        (64, [(0, 596, 171), (416, 264, 185)], [(259, 192, 104)]),
        (64, lobby + [(56, 196, 260), (144, 152, 261), (224, 72, 262), (96, 68, 263), (144, 72, 266)],
         [(260, 52, 72)]),
        (58, [(492, 160, 204), (400, 96, 201), (388, 492, 203), (604, 620, 205)], [(261, 1240, 128)]),
        (97, [(276, 4, 223)], [(262, 352, 192)]),
        (97, camp + [(304, 320, 220), (152, 4, 221), (368, 216, 222)], [(263, 136, 280)]),
        (73, ice + [(144, 4, 338), (24, 528, 341), (240, 96, 342), (232, 316, 338)], [(264, 288, 56)]),
        (59, [(112, 492, 209), (0, 400, 207), (72, 4, 206)], [(265, 624, 756)]),
        (73, ice + [(152, 324, 337)], [(266, 136, 472)]),
        (47, east + [(344, 1004, 115), (0, 428, 116), (72, 24, 125)], [(267, 527, 223)]),
        (87, [(256, 316, 402), (304, 364, 403)], [(268, 424, 136)]),
        (97, camp, [(269, 136, 680)]),
        (98, [(712, 4, 328), (0, 116, 329)], [(270, 200, 232)]),
        (84, [(408, 308, 376), (284, 500, 373), (176, 4, 374), (156, 4, 391), (232, 136, 392),
              (224, 64, 393), (192, 4, 394)], [(271, 200, 112)]),
        (67, [], [(1190, 200, 264)]),
        (47, [(224, 152, 120), (160, 148, 123)], [(4, 168, 232)]),
    ]
    original = read(source, "i.area.00")
    check("ii.field.322" in original["progress"]["events"], "Collect the guard drop first")
    paid = []
    with Trace(folder / "fields", source, exe) as t:
        t.play("N185")
        for pad, path, stops in cases:
            choice = "R"*pad if pad < 52 else "L"*(102-pad)
            t.play(keys("EDDD" + choice + "A") + "N175")
            check(t.state["area"] == [99, pad + 1, 1], f"Missed Revisit {pad}")
            for x, y, destination in path:
                walk(t, x, y, tolerance=3, live=True, quiet=True)
                t.play("N5,Ar2,N175")
                check(t.state["area"] == [99, destination, 1], (x, y, destination, t.state["area"]))
            for flag, x, y in stops:
                walk(t, x, y, tolerance=5, live=True, quiet=True)
                if flag == 4:
                    t.play("N10,lB2,N5,B2,N12,lB2,N5,A2,N25")
                else:
                    t.play("N10,lr2,N25")
                paid.append(flag)
        t.play(keys("EDDDA") + "N175")
        save(t)
    slot = folder / "fields" / SLOT
    completed = read(slot, "i.area.00")
    check(sorted(paid) == [4, *IDS[:-1]], "Incomplete field route")
    check(set(completed["progress"]["rewards"]) - set(original["progress"]["rewards"]) ==
          {f"optional.{i}" for i in paid}, "Wrong physical pickup receipts")
    check(stats(completed) == expected(original, ((IDS.index(i), 0) for i in paid if i != 4)),
          "Wrong on-foot payouts")
    if release:
        live = folder / "field-profile" / SLOT
        play(folder / "field-profile", "live-fields", CONTINUE, ",".join(t.buttons), 100)
        check(read(live, "i.area.00") == completed, "Release differs on foot")
    again = "N185," + "".join(deny(i) for i in range(30)) + keys("EUARRRRAB") + SAVE + ",N170"
    if release:
        play(folder / "field-profile", "live-field-deny", CONTINUE, again, 100)
        after = read(live, "i.area.00")
    else:
        with Trace(folder / "field-deny", slot, exe) as t:
            t.play(again)
        after = read(folder / "field-deny" / SLOT, "i.area.00")
    check(after["story"]["play_frames"] > completed["story"]["play_frames"]
          and stats(after) == stats(completed) and after["progress"] == completed["progress"],
          "Field and Journal receipts differ after Continue")
    print("PASS all 30 stat capsules and school book on foot, cold repeat", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snow", type=Path, help="earned R5 Snow Pass fixture before first guard")
    parser.add_argument("return_slot", type=Path, help="earned R6/R7 return.sav after credits")
    parser.add_argument("--prior-guard", type=Path, help="R5 Snow Pass proof slot already carrying ii.field.322")
    parser.add_argument("--exe", type=Path, help="Windows test executable")
    parser.add_argument("--release", action="store_true", help="also replay generated controls on the installed build")
    args = parser.parse_args()
    binary = (args.exe or test_binary()).resolve(strict=True)
    os.environ["WF_MUSEUM"] = "1"
    for key in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_LEGACY_TEST_CONTENT"):
        os.environ.pop(key, None)
    checks = ROOT / "checks/r7"
    checks.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="collect-", dir=checks))
    print(out, flush=True)
    if args.prior_guard:
        source = private(args.prior_guard)
        old = source.read_bytes()
        replacement(out / "old-guard", source, False, binary)
        check(source.read_bytes() == old, "Changed old R5 slot")
    for post, state in enumerate([args.snow, args.return_slot]):
        source = private(state)
        old = source.read_bytes()
        folder = out / ("post" if post else "snow")
        earned = guard(folder, source, post, binary, args.release)
        claimed = complete(folder, earned, post, binary, args.release)
        replacement(folder / "journal-guard", claimed, post, binary)
        direct_slot = direct(folder, earned, post, binary, args.release)
        if post:
            fields(folder, direct_slot, binary, args.release)
        check(source.read_bytes() == old, "Changed original slot")


if __name__ == "__main__":
    main()
