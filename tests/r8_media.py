"""Stress manual saves and checkpoints with private Windows gameplay sessions."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from campaign import CONTINUE, EXE, QUICK, ROOT, SAVE, SELECT, TITLE, check
from legacy_one import SEARCH, read
from r4_replay import digest, private
from r8_storage import play, run
from replay_trace import commands, test_binary


SLOT = Path("saves/legacy-one/slot1.sav")
CASES = {
    "manual": ("", f"N195,{SAVE},N185", "i.area.01"),
    "crossing": (".checkpoint", f"N555,{SEARCH},N70", "i.area.00"),
}
SUFFIXES = ("", ".bak", ".checkpoint", ".checkpoint.bak")


def file(root, suffix):
    return (root / SLOT).with_name(SLOT.name + suffix)


def snapshot(root):
    check(not list((root / SLOT).parent.glob("*.tmp-*")), f"Temporary file leaked in {root}")
    return {suffix: file(root, suffix).read_bytes() for suffix in SUFFIXES}


def copy_profile(root, before):
    (root / SLOT).parent.mkdir(parents=True)
    for suffix, data in before.items():
        file(root, suffix).write_bytes(data)


def reference(binary, root, before, case):
    suffix, buttons, area = CASES[case]
    copy_profile(root, before)
    previous = read(file(root, suffix), area)
    play(binary, root, CONTINUE, buttons)
    record = read(file(root, suffix), area)
    check(record["story"]["play_frames"] > previous["story"]["play_frames"], "No progress")
    if case == "crossing":
        check(record["progress"]["quests"]["i.house.book"] == "complete", "Missed crossing")
    else:
        check(record["progress"] == previous["progress"], "Saving changed progress")
    after = snapshot(root)
    expected = {**before, suffix: after[suffix], suffix + ".bak": before[suffix]}
    check(after == expected, f"Wrong rotation or sibling changed in {root}")
    return after


def denied(binary, root, before, after, case, backup):
    suffix, buttons, _ = CASES[case]
    copy_profile(root, before)
    target = file(root, suffix + (".bak" if backup else ""))
    try:
        target.chmod(stat.S_IREAD)
        log = play(binary, root, CONTINUE, buttons, error="os error 5")
        label = "checkpoint:" if suffix else "slot1.sav:"
        check(any(label in line and "os error 5" in line for line in log.splitlines()),
              f"Access denied on an unexpected file in {root}")
        # The backup is committed before the final primary rename.
        expected = before if backup else {**before, suffix + ".bak": before[suffix]}
        check(snapshot(root) == expected, f"Lost a generation in {root}")
    finally:
        target.chmod(stat.S_IREAD | stat.S_IWRITE)
    play(binary, root, CONTINUE, buttons)
    check(snapshot(root) == after, f"Permission retry differed from clean gameplay in {root}")
    print(f"PASS Windows access denied and fresh-process retry for {target.name}", flush=True)


def disk_full(observer, binary, root, before, after):
    for case, (_, buttons, _) in CASES.items():
        copy_profile(root / case, before)
        controls = " ".join(f"{mask},{n}" for mask, n in commands(buttons))
        (root / case / "inputs.txt").write_text(controls, encoding="ascii")
    env = {key: val for key, val in os.environ.items() if not key.startswith("WF_")}
    env["WF_R8_MEDIA"] = str(root)
    result = subprocess.run(
        [observer, "--ignored", "--exact", "storage::media::gameplay_disk_full",
         "--nocapture", "--test-threads=1"],
        cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240,
    )
    log = result.stdout.decode("utf8", errors="replace")
    (root / "observer.log").write_text(log, encoding="utf8")
    check(result.returncode == 0 and "1 passed" in log, log[-1200:])
    for case, (suffix, _, area) in CASES.items():
        profile = root / case
        check(f"PASS {case} partial writes" in log, log[-1200:])
        check(snapshot(profile) == after[case], f"Partial write retry diverged on {case}")
        if suffix:
            run(binary, profile, "--recover-slot", "1")
        check((profile / SLOT).read_bytes() == after[case][suffix], "Restored wrong generation")
        play(binary, profile, TITLE, SELECT + ",N215", area=area)
        check((profile / SLOT).read_bytes() == after[case][suffix], "Title changed the save")
        print(f"PASS {case} partial writes, injected Windows 112 twice, same-frame retry and title load",
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--observer", type=Path)
    args = parser.parse_args()
    check(os.name == "nt", "Run on Windows for the file attribute checks")
    binary = args.exe.resolve(strict=True)
    observer = (args.observer or test_binary()).resolve(strict=True)
    parent = private(ROOT / "checks/r8close/media")
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=parent))
    print("Private profiles", out, "release", digest(binary), "observer", digest(observer), flush=True)
    seed = out / "seed"
    play(binary, seed, QUICK, f"N155,{(SEARCH + ',') * 3}{SAVE},N195,{SAVE},N185,{SEARCH},N85")
    before = snapshot(seed)
    check(len(set(before.values())) == len(before), "Expected four distinct earned saves")
    after = {case: reference(binary, out / f"{case}-reference", before, case) for case in CASES}
    print("PASS four earned generations and two clean reference runs", flush=True)
    disk_full(observer, binary, out, before, after)
    for case in CASES:
        for backup in (True, False):
            denied(binary, out / f"{case}-{'backup' if backup else 'primary'}",
                   before, after[case], case, backup)
    check(snapshot(seed) == before, "Original seed changed")
    print("PASS earned seed unchanged", flush=True)


if __name__ == "__main__":
    main()
