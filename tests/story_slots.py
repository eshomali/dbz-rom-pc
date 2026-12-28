"""Replay two archived, unmodified pre-hunt Windows saves in isolated profiles."""
import argparse
from datetime import datetime
from pathlib import Path

from campaign import CONTINUE, ROOT, SAVE, check, hashes
from legacy_one import play, read


def check_slots(early, late):
    cases = [(early, "ii.area.091", "ii.mayor"), (late, "ii.area.263", "ii.depart")]
    paths = [src.resolve(strict=True) for src, _, _ in cases]
    check(all(p.is_relative_to(ROOT / "checks") for p in paths), "Use isolated test slots under checks")
    original = hashes(paths)
    out = ROOT / "checks" / ("story-slots-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    for src, room, active in cases:
        before = read(src, room)
        progress = before["progress"]
        check(progress["quests"][active] == "active" and "ii.timeline" not in progress["events"],
              f"Expected a pre-hunt {active} slot")
        profile = out / active / "profile"
        slot = profile / "saves/legacy-one/slot1.sav"
        slot.parent.mkdir(parents=True)
        slot.write_bytes(src.read_bytes())
        play(profile, "continue", CONTINUE, f"N200,{SAVE},N185", 100)
        after = read(slot, room)
        check(after["progress"] == progress and after["expansion"] == before["expansion"],
              "Replayed or changed a historical outcome")
        check(after["story"]["play_frames"] > before["story"]["play_frames"], "Did not save")
        check(slot.with_suffix(".sav.bak").read_bytes() == src.read_bytes(), "Wrong backup generation")
        print(f'Passed {active} with {len(progress["quests"])} quests', flush=True)
    check(hashes(paths) == original, "Changed the archive")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mayor", type=Path)
    parser.add_argument("departure", type=Path)
    args = parser.parse_args()
    check_slots(args.mayor, args.departure)
