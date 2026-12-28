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

    def read(path, room, cash, history):
        slot = json.loads(path.read_bytes())
        checksum = slot.pop("checksum")
        check(digest(slot) == checksum, f"Checksum mismatch in {path}")
        check(slot["schema"] == 2 and slot["campaign"] == "trilogy-lab", "Wrong disk format")
        check(slot["room"] == room and slot["history"] == history, "Unexpected room or history")
        story = slot["story"]
        hero = story["chars"][0]
        check(story["zenie"] == cash and story["equipment"] == [1], "Lost or duplicate reward")
        check(hero["equip"][0] == 1 and hero["rec"]["str_"] == 28, "Gear or strength mismatch")
        check(hero["rec"]["level"] == 1 and hero["rec"]["xp"] == 0, "Unexpected Classic progression")
        return slot

    def state(row):
        p = row["players"][0]
        f = row["field"]
        return (f["area"], f["zenie"], p["lv"], p["x"], p["y"], p["hp"], p["ep"], p["skills"])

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
    check(state(crossed[-1])[:3] == ("lab.away", 10, 1), "First crossing failed")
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
    check(final[:3] == ("lab.home", 30, 1), "Missing return crossing")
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

    # Migrate a real save through the v1 numeric-area representation.
    old = json.loads(expected)
    for key in ("room", "history", "checksum"):
        del old[key]
    old.update(schema=1, area=1)
    write(old)
    legacy = first.read_bytes()
    check(state(play("v1-load", CONTINUE, "N180", 180)[-1]) == final, "v1 load failed")
    check(first.read_bytes() == legacy, "Reading v1 changed its bytes")
    play("v1-save", CONTINUE, f"N150,{SAVE}", 420)
    read(first, "lab.home", 30, both)
    check(backup.read_bytes() == legacy, "Original v1 bytes missing from backup")

    for i, path in enumerate((second, third), 2):
        previous = hashes(slots[:i-1])
        play(f"quick-{i}", QUICK, f"N120,{SAVE}", 390)
        read(path, "lab.home", 0, [])
        check(hashes(slots[:i-1]) == previous, "Quick start overwrote an occupied slot")

    print("Checking incompatible, missing and damaged inputs", flush=True)
    current = first.read_bytes()
    for changes, error in [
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
