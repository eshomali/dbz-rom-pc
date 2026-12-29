"""R8 controller replays from fresh Legacy I and earned native saves."""
import argparse
from collections import Counter
from itertools import chain, groupby, islice, repeat
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from campaign import ROOT, SAVE, check
from legacy_one import read
from r4_replay import digest, private
from replay_trace import KEYS, Trace, commands, test_binary

SLOT = Path("saves/legacy-one/slot1.sav")
CHECKPOINT = SLOT.with_suffix(".sav.checkpoint")
EMPTY = [0, 44, 77, 112]
ROSTER = {0: "goku", 1: "gohan", 2: "goten", 3: "kid_trunks", 4: "vegeta",
          9: "future_trunks", 10: "piccolo"}


def sample(t, directory, frame):
    row = t.send("details")
    check(row["frame"] == frame and row.get("progress"), f"Missing observer data at {directory}/{frame}")
    snap = {k: row.get(k) for k in ("frame", "area", "current", "menu", "years",
                                   "story", "progress", "skills", "selected")}
    (directory / f"{frame}.json").write_text(json.dumps(snap), encoding="ascii")
    return snap


def replay(out, binary, name, controls, frames, seed=None, *, press_l=None, save=False):
    """Only manipulate controller input. Add one L press to select Masenko."""
    directory = out / name
    old = digest(seed) if seed else None
    inputs = commands(controls.read_text("ascii").strip())
    keys = chain.from_iterable(repeat(k, n) for k, n in inputs)
    if press_l:
        keys = (key | (1 << KEYS.index("l")) if i == press_l else key
                for i, key in enumerate(keys, 1))
    with Trace(directory, seed, binary, new_campaign=not seed) as t:
        previous = 0
        for frame in frames:
            # Bound each message for long stretches between the two native saves.
            while previous < frame:
                end = min(frame, previous + 40000)
                tokens = []
                for key, group in groupby(islice(keys, end - previous)):
                    mask = "".join(c for i, c in enumerate(KEYS) if key >> i & 1) or "N"
                    tokens.append(mask + str(sum(1 for _ in group)))
                t.play(",".join(tokens))
                previous = end
            sample(t, directory, frame)
        if save:
            t.play(f"N120,{SAVE},N100")
    check(not seed or digest(seed) == old, f"{name} changed the input slot")
    print(name, frames[-1], "controller frames", flush=True)


def opening(out, binary, controls, native):
    replay(out, binary, "main", controls,
           (46871, 48358, 49271, 49565, 51947, 52328, 118698, 119154, 119538, 127768),
           press_l=119154)
    read(out / "main" / CHECKPOINT, "iii.snake_way")
    replay(out, binary, "jump", native / "0/buttons.txt",
           (200, 23000, 25800, 26090, 30000, 30400, 31000, 40000), out / "main" / CHECKPOINT)


def collect(out, binary, legacy, native, controls):
    replay(out, binary, "one", legacy / "buttons.txt",
           (9900, 10800, 18600, 19000, 41100, 43420, 47000, 60500, 61000, 61307), save=True)
    replay(out, binary, "two", legacy / "second.txt",
           (1800, 3100, 6400, 19000, 53000, 53851, 54800, 60100, 60202),
           out / "one" / SLOT, press_l=53851)
    opening(out, binary, controls, native)
    for run, frames in (
        (12, (23149, 34000, 42000, 108125)),
        (13, (303180, 305450, 312000)),
        (19, (10800, 13000, 22000)),
        (999, (5000, 15000, 21500, 24319)),
    ):
        source = native / str(run)
        replay(out, binary, str(run), source / "buttons.txt", frames, source / "start.sav")
    with Trace(out / "epilogue", out / "999" / SLOT, binary) as t:
        t.play("N200")
        sample(t, out / "epilogue", 200)


