"""Windows archive, integrity and replay checks. Only private copies in checks/ are edited."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from campaign import CONTENT, CONTINUE, EXE, PACK, ROOT, SAVE, SELECT, TITLE, check, hashes
from eras import checksum
from legacy_one import ARGS
from regression import INPUTS
from replay_trace import commands


def launch(binary, profile, *args, error=None, content=CONTENT):
    proc = subprocess.run(
        [binary, "--headless", "--content", content, "--data", profile, "--no-mods", *args],
        env={k: v for k, v in os.environ.items() if not k.startswith("WF_")},
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    text = proc.stdout.decode("utf8", errors="replace")
    check((proc.returncode == 0 if error is None else proc.returncode != 0 and error in text),
          f"Expected {error or 'success'} on {args}. {text[-600:]}")
    return text


def classic(binary, out, source):
    profile = out / "classic"
    slot = profile / "saves/slot1.sav"
    slot.parent.mkdir(parents=True)
    old = source.read_bytes()
    check(not old.startswith(b"WF-"), "Supply an unsealed Classic first mansion save")
    slot.write_bytes(old)
    report = launch(binary, profile, "--save-report")
    check("slot1.sav: valid play_frames=" in report and slot.read_bytes() == old, report)
    launch(binary, profile, "--launcher-keys", CONTINUE, "--input", f"N200,{SAVE},N180", "--frames", "620")
    current = slot.read_bytes()
    check(current.startswith(b"WF-CLASSIC-1\0") and slot.with_suffix(".sav.bak").read_bytes() == old,
          "Expected sealed save and original unsealed backup")
    slot.write_bytes(current[:-1] + bytes([current[-1] ^ 1]))
    launch(binary, profile, "--launcher-keys", CONTINUE, "--frames", "3", error="Classic checksum mismatch")
    launch(binary, profile, "--restore-slot", "1")
    check(slot.read_bytes() == old, "Failed to recover original Classic file")
    print("PASS Classic Continue, upgrade, integrity check and recovery", flush=True)


def changed(original, edit):
    doc = json.loads(original)
    doc.pop("checksum")
    edit(doc)
    doc["checksum"] = checksum(doc)
    return json.dumps(doc).encode()


def campaign(binary, out, files):
    profile = out / "trilogy"
    root = profile / "saves/legacy-one"
    root.mkdir(parents=True)
    slots = [root / f"slot{i}.sav" for i in range(1, 4)]
    early, late, snake, reserve = [p.read_bytes() for p in files]
    for path, src in zip(slots, [early, late, reserve]):
        path.write_bytes(src)
    crossing = slots[0].with_suffix(".sav.checkpoint")
    crossing.write_bytes(snake)
    check([len(json.loads(p.read_bytes())["progress"]["quests"]) for p in slots[:2]] == [96, 157],
          "Expected historical quest prefixes")
    check(json.loads(snake)["room"] == "iii.snake_way", "Expected the original Snake Way crossing")
    report = launch(binary, profile, *ARGS, "--save-report")
    for slot in [*slots, crossing]:
        frames = json.loads(slot.read_bytes())["story"]["play_frames"]
        check(f"{slot.name}: valid play_frames={frames}" in report, report)
    for i, slot in enumerate(slots):
        before = json.loads(slot.read_bytes())
        others = [p for p in [*slots, crossing] if p != slot]
        unchanged = hashes(others)
        route = "Enter," + "ArrowDown," * (i+1) + "Enter"
        launch(binary, profile, *ARGS, "--launcher-keys", route, "--frames", "620",
               "--input", f"N200,{SAVE},N180")
        after = json.loads(slot.read_bytes())
        check(hashes(others) == unchanged, "Another slot changed")
        check(after["story"]["play_frames"] > before["story"]["play_frames"], f"Did not save {slot.name}")
        check(before["progress"] == after["progress"], f"Changed ledger on {slot.name}")
        for key in ("current", "chars", "zenie", "supplies", "equipment"):
            check(before["story"][key] == after["story"][key], f"Changed {key} on {slot.name}")
    print("PASS independent slots with 96 and 157 quests, postgame reserves and Snake Way", flush=True)

    def hero(d):
        return d["story"]["chars"][0]

    mutations = [
        (snake, lambda d: d["spawn"].__setitem__(0, 145)),
        (snake, lambda d: d.update(flag=False)),
        (snake, lambda d: d["story"].update(current=-1)),
        (early, lambda d: d["story"]["chars"].pop()),
        (late, lambda d: d["story"]["supplies"].pop()),
        (reserve, lambda d: hero(d)["rec"].update(hp=hero(d)["rec"]["max_hp"] + 1)),
        (reserve, lambda d: hero(d).update(sel=99)),
        (reserve, lambda d: hero(d)["skill_levels"].__setitem__(1, 3)),
        (reserve, lambda d: d["progress"]["storage"].append(999)),
        (reserve, lambda d: d["story"]["equipment"].append(-1)),
        (reserve, lambda d: d.update(schema=99)),
        (reserve, lambda d: d.update(assets="other")),
    ]
    for i, slot in enumerate(slots):
        for suffix, (base, edit) in zip(("", ".bak", ".checkpoint", ".checkpoint.bak"),
                                        mutations[4*i:4*i+4]):
            slot.with_name(slot.name + suffix).write_bytes(changed(base, edit))
    paths = list(root.iterdir())
    before = hashes(paths)
    report = launch(binary, profile, *ARGS, "--save-report")
    check(report.count(": invalid (") == len(mutations) and "checksum mismatch" not in report, report)
    launch(binary, profile, *ARGS, "--launcher-keys", CONTINUE, "--frames", "3", error="No valid recovery")
    check(hashes(paths) == before, "Rewrote a rejected generation")
    print("PASS 12 independently rejected mutations with recomputed checksums", flush=True)


def before_training(binary, out, source):
    profile = out / "early-third"
    slot = profile / "saves/legacy-one/slot1.sav"
    slot.parent.mkdir(parents=True)
    old = source.read_bytes()
    prior = json.loads(old)
    check(prior["room"] == "iii.snake_way" and len(prior["progress"]["quests"]) == 157
          and "legacy.earned_xp" not in prior["progress"]["events"], "Expected a pre-training crossing")
    slot.write_bytes(old)
    path = (INPUTS / "story-first-save.txt").read_text(encoding="ascii").strip()
    buttons = "N220,D19," + path.split(",D19,", 1)[1]
    script = out / "opening.txt"
    script.write_text(buttons, encoding="ascii")
    frames = sum(n for _, n in commands(buttons))
    launch(binary, profile, *ARGS, "--launcher-keys", CONTINUE, "--input-file", script,
           "--frames", str(frames))
    after = json.loads(slot.read_bytes())
    check(after["room"] == "iii.grand_kai" and after["progress"] == prior["progress"]
          and after["story"]["play_frames"] > prior["story"]["play_frames"]
          and slot.with_suffix(".sav.bak").read_bytes() == old, "Changed old outcomes or lost the crossing")
    original = slot.read_bytes()
    dump = out / "title"
    launch(binary, profile, *ARGS, "--launcher-keys", TITLE, "--input", SELECT + ",N340,D105,N165,U12,N50",
           "--frames", "1620", "--dump", dump, "--dump-every", "1620", "--size", "480x320")
    row = json.loads((dump / "state.jsonl").read_bytes().splitlines()[-1])
    check(row["field"]["area"] == "1-11" and slot.read_bytes() == original and source.read_bytes() == old,
          "Pre-training title Continue failed")
    print("PASS pre-training Snake Way through the mansion and title Continue", flush=True)


def compatibility(binary, out):
    profile = out / "compatibility"
    args = ("--campaign", "trilogy-lab", "--campaign-pack", PACK)
    launch(binary, profile, *args, "--launcher-keys", TITLE, "--input", f"{SELECT},N140,{SAVE}",
           "--frames", "1380")
    save = profile / "saves/trilogy/slot1.sav"
    original = save.read_bytes()
    copy = out / "import"
    base = copy / "base"
    shutil.copytree(CONTENT / "base", base)
    report = launch(binary, profile, *args, "--save-report", content=copy)
    check("slot1.sav: valid play_frames=" in report, report)
    pack = json.loads(PACK.read_bytes())
    pack["rooms"].reverse()
    reordered = out / "reordered.json"
    reordered.write_text(json.dumps(pack), encoding="utf8")
    launch(binary, profile, *args[:-1], reordered, "--launcher-keys", CONTINUE, "--frames", "3",
           error="invalid room definition")
    recording = out / "battle.wfr"
    launch(binary, profile, "--launcher-keys", "ArrowDown,Enter,Enter", "--input-file",
           INPUTS / "fight-first.txt", "--frames", "500", "--record", recording)
    playback = launch(binary, profile, "--replay", recording, content=copy)
    check("OK (500 frames" in playback, playback[:500])
    # Preserve the descriptor and file names. Change only one copied map.
    collision = base / "maps" / pack["rooms"][0]["map"] / "collision.json"
    collision.write_bytes(collision.read_bytes() + b"\n")
    report = launch(binary, profile, *args, "--save-report", content=copy)
    check("invalid (incompatible campaign assets" in report, report)
    launch(binary, profile, "--replay", recording, content=copy, error="different gameplay files")
    collision.unlink()
    launch(binary, profile, *args, "--save-report", content=copy, error="missing gameplay asset")
    check(save.read_bytes() == original, "Wrong content changed the saved game")
    print("PASS reordered descriptor, edited and missing collision file, 500-frame replay and refusal",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--before-training", type=Path, help="Older 157-quest Snake Way crossing")
    for name in ("mayor", "departure", "snake", "revisit", "classic"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    inputs = [a.mayor, a.departure, a.snake, a.revisit, a.classic]
    originals = hashes(inputs)
    folder = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r8-saves-"))
    print(folder, hashes([a.exe])[0], flush=True)
    classic(a.exe, folder, a.classic)
    campaign(a.exe, folder, inputs[:4])
    if a.before_training:
        before_training(a.exe, folder, a.before_training)
    compatibility(a.exe, folder)
    check(hashes(inputs) == originals, "Original inputs changed")
