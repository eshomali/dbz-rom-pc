"""Exercise Windows recovery on private copies of two controller-earned profiles."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from campaign import CONTENT, CONTINUE, EXE, QUICK, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import ARGS, SEARCH, read
from r4_replay import digest, private
from replay_trace import commands


def sibling(file, suffix):
    return file.with_name(file.name + suffix)


def run(binary, root, *args, error=None):
    proc = subprocess.run(
        [binary, "--headless", "--content", CONTENT, "--data", root, "--no-mods", *ARGS, *args],
        env={k: v for k, v in os.environ.items() if not k.startswith("WF_")},
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
    )
    log = proc.stdout.decode("utf8", errors="replace")
    if error:
        check(proc.returncode != 0 and error in log, f"Expected {error!r}. Got {log[-800:]}")
    else:
        check(proc.returncode == 0, log[-800:])
    return log


def play(binary, root, menu, buttons, error=None, area=None):
    count = sum(n for _, n in commands(buttons))
    dump = root.parent / f"{root.name}-title"
    extra = ["--dump", dump, "--dump-every", str(count), "--size", "480x320"] if area else []
    log = run(binary, root, "--launcher-keys", menu, "--input", buttons, "--frames", str(count),
              *extra, error=error)
    if not error:
        check(f"{count} steps (" in log, "Replay ended early")
    if area:
        row = json.loads((dump / "state.jsonl").read_bytes().splitlines()[-1])
        check(row["outcome"] == "Running" and row["players"] and row["field"]["area"] == area,
              f"Did not reach {area} from the title")
    return log


def inspect(binary, root):
    def snapshot():
        return {p: digest(p) for p in root.rglob("*") if p.is_file()}
    before = snapshot()
    log = run(binary, root, "--save-report")
    check(snapshot() == before, "Report changed the profile")
    return log


def fault_cases(binary, root, current, earlier, checkpoint, previous):
    folder = root / "saves/legacy-one"
    folder.mkdir(parents=True)
    primary, second, third = (folder / f"slot{i}.sav" for i in range(1, 4))
    backup, crossing, prior = (sibling(primary, ext) for ext in (".bak", ".checkpoint", ".checkpoint.bak"))
    classic = folder.parent / "slot1.sav"
    stale = sibling(primary, ".tmp-abandoned")
    originals = {second: checkpoint, third: previous, classic: b"untouched Classic directory", stale: b"stale"}
    for file, data in {**originals, primary: current, backup: earlier, crossing: checkpoint, prior: previous}.items():
        file.write_bytes(data)
    report = inspect(binary, root)
    for file in (primary, backup, crossing, prior, second, third):
        frames = json.loads(file.read_bytes())["story"]["play_frames"]
        check(f"{file.name}: valid play_frames={frames}" in report, f"Missing independent result for {file.name}")
    check(report.count(": missing") == 8, "Incorrect count of absent files")
    run(binary, root, "--restore-slot", "1", "--recover-slot", "1", error="Choose one")
    check(primary.read_bytes() == current, "Conflicting restore changed the save")

    # Deny replacement after the old save has been read and backed up.
    save = "N195," + SAVE + ",N185"
    with primary.open("rb"):
        play(binary, root, CONTINUE, save, error="slot1.sav:")
    check(primary.read_bytes() == current and backup.read_bytes() == current, "Lost locked slot")
    check(list(folder.glob("*.tmp-*")) == [stale], "Failed write leaked a temporary file")
    play(binary, root, CONTINUE, save)
    after = read(primary, "i.area.00")
    before = json.loads(current)
    check(after["story"]["play_frames"] > before["story"]["play_frames"]
          and after["progress"] == before["progress"]
          and backup.read_bytes() == current, "Retry failed to advance the manual save")
    print("PASS read-only health report, locked Windows save and successful retry", flush=True)

    # Every source is independently validated before an explicit recovery.
    retry = primary.read_bytes()
    for command, file in [("--restore-slot", backup), ("--recover-slot", crossing),
                          ("--recover-previous", prior)]:
        value = file.read_bytes()
        file.write_bytes(value[:53])
        report = inspect(binary, root)
        check(f"{file.name}: invalid" in report and f"{command} 1" not in report, "Bad source offered")
        run(binary, root, command, "1", error="Restore failed")
        check(primary.read_bytes() == retry, "Bad source changed a healthy primary")
        file.write_bytes(value)

    damaged = retry[:71]
    primary.write_bytes(damaged)
    backup.write_bytes(earlier[:37])
    crossing.write_bytes(checkpoint[:-9])
    log = play(binary, root, CONTINUE, "N195", error="--recover-previous 1")
    check("--restore-slot 1" not in log and "--recover-slot 1" not in log, "Invalid recovery source offered")
    check(primary.read_bytes() == damaged, "Launcher silently restored a save")
    run(binary, root, "--recover-previous", "1")
    check(primary.read_bytes() == previous and any(p.read_bytes() == damaged for p in
          folder.glob("slot1.sav.before-restore-*")), "Did not preserve damaged primary")
    play(binary, root, TITLE, SELECT + ",N370", area=json.loads(previous)["room"])
    check(primary.read_bytes() == previous, "Title Continue rewrote the recovered slot")
    crossing.write_bytes(checkpoint)
    run(binary, root, "--recover-slot", "1")
    check(primary.read_bytes() == checkpoint, "Incorrect crossing restored")
    backup.write_bytes(earlier)
    run(binary, root, "--restore-slot", "1")
    check(primary.read_bytes() == earlier, "Incorrect backup restored")
    preserved = [p.read_bytes() for p in folder.glob("slot1.sav.before-restore-*")]
    check(all(value in preserved for value in (damaged, previous, checkpoint)), "Lost a replaced generation")
    check(all(p.read_bytes() == value for p, value in originals.items()), "Unrelated save or file changed")
    print("PASS three independent restores, damaged primaries and backups, title, siblings", flush=True)


def fresh_crossing(binary, root):
    slot = root / "saves/legacy-one/slot1.sav"
    play(binary, root, QUICK, "N155," + (SEARCH + ",") * 3 + SAVE + ",N100")
    read(slot, "i.area.01")
    before = slot.read_bytes()
    cp = sibling(slot, ".checkpoint")
    previous = sibling(cp, ".bak")
    previous.write_bytes(cp.read_bytes())
    good = previous.read_bytes()
    bad = good[:37]
    cp.write_bytes(bad)
    play(binary, root, CONTINUE, "N155," + SEARCH + ",N70")
    recovered = read(cp, "i.area.00")
    check(recovered["progress"]["quests"]["i.house.book"] == "complete", "Did not cross back")
    check(previous.read_bytes() == good and slot.read_bytes() == before, "Lost previous checkpoint or manual")
    check(any(p.read_bytes() == bad for p in cp.parent.glob("slot1.sav.checkpoint.before-repair-*")),
          "Damaged crossing was discarded")
    print("PASS fresh house round trip repaired the crossing file and retained both good saves", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path, help="R7 deferred Journal folder with profile and backup")
    parser.add_argument("crossing", type=Path, help="Early Legacy II crossing profile with two checkpoints")
    parser.add_argument("--exe", type=Path, default=EXE)
    args = parser.parse_args()
    check(os.name == "nt", "Run on Windows for the sharing violation")
    binary = args.exe.resolve(strict=True)
    journal = private(args.journal / "profile/saves/legacy-one/slot1.sav")
    crossing = private(args.crossing / "saves/legacy-one/slot1.sav.checkpoint")
    files = [journal, private(sibling(journal, ".bak")), crossing, private(sibling(crossing, ".bak"))]
    sources = {p: p.read_bytes() for p in files}
    check(len(set(sources.values())) == 4, "Expected four distinct earned records")
    parent = ROOT / "checks/r8/storage"
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=parent))
    print("Private profiles", out, digest(binary), flush=True)
    fault_cases(binary, out / "faults", *sources.values())
    fresh_crossing(binary, out / "new")
    check(all(p.read_bytes() == value for p, value in sources.items()), "Original files changed")
    print("PASS source profiles unchanged", flush=True)
