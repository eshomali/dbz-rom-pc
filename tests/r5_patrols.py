"""Walk to both field encounters from earned pads, fight, save and revisit."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re

from campaign import ROOT, SAVE, check
from earth import walk
from legacy_one import read
from r4_replay import capture, private
from replay_trace import Trace, commands, test_binary
from tournament import chase, free, until

SLOT = Path("saves/legacy-one/slot1.sav")
REST = "E2,N5,D2,N5,A2,N175"


def prefix(path, duration):
    parts = []
    for word in path.read_text(encoding="ascii").strip().split(","):
        _, count = next(commands(word))
        parts.append(word if count <= duration else word.rstrip("0123456789") + str(duration))
        duration -= count
        if duration <= 0:
            return ",".join(parts)
    raise ValueError(f"Short button prefix in {path}")


def earn(earned, log, folder, binary):
    for name, goal, controls, start in (
        ("temple", "i.relic.west", "buttons.txt", None),
        ("road", "ii.camp", "second.txt", earned / SLOT),
    ):
        match = re.search(r"step \d+ " + re.escape(goal) + r" room .*? frame (\d+)", log)
        check(match, f"Missing step log for {goal}")
        path = folder / f"{name}.txt"
        path.write_text(prefix(earned / controls, int(match[1])) + ",N60," + SAVE + ",N120", encoding="ascii")
        capture(binary, folder / name, path, start)


def approach(t, name, installed=True, ranged=False):
    t.play("N180")
    check(not t.state["enemies"], "Encounter on the save pad")
    if name == "road":
        pack = Path(os.getenv("WF_LEGACY_TEST_CONTENT", ROOT / "userdata/content"))
        quiet = installed and (pack / "legacy-art/sprites/1277_era_actor_077/sprite.json").is_file()
        # This full route already finished the record errand by Warlord Camp.
        t.play("E2,N5," + "D2,N5," * 3 + "R2,N5," * 10 + "A2,N165")
        check(t.state["area"] == [99, 63, 1], "Expected West Highway")
        for x, y, destination in ((331, 179, 238), (152, 5, 239), (288, 4, 232)):
            walk(t, x, y, tolerance=2, live=True, quiet=quiet)
            t.play("N6,A2,N175")
            check(t.state["area"] == [99, destination, 1] and not t.state["enemies"], "Unsafe exit")
        target = (136, 216) if ranged else (200, 256)
        if quiet:
            walk(t, 136, 320, tolerance=2, live=True, quiet=True)
            check(not t.state["enemies"], "Quiet travel drew a patrol")
        walk(t, *target, tolerance=2, live=True)
    else:
        walk(t, 272, 512, tolerance=2, live=True)
    check(len(t.state["enemies"]) == int(installed), "Unexpected enemy count")
    t.send("picture")


def play(folder, source, name, binary):
    road = name == "road"
    room, alias = ("ii.area.112", 471) if road else ("i.area.28", 470)
    actor = 5 if road else 1
    path = "legacy-two/maps/l2_129" if road else "legacy-one/maps/l1_28"
    obj = json.loads((ROOT / "userdata/content" / path / "source.json").read_bytes())["actors"][actor]
    if road:
        check(obj["kind"] == "enemy" and obj["class"] == 17 and obj["sprite"] == 146, obj)
    else:
        check(obj["kind"] == 2 and obj["condition"] == 0 and obj["sprite"] == 41, obj)
    before = read(source, room)
    target = folder / name
    with Trace(target, source, binary) as t:
        approach(t, name)
        player = t.state["current"]
        start = t.state["party"][player][4]
        wallet = t.state["zenie"]
        enemy = t.state["enemies"][0]
        check(enemy[1] == alias, "Wrong opponent")
        until(t, "defeat field enemy", lambda r: not r["enemies"] and free(r), 1600, chase)
        # The road opponent backs up to the rock face. Walk over the
        # dropped coins after they land instead of assuming an auto-credit.
        t.play("N150,L10,U14,N86" if road else "N260")
        check(not t.state["enemies"], "Respawned while still in the same room")
        check(t.state["party"][player][4] == start + 20, "Missing or duplicate XP")
        coins = t.state["zenie"] - wallet
        check(coins > 0 and coins % 5 == 0, "No ordinary coin pickup")
        check(any(row["state"] == "Punch" for row in t.rows()), "No melee response")
        t.play(REST + ",N60," + SAVE + ",N120")
        first = next(r for r in t.rows() if r["enemies"])
        check(first["enemies"][0][2:4] == obj["at"], "Source placement changed")
    saved = target / SLOT
    after = read(saved, room)
    check(before["progress"] == after["progress"], "Patrol changed the campaign ledger")
    with Trace(folder / (name + "-revisit"), saved, binary) as t:
        approach(t, name, ranged=True)
        check(t.state["enemies"][0][1] == alias, "Missing respawn after leaving")
        # Passage maps normally suppress both attacks. Verify the second
        # encounter responds to a skill as well as the first one's punches.
        ep = t.state["player"][3]
        hp = t.state["enemies"][0][4]
        t.play(("R" if road else "L") + "B4,N8")
        check(t.state["player"][3] < ep, "No skill response")
        t.send("picture")
        t.play("N28")
        check(t.state["enemies"] and t.state["enemies"][0][4] < hp, "Skill missed the opponent")
        t.play(REST)
        check(t.state["area"] == [99, 62 if road else 29, 1] and not t.state["enemies"], "Cannot escape")
        check(t.state["party"][player][4] == start + 20, "XP changed on escape")
    print(name, "PASS", alias, obj["at"], player, start, start + 20, "Z collected", coins, flush=True)


def sight(folder, source, binary):
    with Trace(folder, source, binary) as t:
        t.play("N180")
        for xy in ((384, 448), (296, 448), (240, 416), (144, 400), (144, 448), (152, 488)):
            walk(t, *xy, tolerance=3, live=True)
        t.play("N160")
        x, y = t.state["player"][:2]
        check((208 - x) ** 2 + (512 - y) ** 2 < 88 ** 2 and not t.state["enemies"], "Saw through scenery")
        t.send("picture")
        for xy in ((160, 400), (296, 448), (272, 512)):
            walk(t, *xy, live=True)
        check(t.state["enemies"] and t.state["enemies"][0][1] == 470, "Failed to spot the player")
    print("temple PASS blocked and clear sight", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="A private legacy-run folder, or existing earned pad profiles")
    parser.add_argument("--log", type=Path, help="Full play_legacy_two output used to earn the two pads")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--fallback", type=Path, help="Optional private content root without legacy-art")
    args = parser.parse_args()
    os.environ.pop("WF_MUSEUM_PILOT", None)
    os.environ.pop("WF_R4_PIXELS", None)
    os.environ["WF_MUSEUM"] = "1"
    root = ROOT / "checks" / "r5" / ("patrols-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    root.mkdir(parents=True)
    print(root, flush=True)
    profile = private(args.input)
    exe = (args.exe or test_binary()).resolve(strict=True)
    if args.log:
        earn(profile, private(args.log).read_text(encoding="utf8"), root, exe)
        profile = root
    for case in ("temple", "road"):
        play(root / "proof", profile / case / SLOT, case, exe)
    sight(root / "sight", profile / "temple" / SLOT, exe)
    if args.fallback:
        os.environ["WF_R4_PIXELS"] = "1"
        os.environ["WF_LEGACY_TEST_CONTENT"] = str(private(args.fallback))
        for case in ("temple", "road"):
            with Trace(root / "fallback" / case, profile / case / SLOT, exe) as t:
                approach(t, case, installed=False)
            print(case, "PASS without optional art")
