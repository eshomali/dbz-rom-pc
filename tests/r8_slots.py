"""Play and re-save three different earned parties in one Windows profile."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import tempfile

from campaign import EXE, ROOT, SAVE, check
from legacy_one import read
from r4_replay import digest, private
from r8_storage import play, sibling


# From the status page, allocate one strength point to Gohan. Move to
# equipment with the right shoulder and unequip his outfit without dropping it.
STATUS = "N170,S3,N80,A3,N40,"
ACTIONS = (
    ("ii.area.091", STATUS + "R3,N32,A3,N60,r3,N70,r3,N70,A3,N55,A3,N55,A3,N55,B3,N80"),
    ("iii.field.9.1.1", "N170,l3,N15"),  # Goten selects the next technique.
    ("i.area.00", STATUS + "D3,N22,D3,N22,R3,N32,A3,N60,B3,N80"),  # Goku adds endurance.
)


def leader(doc):
    story = doc["story"]
    return story["chars"][story["current"]]


def expected(before, index):
    doc = deepcopy(before)
    actor = leader(doc)
    if index == 1:
        actor["sel"] = 1
    else:
        actor["rec"]["points"] -= 1
        actor["rec"]["str_" if index == 0 else "end"] += 1
        if index == 0:
            actor["equip"][0] = 0
    return doc


def verify(before, after, target):
    check(after["story"]["play_frames"] > before["story"]["play_frames"], "Clock did not advance")
    for key in ("play_frames", "lf_bias"):
        target["story"][key] = after["story"][key]
    check(target == after, f"Unexpected save change in {after['room']}")


def differences(docs):
    check([len(d["progress"]["quests"]) for d in docs] == [96, 141, 166], "Wrong progress")
    for name in ("play_frames", "zenie", "equipment", "supplies"):
        check(len({json.dumps(d["story"][name]) for d in docs}) == 3, f"Expected three values for {name}")
    players = list(map(leader, docs))
    for name in ("equip", "skill_levels"):
        check(len({tuple(p[name]) for p in players}) == 3, f"Expected three values for {name}")
    for name in ("str_", "pow", "end", "points"):
        check(len({p["rec"][name] for p in players}) == 3, f"Expected three values for {name}")
    check([p["skills"][p["sel"]] for p in players] == [7, 20, 14], "Selected move changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("mayor", "goten", "revisit"):
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    sources = list(map(private, (args.mayor, args.goten, args.revisit)))
    originals = [digest(p) for p in sources]
    root = private(Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r8-slots-")))
    print(root, digest(EXE), flush=True)
    folder = root / "saves/legacy-one"
    folder.mkdir(parents=True)
    slots = [folder / f"slot{i}.sav" for i in range(1, 4)]
    for slot, source in zip(slots, sources):
        slot.write_bytes(source.read_bytes())
    try:
        for first in (True, False):
            for i, (slot, (room, action)) in enumerate(zip(slots, ACTIONS)):
                before = read(slot, room)
                old = slot.read_bytes()
                others = [p for p in folder.glob("slot*.sav*") if not p.name.startswith(slot.name)]
                untouched = {p: digest(p) for p in others}
                menu = "Enter," + "ArrowDown," * (i + 1) + "Enter"
                play(EXE, root, menu, (action if first else "N170") + "," + SAVE + ",N120")
                after = read(slot, room)
                verify(before, after, expected(before, i) if first else deepcopy(before))
                check(sibling(slot, ".bak").read_bytes() == old, f"Wrong backup for {slot.name}")
                check(all(digest(p) == h for p, h in untouched.items()), "Another slot changed")
                print("PASS", slot.name, room, "changed" if first else "preserved", flush=True)
            differences([read(p, room) for p, (room, _) in zip(slots, ACTIONS)])
    finally:
        check([digest(p) for p in sources] == originals, "Input changed")


if __name__ == "__main__":
    main()
