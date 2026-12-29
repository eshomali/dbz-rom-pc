"""One fresh Windows campaign, including all losses, the credits and deferred rewards."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from campaign import CONTENT, CONTINUE, EXE, QUICK, ROOT, SAVE, check
from journal import receipts
from legacy_one import ARGS, read
from r4_replay import digest, private
from r5_ledger_play import segment
from r5_native import CASES
from r6_journal import EXPECTED, TEAM, verify
from replay_trace import Trace, commands, test_binary

SLOT = Path("saves/legacy-one/slot1.sav")
# End each recording on the pad that feeds the next one. No reference
# saves enter the run. In particular 001, 008 and 014 have later detours.
ROUTE = (
    (0, 611879, (8, 1), 11560),
    (1, 46478, (8, 41), 12365),
    (2, 136260, (4, 1), 16665),
    (8, 208744, (9, 1), 21390),
    (9, 70809, (10, 30), 22005),
    (10, 602620, (15, 1), 34990),
    (11, 141726, (15, 1), 36900),
    (12, 108125, (18, 1), 39705),
    (13, 448618, (10, 1), 61235),
    (14, 21712, (8, 1), 61235),
    (17, 196132, (20, 1), 83040),
    (19, 105688, (14, 1), 83060),
    (999, 24319, (4, 1), 83060),
)


def launch(profile, *args):
    result = subprocess.run(
        [EXE, "--headless", "--content", CONTENT, "--data", profile, "--no-mods", *ARGS, *args],
        env={k: v for k, v in os.environ.items() if not k.startswith("WF_")},
        cwd=ROOT, capture_output=True, timeout=600)
    check(result.returncode == 0, result.stderr[-500:])
    return result.stdout + result.stderr


def play(out, name, text, menu=CONTINUE):
    script = out / f"{name}.txt"
    frames = sum(n for _, n in commands(text))
    script.write_text(text, encoding="ascii")
    log = launch(out / "profile", "--launcher-keys", menu, "--input-file", script,
                 "--frames", str(frames), "--dump", out / str(name), "--dump-every", "900")
    check(f"{frames} steps (".encode() in log, f"Stopped early in {name}")
    (out / f"{name}.log").write_bytes(log)
    return frames


def checkpoint(out, name, room):
    slot = out / "profile" / SLOT
    doc = read(slot, room)
    (out / f"{name}.sav").write_bytes(slot.read_bytes())
    return doc


def opening(out, controls):
    frames = play(out, "opening", controls.read_text("ascii").strip(), QUICK)
    cp = out / "profile" / SLOT.with_suffix(".sav.checkpoint")
    before = digest(cp)
    launch(out / "profile", "--recover-slot", "1")
    doc = checkpoint(out, "opening", "iii.snake_way")
    check(digest(out / "profile" / SLOT) == before, "Wrong crossing")
    chars = doc["story"]["chars"]
    check([chars[i]["rec"]["xp"] for i in TEAM] == [17704, 15345, 13586, 15178, 13607]
          and doc["story"]["zenie"] == 915 and doc["story"]["equipment"] == [1]
          and len(doc["progress"]["quests"]) == 141 and not receipts(doc), "Wrong main route")
    return frames, doc


def check_pad(doc, previous, n, wallet):
    story = doc["story"]
    check(story["play_frames"] > previous["story"]["play_frames"], f"No progress at {n}")
    check(story["zenie"] == wallet, f"Money drift at {n}")
    check(doc["progress"]["quests"] == previous["progress"]["quests"]
          and not receipts(doc), f"Changed Legacy claims in III at {n}")
    check(("iii.credits" in doc["progress"]["events"]) == (n == 999), "Credits timing")
    if n in (19, 999):
        check([c["rec"]["level"] for c in story["chars"][:5]] == [176, 165, 126, 111, 155],
              "Wrong ending levels")
        check(doc["chapter"] == ("III  Epilogue" if n == 999 else "III  Free travel"), "Wrong ending")
    return [c["rec"]["level"] for c in story["chars"][:5]]


def inspect_trace(folder, n, duration):
    """Measure the linked attempt, including failed fights and the ending."""
    bounds = {}
    for i, (branch, kind, first, last, actor, _) in enumerate(CASES):
        if branch == 14 and last > 21712:
            # The campaign saves before this encounter and plays it on
            # Continue. The independent R5 case remained on the earlier leg.
            branch, first, last = 17, 5418, 7407
        if branch == n:
            bounds[first] = (i, kind, actor, "in")
            bounds[last] = (i, kind, actor, "out")
    seen = {}
    opponents = set()
    prior = None
    returns = 0
    losses = []
    change = []
    with (folder / "trace.jsonl").open("rb") as file:
        for frame, line in enumerate(file, 1):
            row = json.loads(line)
            check(row["frame"] == frame, "Missing play frames")
            player = row["player"]
            check(not any(row["supplies"][j] for j in (22, 38))
                  and not {66, 135}.intersection(row["equipment"]), "Review excluded inventory")
            if frame in bounds:
                idx, kind, actor, tag = bounds[frame]
                check(player and row["current"] == actor, f"Wrong actor for phase {idx}")
                if tag == "in":
                    opponents.clear()
                hit = seen.setdefault(idx, dict(kind=kind, actor=actor, branch=n))
                hit[tag] = [frame, *player[2:4], *player[6:8]]
            if row["enemies"]:
                opponents.update(enemy[1] for enemy in row["enemies"])
            if frame in bounds and tag == "out":
                check(kind in opponents, f"Missing enemy type {kind} in phase {idx}")
            if prior:
                if row["menu"] == "Title" and prior["menu"] != "Title":
                    returns += 1
                if player and player[2] == 0 and prior["player"] and prior["player"][2] > 0:
                    losses.append([frame, row["current"], row["area"]])
                if row["zenie"] < prior["zenie"] and row["menu"]:
                    change.append([frame, row["menu"], row["zenie"] - prior["zenie"]])
            prior = row
    check(prior and prior["frame"] == duration and len(seen) * 2 == len(bounds), "Incomplete trace")
    if n == 999:
        check(prior["menu"] == "Title", "Credits did not return to title")
    check(returns == len(losses) + int(n == 999), f"KO or Continue mismatch at {n}")
    return dict(rounds=seen, losses=losses, titles=returns, debits=change)


def replay(out, binary):
    # Cold replay from the earned crossing. Feed each subsequent Continue
    # the observer's own latest pad, never a reference run's starting slot.
    proof = {}
    seed = out / "opening.sav"
    with patch.dict(os.environ, {"WF_MUSEUM": "1"}):
        for flag in ("WF_MUSEUM_PILOT", "WF_R4_PIXELS", "WF_R5_IMPACTS"):
            os.environ.pop(flag, None)
        for n, duration, _, _ in ROUTE:
            folder = out / "observer" / str(n)
            inputs = (out / f"{n}.txt").read_text("ascii").split(",")
            with Trace(folder, seed, binary) as t:
                for j in range(0, len(inputs), 12000):
                    t.play(",".join(inputs[j:j + 12000]))
            seed = folder / SLOT
            check(digest(seed) == digest(out / f"{n}.sav"), f"Observer and release disagree at {n}")
            proof[n] = inspect_trace(folder, n, duration)
            proof[n]["save"] = digest(seed)
    with Trace(out / "observer" / "return", seed, binary) as t:
        t.play((out / "return.txt").read_text("ascii"))
    check(digest(t.directory / SLOT) == digest(out / "return.sav"), "Mismatch on the island")
    summarize(out, proof)


def summarize(out, proof):
    losses = Counter(fighter for part in proof.values() for _, fighter, _ in part["losses"])
    check(losses == {0: 3, 1: 1, 2: 16, 4: 1}, f"Changed defeat count {losses}")
    check(sum(x["titles"] for x in proof.values()) == 22, "Unexpected recovery count")
    check(sum(len(x["rounds"]) for x in proof.values()) == len(CASES), "Unobserved phase")
    check([entry for part in proof.values() for entry in part["debits"]] ==
          [[255191, "Shop", -1000], [255234, "Shop", -1000]], "Changed shop spending")
    (out / "proof.json").write_text(json.dumps(proof, indent=2), encoding="ascii")
    print("Matched", len(proof), "slots and", len(CASES), "combat windows. Losses", losses)


def revisit(out, binary, *, field_checks=False):
    # The input generator reads a disposable copy. The actual release plays
    # those inputs from its own profile without opening the copy.
    original = out / "profile" / SLOT
    original_hash = digest(original)
    seed = out / "plan" / SLOT
    seed.parent.mkdir(parents=True)
    seed.write_bytes(original.read_bytes())
    env = {k: v for k, v in os.environ.items() if not k.startswith("WF_")}
    env.update(WF_R6_JOURNAL="1", WF_R6_EPILOGUE=str(out / "plan"))
    if field_checks:
        env["WF_R7_ROAM"] = "1"
    logfile = out / "generator.log"
    with logfile.open("wb") as log:
        subprocess.run([binary, "--exact", "legacy_test::optional::earned_return", "--ignored",
                        "--nocapture", "--test-threads=1"], env=env, cwd=ROOT, check=True,
                       stdout=log, stderr=subprocess.STDOUT, timeout=600)
    report = logfile.read_text("utf8")
    row, _ = verify(report, True)
    if field_checks:
        check(report.count("R7 physical ") == 43 and report.count("R7 field branch ") == 47,
              "Missing ordinary or guided contact")
        check("R7 four patrol victories and tower exchange" in report and "R7 on foot 211" in report,
              "Missing tower or lobby interaction")
        check("R7 overlapping chords leave both pickups intact" in report,
              "Missing overlapping contact and stat capsule")
        check("R7 party opened city wall before guest" in report,
              "Missing party-first wall check")
        check("R7 guest walked 56 destinations" in report and
              all(f"R7 guest walked city gate at {level}" in report for level in (40, 50)),
              "Missing guest travel or city wall check")
    check(digest(original) == original_hash, "Generator touched release profile")
    frames = play(out, "return", (out / "plan/return.txt").read_text("ascii"))
    doc = checkpoint(out, "return", "i.area.00")
    if field_checks:
        check("ii.field.67" in doc["progress"]["events"], "Lost party switch at the guest finale")
    chars = doc["story"]["chars"]
    check(len(doc["progress"]["quests"]) == 166 and set(doc["progress"]["quests"].values()) == {"complete"}
          and receipts(doc) == EXPECTED and "iii.credits" in doc["progress"]["events"]
          and doc["story"]["zenie"] == row["z"]
          and [chars[i]["rec"]["xp"] for i in TEAM] == row["xp"]
          and [chars[i]["rec"]["points"] for i in TEAM] == row["points"], "Unpaid or duplicate objective")
    play(out, "reload", "N195," + SAVE + ",N190")
    again = read(original, "i.area.00")
    check(again["story"]["play_frames"] > doc["story"]["play_frames"] and again["progress"] == doc["progress"]
          and all(again["story"][k] == doc["story"][k] for k in ("chars", "zenie", "supplies", "equipment")),
          "Reload lost earned rewards")
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opening", type=Path, help="Private first-attempt controls")
    parser.add_argument("branch", type=Path, help="Private runNNN controller directories")
    parser.add_argument("ending", type=Path, help="Private R3 ending journey directory")
    parser.add_argument("--exe", type=Path, help="Test binary for generating revisit inputs")
    a = parser.parse_args()
    out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r6-continuous-"))
    print(out, flush=True)
    binary = (a.exe or test_binary()).resolve(strict=True)
    total, previous = opening(out, private(a.opening))
    for n, end, (world, area), balance in ROUTE:
        src = private(a.ending if n == 999 else a.branch / f"run{n:03}")
        frames = play(out, n, segment(src, 0, end))
        check(frames == end, "Truncated controls")
        total += frames
        doc = checkpoint(out, n, f"iii.field.{world}.{area}.1")
        print(n, total, check_pad(doc, previous, n, balance), balance, flush=True)
        previous = doc
    print("Through title", total, "revisit", revisit(out, binary), "release", digest(EXE))
    replay(out, binary)


if __name__ == "__main__":
    main()
