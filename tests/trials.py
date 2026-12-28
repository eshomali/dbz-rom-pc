"""Native Legacy Trials. Only use fresh profiles and ordinary button presses."""
from datetime import datetime
from hashlib import sha1
import json
import re

from campaign import CONTENT, CONTINUE, EXE, QUICK, ROOT, SAVE, SELECT, TITLE, check, hashes, run

ID = "legacy-samples"
ISLAND, HOUSE, TRAINING = "l1.earth.island", "l1.earth.house", "l2.future.training"
GOALS = ["island.meet", "island.beach", "island.note", "future.meet", "future.switch",
         "future.spar", "future.report"]
TALK = "N80,R12,N15,A3,N100,A3,N80"
BEACH = TALK + ",U13,R41," + "B6,N22," * 8 + "N100,A3,N100,A3,N95"
ISLAND_PAD = "L47,D15,L57,U15,N45"
EDIT = ("N150,S3,N120,A3,N90,R3,N40,A3,N60,B3,N90,N70,"
        "S3,N80,r3,N90,r3,N90,A3,N90,A3,N90,A3,N90,B3,N90,N60")
TO_FUTURE = "D15,R62,U65,N140,A3,N175"
SWITCH = "L12,N18,A3,N115,A3,N85,R38,N26,A3,N145"
SPAR = "U22," + "B6,N22," * 6 + "N100"
REPORT = "A3,N165,L12,N18,A3,N108,A3,N100,R38,N35,A3,N180"
FINISH = f"L55,U17,N35,{SAVE}"

CODES = "UDLRABSElr"
KEYS = dict(zip(CODES, ("ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "KeyX", "KeyZ",
                       "Enter", "Backspace", "KeyA", "KeyS")))
PAD = dict(zip(CODES, ("Pad.DPadUp", "Pad.DPadDown", "Pad.DPadLeft", "Pad.DPadRight",
                      "Pad.East", "Pad.South", "Pad.Start", "Pad.Select", "Pad.LeftTrigger", "Pad.RightTrigger")))


