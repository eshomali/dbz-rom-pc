"""Staged optional Legacy I quests on the original standalone US image."""

import argparse
import json
from pathlib import Path

from tests import source_cast_one as cast, source_one as cold
from tests.source_quests_one import exchange, location, place, play, progress
from tests.source_scenes_one import FIELD, TALK
from tools.audit import r3_dialogue
from tools.inventory.rom import Invalid, KNOWN, read_image, require


SKILLS, SELECTED, EGG = 0x0300004D, 0x030007B1, 0x0300004E + 26
BASE = 0xCF, 3, 0, 0


def check(game, expected=BASE, egg=0, skills=1, selected=0):
    require(progress(game) == expected and game.u8(EGG) == egg
            and game.u8(SKILLS) == skills and game.u8(SELECTED) == selected
            and game.u32(0x03003B64) == FIELD, f"Unexpected state at frame {game.frame}")


def reward(record, task, quest, gain):
    messages, changes = record["messages"], record["changes"]
    require(len(changes) == 3, "Missing or repeated reward")
    start, tasks, quests, xp, follower = changes[0]
    require(start == messages[0]["frame"] and not tasks & (1 << task)
            and not quests & (1 << quest), "Wrong initial conversation state")
    tasks |= 1 << task
    quests |= 1 << quest
    require(changes[1] == (messages[-1]["until"], tasks, quests, xp, follower)
            and changes[2][0] > changes[1][0] and changes[2][1:] == (tasks, quests, xp+gain, follower),
            "Wrong completion, timing or payout")


def egg_run(game, rom, groups):
    def visit(at):
        place(game, rom, 4, at)
        play(game, "N8,U3,N3")

    def talk(entry):
        return exchange(game, rom, groups, [(4, 62, entry)])

    visit((1000, 472))
    before = talk(0)
    reminder = talk(6)
    check(game)
    visit((928, 40))
    check(game)
    game.step("A")
    require(game.u32(0x03003B64) == 0x03000864, "Missing egg acquisition message")
    play(game, "N3,X24,N4")
    picked = 0x8CF, 3, 0, 0
    check(game, picked, egg=1)

    visit((1000, 472))
    # Walk away with the egg before returning to speak.
    play(game, "D16,N6")
    require(location(game) == (4, 1000, 488), "Could not leave the hand-in")
    check(game, picked, egg=1)
    play(game, "U18,N3")
    delivery = talk(8)
    reward(delivery, 12, 6, 350)
    done = 0x18CF, 0x43, 350, 0
    check(game, done)
    repeat = talk(10)
    check(game, done)
    visit((928, 40))
    play(game, "A2,N32")
    check(game, done)
    return [before, reminder, delivery, repeat]


def meetings(game, rom, groups, reverse):
    players = [(216, 79, 14, 10), (232, 63, 15, 7)]
    if reverse:
        players.reverse()
    place(game, rom, 5, (players[0][0], 280))
    play(game, "N8,U3,N3")
    check(game)
    tasks, quests, xp, _ = BASE
    rows = []
    for i, (x, group, quest, repeat) in enumerate(players):
        if i:
            play(game, "L16,U2,N3" if reverse else "R16,U2,N3")
        require(location(game) == (5, x, 280), "Wrong room 5 approach")
        check(game, (tasks, quests, xp, 0))
        first = exchange(game, rom, groups, [(5, group, 0)])
        reward(first, quest+10, quest, 500)
        tasks |= 1 << (quest+10)
        quests |= 1 << quest
        xp += 500
        check(game, (tasks, quests, xp, 0))
        again = exchange(game, rom, groups, [(5, group, repeat)])
        check(game, (tasks, quests, xp, 0))
        rows.extend((first, again))
    return rows


def lesson(game, rom, groups):
    # The last staged point is outside the door. Walk in normally.
    place(game, rom, 5, (1112, 120))
    play(game, "N8,U24")
    require(location(game) == (6, 80, 136), "Wrong lesson room entrance")
    play(game, "N8,U8,R56,U72,l2,N8")
    require(location(game) == (6, 136, 64), "Wrong upper walking limit")
    check(game)
    play(game, "D16,U24,r1,U4")
    require(location(game) == (6, 136, 56), "Wrong lesson flight")
    check(game)
    game.step()
    done = 0xCF | (1 << 111), 3 | (1 << 71), 0, 0
    require(progress(game) == done and game.u8(SKILLS) == 5
            and game.u32(0x03003B64) == TALK and cold.active_line(game, rom, groups) == (78, 28, 28, 106),
            "Skill was not unlocked at the start of the lesson")
    trigger = game.frame
    record = exchange(game, rom, groups, [(6, 78, 28)])
    play(game, "D16,U16,N16")
    require(location(game) == (6, 136, 56), "Missed repeated zone entry")
    check(game, done, skills=5)
    play(game, "D16,r2,N32")
    for slot in (2, 0):
        play(game, "l2,N20")
        check(game, done, skills=5, selected=slot)
    return dict(trigger=trigger, dialogue=record)


def audit(rom, core=cold.DEFAULT):
    groups = r3_dialogue.validate(r3_dialogue.encode(rom))
    with cast.Game(rom, core) as game:
        require(KNOWN.get(game.source) == "legacy1", "Use the standalone US Legacy I image")
        start = cast.approach(game)
        cases = {}
        for name, run, args in [("egg", egg_run, ()), ("14-15", meetings, (False,)),
                                ("15-14", meetings, (True,)), ("lesson", lesson, ())]:
            game.restore(start)
            check(game)
            cases[name] = run(game, rom, groups, *args)
    return dict(image=game.source, core=game.digest, staged=True, runs=cases,
                summary=dict(staged=True, egg_xp=350, meeting_orders=2, xp_each=500,
                             repeat_xp=0, skill_slots=[0, 2, 0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--core", type=Path, default=cold.DEFAULT)
    parser.add_argument("--details", action="store_true", help="Include private branch observations")
    args = parser.parse_args()
    try:
        result = audit(read_image(args.image)[2], args.core)
        print(json.dumps(result if args.details else result["summary"]))
    except (Invalid, RuntimeError) as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot open the local image or libretro core")


if __name__ == "__main__":
    main()