def rows(out, name):
    """Check visible ranks and ownership at every sampled frame, including cutscenes."""
    result = []
    for p in sorted((out / name).glob("*.json"), key=lambda f: int(f.stem)):
        row = json.loads(p.read_bytes())
        story, book = row["story"], row["progress"]
        worn = Counter()
        for i, c in enumerate(story["chars"]):
            # The three native fusions inherit the partners' battle stats.
            if i not in (5, 6, 7):
                worn.update(item for item, empty in zip(c["equip"], EMPTY) if item != empty)
            member = book["roster"].get(ROSTER.get(i))
            if member:
                for k, skill in enumerate(c["skills"]):
                    learned = member["learned"][str(skill)]
                    level = c["skill_levels"][k]
                    selected = c["skill_cur"][k] if k < len(c["skill_cur"]) else level
                    check((level, selected) == (learned["rank"], learned["selected_rank"]),
                          f"Move rank drift for actor {i}, skill {skill} at {p}")
        check(worn == {1: 1} and not worn - Counter(story["equipment"]), f"Gear drift at {p}")
        check(not book["storage"], f"Unexpected overflow at {p}")
        if row["skills"]:
            c = story["chars"][story["current"]]
            check((row["skills"], row["selected"]) == (c["skills"], c["sel"]), f"Player drift at {p}")
        result.append(row)
    return result


def inventory(row):
    s = row["story"]
    return s["equipment"], s["supplies"], row["progress"]["storage"]


def chars(row):
    return row["story"]["chars"]


def clock(row):
    return row["story"]["play_frames"]


def crossing(before, after, event, bonus):
    check(event not in before["progress"]["events"] and event in after["progress"]["events"],
          f"Missing {event}")
    check(inventory(before) == inventory(after) and clock(after) > clock(before), f"Bag or time at {event}")
    check(after["story"]["zenie"] == before["story"]["zenie"] + bonus, f"Wrong award for {event}")
    for row in (before, after):
        check(chars(row)[row["current"]]["equip"] == [1, 44, 77, 112], f"Wrong wearer at {event}")
    for actor, member in before["progress"]["roster"].items():
        check(member["learned"] == after["progress"]["roster"][actor]["learned"],
              f"{actor} lost a move at {event}")
    for k, state in before["progress"]["quests"].items():
        if state == "complete":
            check(after["progress"]["quests"][k] == state, f"Lost {k}")


def legacy_checks(out):
    one = rows(out, "one")
    check([chars(r)[0]["form"] for r in one[:4]] == [0, 2, 2, 0], "Raditz death or revival")
    check(one[1]["progress"]["quests"]["i.raditz"] == one[3]["progress"]["quests"]["i.revive"]
          == "complete" and all(inventory(r) == inventory(one[0]) for r in one), "First era inventory")
    check([r["skills"] for r in one[4:7]] == [[7, 15], [7], [7, 15]]
          and one[5]["progress"]["roster"]["goku"]["restriction"]["blocked"] == [15]
          and one[6]["progress"]["roster"]["goku"]["restriction"] is None, "Ginyu lock")
    crossing(one[7], one[8], "era.i-to-ii", 40)
    manual = read(out / "one" / SLOT, "ii.future.training")
    two = rows(out, "two")
    check(one[-1]["progress"] == manual["progress"] and clock(two[0]) > clock(manual) > clock(one[-1]),
          "Wrong Future Continue")
    check([r["current"] for r in two[:7]] == [9, 9, 0, 4, 1, 1, 9]
          and all(chars(r)[r["current"]]["equip"][0] == 1 for r in two), "II gear handoffs")
    check(two[5]["skills"][two[5]["selected"]] == 6 and chars(two[6])[1]["sel"] == 1,
          "Masenko selection lost on departure")
    crossing(two[-2], two[-1], "era.ii-to-iii", 100)
    cp = read(out / "two" / CHECKPOINT, "iii.snake_way")
    check(len(cp["progress"]["quests"]) == 166 and cp["progress"] == two[-1]["progress"]
          and clock(manual) < clock(cp) <= clock(two[-1]) and chars(cp)[1]["sel"] == 1,
          "Full side route checkpoint")