def play(out, device, name, route, buttons):
    print(out.name, name, flush=True)
    dump = out / name
    dump.mkdir(parents=True)
    if device is PAD:
        route = route.replace("ArrowDown", "Pad.DPadDown").replace("Enter", "Pad.South")
    controls = []
    total = 0
    for part in buttons.split(","):
        action, count = re.fullmatch(r"([A-Za-z]+)(\d+)", part).groups()
        total += int(count)
        controls.append(part if action == "N" else "+".join(device[c] for c in action) + "@" + count)
    frames = ((total + 14) // 15) * 15
    run(out / "profile", "--campaign", ID, "--launcher-keys", route, "--input", ",".join(controls),
        "--frames", str(frames), "--dump", dump, "--dump-every", "15", "--size", "480x320")
    rows = [json.loads(line) for line in (dump / "state.jsonl").read_text(encoding="utf8").splitlines()]
    check(len(rows) == frames // 15 and rows[-1]["outcome"] == "Running", "Incomplete " + name)
    return rows


def read(path, room, count, current, *, edited=False):
    doc = json.loads(path.read_bytes())
    checksum = doc.pop("checksum")
    encoded = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    check(sha1(encoded).hexdigest() == checksum, "Save checksum")
    check(doc["schema"] == 3 and doc["campaign"] == ID and doc["room"] == room, "Save identity")
    check(doc["history"] == GOALS[:count], "Wrong history")
    expected = dict.fromkeys(GOALS[:count], "complete")
    if count < len(GOALS):
        expected[GOALS[count]] = "active"
    check(doc["progress"]["quests"] == expected, "Journal order")
    story = doc["story"]
    chars = story["chars"]
    check(story["current"] == current and [i for i, c in enumerate(chars) if c["flags"] & 1] == [current],
          "Active fighter")
    check(story["equipment"] == [1] and sum(c["equip"][0] == 1 for c in chars) == int(not edited),
          "Outfit lost, duplicated or put back on")
    rec = chars[0]["rec"]
    check((rec["level"], rec["xp"], rec["points"], rec["str_"]) == (3, 30, 1 - edited, 7 + edited),
          "Goku stats changed")
    check(story["zenie"] == (30 if count == 7 else 10), "Missing or repeated reward")
    if count >= 3:
        check(chars[9]["rec"]["xp"] == 4350 and chars[9]["form"] == 21, "Future Trunks record")
    if count >= 6:
        check(chars[1]["rec"]["xp"] == 4380 and chars[1]["form"] == 10, "Gohan sparring XP")
    return doc


def live(row, area, form, lv, cash):
    field, hero = row["field"], row["players"][0]
    check((field["area"], hero["form"], hero["lv"], field["zenie"]) == (area, form, lv, cash),
          f"Unexpected position or stats in {area} at {row['dump']}")
    check(not hero["dead"] and not field["transition"], "Hero not ready")


def route(out, device):
    def launch(name, menu, script):
        return play(out, device, name, menu, script)

    saves = out / "profile/saves"
    slot = saves / "legacy-trials/slot1.sav"
    checkpt = slot.with_suffix(".sav.checkpoint")
    start = launch("island", QUICK, f"{BEACH},{ISLAND_PAD},{SAVE}")
    live(start[0], ISLAND, 0, 1, 0)
    check(not start[0]["enemies"] and any(r["enemies"] for r in start), "Beach NPC trigger")
    check(any(r["shots"] for r in start) and not start[-1]["enemies"], "Beach combat")
    live(start[-1], ISLAND, 0, 3, 10)
    read(slot, ISLAND, 2, 0)

    edit = launch("continue", CONTINUE, f"{EDIT},{SAVE}")
    # Check at frame 105, after the 64-frame Continue fade and before input.
    live(edit[6], ISLAND, 0, 3, 10)
    read(slot, ISLAND, 2, 0, edited=True)
    saved = hashes([slot])

    future = launch("title", TITLE, f"{SELECT},N215,{TO_FUTURE},{SWITCH},{SPAR},U8,L39,N45")
    check(any(r["field"]["area"] == ISLAND and r["field"]["zenie"] == 10 for r in future), "Title load")
    check(any(r["field"]["area"] == HOUSE for r in future), "Missed house")
    check(any(r["field"]["area"] == TRAINING and r["players"][0]["skills"] == [7, 4] for r in future),
          "Future Trunks loadout missing")
    check(any(r["players"][0]["form"] == 10 and r["enemies"] for r in future), "No sparring opponent")
    live(future[-1], TRAINING, 10, 30, 10)
    check(not future[-1]["enemies"] and future[-1]["players"][0]["skills"] == [7, 6], "Incomplete spar")
    check(hashes([slot]) == saved, "Crossing overwrote the manual slot")
    read(checkpt, TRAINING, 3, 9, edited=True)

    # Repeat from the unmodified manual slot. A failed run must never need
    # a debugger command or a handcrafted save to enter the second sample.
    pad = launch("save-training", CONTINUE, f"N155,{TO_FUTURE},{SWITCH},{SPAR},U8,L39,N45,{SAVE}")
    live(pad[-1], TRAINING, 10, 30, 10)
    read(slot, TRAINING, 6, 1, edited=True)

    finish = launch("report", CONTINUE, f"N140,R64,D25,N20,{REPORT},{FINISH}")
    live(finish[6], TRAINING, 10, 30, 10)
    check(any(r["players"][0]["form"] == 21 and r["field"]["zenie"] == 30 for r in finish),
          "Missing report as Trunks")
    live(finish[-1], ISLAND, 0, 3, 30)
    doc = read(slot, ISLAND, 7, 0, edited=True)
    check(not list(saves.glob("slot*.sav")) and not (saves / "trilogy").exists(), "Profile isolation")
    return doc["history"], doc["story"]["chars"][0]["rec"], doc["progress"]


def revisit(out):
    # Start with the slot saved after the return, then talk to Gohan again.
    root = out / "keyboard"
    slot = root / "profile/saves/legacy-trials/slot1.sav"
    before = read(slot, ISLAND, 7, 0, edited=True)
    rows = play(root, KEYS, "revisit", CONTINUE,
                f"N145,D21,R64,U65,N140,A3,N175,L12,N18,A3,N110,A3,N100,R38,N35,A3,N180,{FINISH}")
    check(any(r["field"]["area"] == TRAINING and r["players"][0]["form"] == 21 for r in rows),
          "Did not revisit the training map")
    check(all(not r["enemies"] and r["field"]["zenie"] == 30 for r in rows), "Replayed an encounter or payout")
    live(rows[-1], ISLAND, 0, 3, 30)
    after = read(slot, ISLAND, 7, 0, edited=True)
    check(after["progress"] == before["progress"], "Revisit changed the ledger")


def main():
    check(EXE.exists() and (CONTENT / ID / "pack.json").exists(), "Build and convert the Legacy maps first")
    out = ROOT / "checks" / ("trials-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    print("Isolated run", out, flush=True)
    keyboard = route(out / "keyboard", KEYS)
    controller = route(out / "pad", PAD)
    check(keyboard == controller, "Keyboard and controller routes diverged")

    revisit(out)
    early = play(out / "early", KEYS, "locked", QUICK,
                 "N115,R9,U75,N140,A3,N165,A3,N65,D30,N180")
    check(any(r["field"]["area"] == HOUSE and r["field"]["busy"] for r in early), "No note warning")
    check(all(r["field"]["area"] != TRAINING for r in early), "Skipped the island fight")
    live(early[-1], ISLAND, 0, 1, 0)
    print("PASS", out)


if __name__ == "__main__":
    main()
