"""Windows campaign isolation and migration tests. Uses fresh local profiles only."""
from datetime import datetime
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "bin" / "buus-fury.exe"
CONTENT = ROOT / "userdata" / "content"
PACK = ROOT / "examples" / "trilogy-lab" / "campaign.json"
QUICK = "Enter," + "ArrowDown," * 4 + "Enter"
TITLE = "Enter,Enter"
SELECT = "N780,S3,N51,S3,N51,A3"
CONTINUE = "Enter,ArrowDown,Enter"
SAVE = "A3,N172,A3,N60"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def hashes(paths):
    return [sha256(p.read_bytes()).hexdigest() for p in paths]


def run(profile, *args, error=None):
    proc = subprocess.run(
        [EXE, "--headless", "--content", CONTENT, "--data", profile, "--no-mods", *args],
        env={k: v for k, v in os.environ.items() if k not in ("WF_ROM", "WF_WINDOW")},
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100,
    )
    log = proc.stdout.decode("utf8", errors="replace")
    if error:
        check(proc.returncode != 0 and error in log, f"Expected {error!r}. Got {log[-500:]}")
    else:
        check(proc.returncode == 0, f"Game process failed. {log[-800:]}")


def main():
    check(EXE.exists() and (CONTENT / "base/pack.json").exists(), "Build and import Classic first")
    out = ROOT / "checks" / ("campaign-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    profile = out / "profile"
    stock = profile / "saves"
    stock.mkdir(parents=True)
    print("Isolated run", out, flush=True)
    classic = [stock / f"slot{i}.sav" for i in range(1, 4)]
    # Three real saves with deliberately different play times, no user files.
    for i, dst in enumerate(classic):
        seed = out / f"seed{i}"
        run(seed, "--campaign", "classic", "--story", "1-10", "--frames", "490",
            "--input", f"N{75 + 30 * i},D89,N30,{SAVE}")
        dst.write_bytes((seed / "saves/slot1.sav").read_bytes())
    before = hashes(classic)
    check(len(set(before)) == 3, "Expected distinct Classic slots")
    slots = [stock / "trilogy" / p.name for p in classic]
    args = ("--campaign", "trilogy-lab")

    def play(name, route, buttons, frames, step=30):
        print(name, flush=True)
        dump = out / name
        dump.mkdir()
        run(profile, *args, "--launcher-keys", route, "--input", buttons, "--frames", str(frames),
            "--dump", dump, "--dump-every", str(step), "--size", "480x320")
        check(hashes(classic) == before, f"Classic changed during {name}")
        rows = (dump / "state.jsonl").read_text(encoding="utf8").splitlines()
        check(len(rows) == frames // step, f"Incomplete run {name}")
        return [json.loads(row) for row in rows]

    def read(path, room, cash, history, *, spent=0, worn=True):
        slot = json.loads(path.read_bytes())
        checksum = slot.pop("checksum")
        check(digest(slot) == checksum, f"Checksum mismatch in {path}")
        check(slot["schema"] == 3 and slot["campaign"] == "trilogy-lab", "Wrong disk format")
        check(slot["room"] == room and slot["history"] == history, "Unexpected room or history")
        story = slot["story"]
        book = slot["progress"]
        movers = book["roster"]
        current = int(room == "lab.away")
        name = ("goku", "gohan")[current]
        check(story["current"] == current and slot["leader"] == f"shared.actor.{name}", "Wrong leader")
        check(story["zenie"] == cash and story["equipment"] == [1], "Lost or duplicate reward")
        check(book["storage"] == [] and "gear.lab.outfit" in book["rewards"], "Starter missing")
        check(set(movers) == ({"goku", "gohan"} if history else {"goku"}), "Incorrect roster")
        check([i for i, c in enumerate(story["chars"]) if c["flags"] & 1] == [current], "Invalid party")
        goals = dict.fromkeys(history, "complete")
        if len(history) < 2:
            goals[both[len(history)]] = "active"
        check(book["quests"] == goals, "Unexpected journal")
        check(("catchup.lab.return.0" in book["rewards"]) == (history == both), "Catch-up differs")
        for i, (who, gate, skill, form) in enumerate([
            ("goku", "lab.home", 15, 2), ("gohan", "lab.away", 6, 10),
        ][:len(movers)]):
            hero = story["chars"][i]
            rec = hero["rec"]
            active = i == current
            earned = len(history) >= 2 - i
            check(movers[who]["absent_until"] == (None if active else gate), "Absence lost")
            check(hero["equip"] == [int(active and worn), 44, 77, 112], "Equipment transfer failed")
            check(hero["form"] == form, "Wrong character binding")
            check((rec["level"], rec["xp"]) == ((3, 30) if earned else (1, 0)), "Wrong XP")
            check(rec["points"] == i + int(earned) - i * spent, "Point budget changed")
            check(rec["str_"] == (4 + spent if i else 7), "Strength allocation changed")
            keys = [7, skill] if earned else [7]
            check(movers[who]["loadout"] == keys, "Lost preferred skills")
            check(set(map(int, movers[who]["learned"])) == set(keys), "Learned moves changed")
            check(hero["skills"] == (keys if active else []), "Incorrect available skills")
        return slot

    def state(row):
        p = row["players"][0]
        f = row["field"]
        return (f["area"], f["zenie"], p["lv"], p["x"], p["y"], p["hp"], p["ep"], p["skills"], p["form"])

    def digest(body):
        return sha1(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def write(body):
        body["checksum"] = digest(body)
        first.write_text(json.dumps(body), encoding="utf8")

    first, second, third = slots
    checkpoint = first.with_suffix(".sav.checkpoint")
    backup = first.with_suffix(".sav.bak")
    outbound = ["lab.outbound"]
    both = outbound + ["lab.return"]
    born = play("title-new", TITLE, f"{SELECT},N140,{SAVE}", 1380)
    check(state(born[-1])[:3] == ("lab.home", 0, 1), "Title started the wrong campaign")
    read(first, "lab.home", 0, [])
    check(not checkpoint.exists(), "New Game created a false crossing")
    original = first.read_bytes()

    # Leave the room and exit without saving manually. The two files must differ.
    crossed = play("outbound", CONTINUE, "N150,R42,N175", 360)
    check(state(crossed[-1])[:3] == ("lab.away", 10, 3), "First crossing failed")
    check(state(crossed[-1])[-2:] == ([7, 6], 10), "Wrong fighter after crossing")
    read(checkpoint, "lab.away", 10, outbound)
    check(first.read_bytes() == original, "Checkpoint replaced a manual save")
    run(profile, *args, "--recover-slot", "1")
    check(first.read_bytes() == checkpoint.read_bytes(), "Checkpoint did not restore")
    check(any(p.read_bytes() == original for p in stock.glob("trilogy/slot1.sav.before-restore-*")),
          "Recovery discarded a manual save")
    returned = play("return", CONTINUE, f"N150,L42,N140,{SAVE}", 600)
    check(state(returned[3]) == state(crossed[-1]), "Checkpoint reload mismatch")
    read(checkpoint, "lab.home", 30, both)
    read(backup, "lab.away", 10, outbound)
    saved = read(first, "lab.home", 30, both)
    final = state(returned[-1])
    check(final[:3] == ("lab.home", 30, 3), "Missing return crossing")
    check(final[-2:] == ([7, 15], 2), "Wrong fighter after returning")
    check(list(final[3:5]) == saved["spawn"], "Manual save position differs from live position")

    # A fresh process per menu. Neither load may reserialize the slot.
    expected = first.read_bytes()
    check(state(play("launcher-continue", CONTINUE, "N180", 180)[-1]) == final, "Launcher mismatch")
    check(first.read_bytes() == expected, "Launcher rewrote the slot")
    check(state(play("title-continue", TITLE, f"{SELECT},N240", 1200)[-1]) == final, "Title mismatch")
    check(first.read_bytes() == expected, "Title rewrote the slot")
    repeated = play("repeat", CONTINUE, f"N150,R42,N140,L42,N140,{SAVE}", 780)
    check(any(state(row)[:2] == ("lab.away", 30) for row in repeated), "Revisit failed")
    check(state(repeated[-1]) == final, "Replay of a crossing changed progress")
    read(first, "lab.home", 30, both)
    check(backup.read_bytes() == expected, "Manual backup did not preserve the prior version")
    run(profile, *args, "--restore-slot", "1")
    check(first.read_bytes() == expected, "Backup recovery failed")

    # Recreate both pre-roster formats with the old single-hero record.
    for schema in (1, 2):
        old = json.loads(original)
        for key in ("progress", "checksum"):
            del old[key]
        old.update(schema=schema, leader="lab.hero", history=both, spawn=saved["spawn"])
        if schema == 1:
            old.pop("room")
            old.pop("history")
            old["area"] = 1
        story = old["story"]
        story["zenie"] = 30
        story["flags"] += [0] * (1025 - len(story["flags"]))
        story["flags"][1024] = 3
        hero = story["chars"][0]
        hero["skill_cur"] = []
        hero["rec"].update(hp=135, max_hp=135, ep=90, max_ep=90, str_=28, pow=27, end=26)
        write(old)
        legacy = first.read_bytes()
        check(state(play(f"v{schema}-load", CONTINUE, "N180", 180)[-1]) == final, "Migration failed")
        check(first.read_bytes() == legacy, "Reading an old slot changed its bytes")
        play(f"v{schema}-save", CONTINUE, f"N150,{SAVE}", 420)
        read(first, "lab.home", 30, both)
        check(backup.read_bytes() == legacy, "Original bytes missing from migration backup")

    for i, path in enumerate((second, third), 2):
        previous = hashes(slots[:i-1])
        play(f"quick-{i}", QUICK, f"N120,{SAVE}", 390)
        read(path, "lab.home", 0, [])
        check(hashes(slots[:i-1]) == previous, "Quick start overwrote an occupied slot")

    # Use real field and menu inputs to customize a second slot. Rejoin after
    # a restart and inspect the inactive fighter in the intermediate checkpoint.
    saved_first = hashes([first])
    slot2 = "Enter,ArrowDown,ArrowDown,Enter"
    slot3 = "Enter,ArrowDown,ArrowDown,ArrowDown,Enter"
    spend = "N150,R42,N180,l3,N60,S3,N120,A3,N90,R3,N40,A3,N60,B3,N90"
    build = play("spend-point", slot2, f"{spend},{SAVE}", 1170)
    check(build[-1]["players"][0]["skill"] == 6, "Field skill selection failed")
    trained = read(second, "lab.away", 10, outbound, spent=1)
    check(trained["story"]["chars"][1]["sel"] == 1, "Selected skill lost on save")
    # Inspect both Journal tabs, return to Home, then switch back at Away.
    revisit = "N150,S3,N90,l3,N90,R3,N90,B3,N95,L42,N150,R42,N150"
    joined = play("rejoin", slot2, f"{revisit},{SAVE}", 1230)
    check(joined[3]["players"][0]["skill"] == 6, "Selected skill lost on load")
    check(any(state(row)[:3] == ("lab.home", 30, 3) for row in joined), "No handoff")
    check(joined[-1]["players"][0]["skill"] == 6, "Selected skill lost on rejoin")
    inactive = read(second.with_suffix(".sav.checkpoint.bak"), "lab.home", 30, both, spent=1)
    check(inactive["story"]["chars"][1]["sel"] == 1, "Inactive fighter lost their skill choice")
    after = read(second, "lab.away", 30, both, spent=1)
    check(after["story"]["chars"][1]["rec"] == trained["story"]["chars"][1]["rec"],
          "Handoff changed the player's build")

    # The same button path unequips at Home and equips at Away.
    saved_second = hashes([second])
    toggle = "N140,S3,N80,r3,N90,r3,N90,A3,N90,A3,N90,A3,N90,B3,N90"
    play("unequip", slot3, f"{toggle},R42,N165,{SAVE}", 1290)
    read(third, "lab.away", 10, outbound, worn=False)
    play("equip", slot3, f"{toggle},L42,N165,{SAVE}", 1320)
    read(third, "lab.home", 30, both)
    check(hashes([first]) == saved_first and hashes([second]) == saved_second, "Slot interference")

    print("Checking incompatible, missing and damaged inputs", flush=True)
    current = first.read_bytes()
    wrong = json.loads(current)
    wrong["progress"]["roster"]["goku"]["loadout"] = [7, 99]
    wrong["story"]["chars"][0]["rec"]["level"] = 201
    for changes, error in [
        ({"leader": "shared.actor.gohan"}, "inconsistent Trilogy record"),
        ({"progress": wrong["progress"]}, "invalid Trilogy progress"),
        ({"story": wrong["story"]}, "invalid Trilogy progress"),
        ({"schema": 999}, "unsupported Trilogy schema"),
        ({"campaign": "classic"}, "incompatible campaign"),
        ({"fingerprint": "changed"}, "incompatible campaign"),
        ({"room": "lab.void"}, "unknown Trilogy room"),
        ({"spawn": [999, -1]}, "invalid Trilogy spawn"),
        ({"history": []}, "inconsistent Trilogy record"),
    ]:
        edited = json.loads(current)
        del edited["checksum"]
        write(edited | changes)
        bad = first.read_bytes()
        run(profile, *args, "--launcher-keys", CONTINUE, "--frames", "5", error=error)
        check(first.read_bytes() == bad, f"Rewrote rejected slot {changes}")

    first.write_bytes(current.replace(b'"zenie":30', b'"zenie":31'))
    run(profile, *args, "--launcher-keys", CONTINUE, "--frames", "5", error="checksum mismatch")
    first.write_bytes(current)
    all_slots = hashes(classic + slots)
    run(profile, *args, "--campaign-pack", out / "absent.json", error="missing campaign pack")
    run(profile, *args, "--content", out / "absent", error="missing base pack")
    run(profile, *args, "--replay", out / "absent.wfr", error="without mods, replays")
    run(profile, "--recover-slot", "1", error="requires a Trilogy slot")
    broken = json.loads(PACK.read_bytes())
    broken["rooms"][1]["map"] = "area_missing"
    temp = out / "missing-map.json"
    temp.write_text(json.dumps(broken), encoding="utf8")
    run(profile, *args, "--campaign-pack", temp, error="missing required map")
    check(hashes(classic + slots) == all_slots and hashes(classic) == before, "Isolation failed")
    result = {"passed": True, "classic_before": before, "classic_after": hashes(classic),
              "trilogy": hashes(slots), "history": both, "executable": hashes([EXE])[0]}
    (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print("PASS", out / "result.json")


if __name__ == "__main__":
    main()