def jump_checks(out):
    start, ko, title, retry, victory, restored, _, choice, reserve, end = rows(out, "main")
    check(chars(ko)[0]["rec"]["hp"] == 0 and title["menu"] == "Title"
          and chars(retry) == chars(start) and inventory(retry) == inventory(start)
          and retry["progress"] == start["progress"] and retry["story"]["zenie"] == start["story"]["zenie"],
          "Lost the saved party on KO")
    check(chars(victory)[0]["rec"]["hp"] == 2 and restored["skills"] == [7, 15], "Ginyu rematch")
    cp = read(out / "main" / CHECKPOINT, "iii.snake_way")
    check(choice["skills"][choice["selected"]] == 6 and reserve["current"] == 10
          and all(chars(r)[1]["sel"] == 1 for r in (reserve, end, cp))
          and len(cp["progress"]["quests"]) == 141, "Main route handoff")
    resume, tournament, before, after, earth, masked, transformed, city = rows(out, "jump")
    check(clock(resume) > clock(cp) and resume["progress"] == cp["progress"]
          and inventory(resume) == inventory(cp), "Snake Way Continue")
    check(20 in tournament["skills"] and not before["years"] and after["years"]
          and (before["current"], after["current"]) == (0, 1)
          and inventory(before) == inventory(after) and before["story"]["zenie"] == after["story"]["zenie"]
          and chars(before)[1]["rec"] == chars(after)[1]["rec"], "Seven-year jump")
    check([chars(r)[1]["form"] for r in (earth, transformed, city)] == [10, 16, 10]
          and all(r["selected"] == 2 and r["skills"][2] == 6 for r in (after, earth, transformed, city)),
          "Masenko lost after native reordering or transformation")
    check(20 not in chars(masked)[0]["skills"] and 20 in chars(transformed)[0]["skills"]
          and "20" in masked["progress"]["roster"]["goku"]["learned"], "Lost tournament skill")


def native_checks(out):
    for name, actor, partners in (("12", 5, {2, 3}), ("13", 7, {0, 4}), ("19", 6, {0, 4})):
        before, merged, *later = rows(out, name)
        after = later[-1]
        party = lambda r: {i for i, c in enumerate(chars(r)) if c["flags"] & 1}
        check(party(before) == party(after) == set(range(5)) and merged["current"] == actor
              and party(merged) == (party(before) - partners) | {actor}, f"Fusion {actor}")
        check(inventory(before) == inventory(merged) and clock(before) < clock(merged) < clock(after)
              and before["progress"]["quests"] == after["progress"]["quests"], f"Fusion carry {actor}")
        for i in partners:
            check(chars(before)[i]["equip"] == chars(merged)[i]["equip"] == chars(after)[i]["equip"]
                  and chars(after)[i]["rec"]["xp"] >= chars(before)[i]["rec"]["xp"], f"Partner {i}")
        if actor == 5:
            check(later[0]["current"] == 8 and later[0]["skills"] == [7]
                  and all(12 in chars(after)[i]["skills"] for i in partners), "Guest or fusion lesson")
    first, lobby, credits, title = rows(out, "999")
    saved = read(out / "999" / SLOT, "iii.field.4.1.1")
    resume, = rows(out, "epilogue")
    check(credits["menu"] == "Credits" and title["menu"] == "Title" and resume["area"] == [4, 1, 1],
          "Credits and return")
    check("iii.credits" not in lobby["progress"]["events"] and "iii.credits" in saved["progress"]["events"]
          and saved["progress"] == credits["progress"] == resume["progress"]
          and clock(first) < clock(lobby) < clock(saved) < clock(resume), "Epilogue save")
    check(all(inventory(r) == inventory(lobby) and r["story"]["zenie"] == 83060
              and chars(r) == chars(lobby) for r in (credits, title, resume)), "Epilogue party")


def verify(out):
    legacy_checks(out)
    jump_checks(out)
    native_checks(out)
    print("Passed both crossings, KO retry, time jump, three fusions, guest and credits Continue")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("--opening", required=True, type=Path)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    base = ROOT / "checks/r8/bridge"
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=base))
    print("Private bridge replay", out, flush=True)
    with patch.dict(os.environ, {"WF_R8_BRIDGE": "1", "WF_MUSEUM_PILOT": "1"}):
        collect(out, args.exe or test_binary(), private(args.legacy), private(args.native), private(args.opening))
    verify(out)


if __name__ == "__main__":
    main()
