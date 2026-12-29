"""Read-only observers and checks for the standalone US Legacy II engine.

The input-only opening has its own file. Isolated late-area experiments must
identify their staged prerequisites. None count as earned story progression.
"""
from collections import Counter
import hashlib
from itertools import groupby
import json
from pathlib import Path

from tools.inventory.legacy2 import AREAS
from tools.inventory.rom import BUS, Invalid, KNOWN, require

SPECIAL = 0x3B8140


def flags(game):
    bits = game.read(0x03000F44, 43)
    return [i for i in range(340) if bits[i // 8] & 1 << (i % 8)]


def area(game):
    offset = game.u32(0x03002084) - BUS - AREAS
    require(0 <= offset < 327 * 56 and offset % 56 == 0, "bad ALFE field pointer")
    return offset // 56


def observe(game, label):
    leader = game.u8(0x03000E90)
    player = game.u32(0x03001FA8)
    result = dict(label=label, frame=game.frame, area=area(game), leader=leader,
                  hp=game.u16(0x03000E9C), xp=game.u32(0x03000EAC), flags=flags(game),
                  control=game.u32(0x0300208C), hud=bool(game.u8(0x03000E91) & 2),
                  xy=[int.from_bytes(game.read(player + j, 4), "little", signed=True) >> 8
                      for j in (0x158, 0x15C)])
    if result["area"] == 14:
        actor = game.u32(0x03001128 + 4 * 4)
        require(game.u32(actor) == 0x080252A4, "unexpected duel actor")
        result["opponent"] = game.u32(actor + 0x188)
    return result


COLD = (
    # Name, frame, area, leader, Gohan XP, control, HUD and flags of interest.
    ("flight", 12141, 4, 3, 40, 1, True, [0, 1]),
    ("bedroom", 18464, 19, 0, 40, 0, True, [*range(3)]),
    ("book", 20374, 20, 0, 40, 0, True, [*range(5)]),
    ("refused", 27435, 8, 0, 40, 1, True, [*range(8), 272]),
    ("duel", 28897, 14, 0, 40, 1, True, [*range(8), 272]),
    ("victory", 29449, 14, 0, 40, 1, True, [*range(8), 272]),
    ("awake", 30425, 19, 0, 60, 0, False, [*range(8), 9, 10, 272]),
    ("return", 36447, 8, 0, 60, 1, True, [*range(8), 9, 11, 272]),
    ("crossed", 36671, 10, 0, 60, 1, True, [*range(8), 9, 11, 272, 273]),
    ("hill", 41599, 11, 0, 60, 1, True, [*range(10), 11, 12, 272, 273]),
    ("wild", 43815, 12, 0, 60, 1, True, [*range(10), 11, 12, 28, 272, 273]),
)


def check_cold(proof):
    rows = proof["rows"]
    require(proof["mode"] == "cold" and len(rows) == len(COLD), "missing cold ALFE checks")
    for row, expected in zip(rows, COLD):
        require(tuple(row[k] for k in ("label", "frame", "area", "leader", "xp", "control", "hud", "flags"))
                == expected, f'ALFE opening differs at {expected[0]}')
    require(rows[3]["xy"] == [353, 128] and rows[7]["xy"] == [354, 128], "wrong ALFE gate")
    require(rows[4]["opponent"] == 130 and rows[5]["opponent"] == 0
            and rows[4]["hp"] == rows[5]["hp"] == 85, "ALFE duel differs")
    return dict(checkpoints=len(rows), frames=rows[-1]["frame"], gate=273, earned_levels=[1, 2],
                fight_frames=rows[5]["frame"] - rows[4]["frame"], last_area=rows[-1]["area"])


def _message(image, at):
    """Read one ALFE compressed message into a bounded, ephemeral buffer.

    The ARM reader at file offset 0x7FD6BC consumes little-endian words,
    high bit first. Both dialogue handlers allocate 2,048 payload bytes.
    """
    bits = count = 0
    width, base, offset_bits, distance = 8, 0, 8, 1
    data = bytearray()

    def read(n):
        nonlocal bits, count, at
        require(0 < n <= 24, "bad ALFE field size")
        if count < n:
            bits = bits << 32 | image.word(at)
            count += 32
            at += 4
        count -= n
        value = bits >> count
        bits &= (1 << count) - 1
        return value

    def variable():
        size = 1
        for _ in range(12):
            size = (size << 1) | read(1)
            if not read(1):
                return size
        raise Invalid("ALFE reference too long")

    for _ in range(4096):
        if read(1):
            data.append((read(width) + base) & 255)
        elif not read(1):
            if read(1):
                small = read(4)
                if small == 0:
                    if read(1):
                        while True:
                            require(len(data) + 256 <= 2048, "ALFE literal block too large")
                            data.extend(read(8) for _ in range(256))
                            if not read(1):
                                break
                    else:
                        width = 7 + read(1)
                        base = read(8) if width == 7 else 0
                elif small == 1:
                    data.append(0)
                else:
                    require(small - 1 <= len(data), "bad ALFE single-byte reference")
                    data.append(data[1 - small])
            else:
                short = read(7)
                length = read(2)
                if short:
                    distance = short
                    require(distance <= len(data), "bad ALFE short reference")
                    for _ in range(length + 2):
                        data.append(data[-distance])
                elif length:
                    offset_bits = read(length + 3)
                else:
                    require(data and data[-1] == 0, "unterminated ALFE dialogue")
                    return bytes(data)
        else:
            group = variable()
            if group == 2:
                length = variable()
            else:
                distance = ((group - 3) << offset_bits) | read(offset_bits)
                length = variable()
                length += (3 if distance >= 65536 else 2 if distance >= 0x37FF
                           else 1 if distance >= 0x27F else 4 if distance <= 127 else 0)
            require(0 < distance <= len(data) and len(data) + length <= 2048, "bad ALFE reference")
            for _ in range(length):
                data.append(data[-distance])
        require(len(data) <= 2048, "ALFE message too large")
    raise Invalid("ALFE message exhausted command limit")


def dialogue(image, lists):
    """Decode each distinct source header once. Retain counts, never text."""
    counts, sizes, seen = Counter(), Counter(), set()
    for event in lists:
        for step in event["steps"] + event["detached"]:
            at, kind = step["header"], step["kind"]
            if at in seen or kind not in ("text", "compressed", "format", "compressed_format"):
                continue
            seen.add(at)
            if kind in ("text", "format"):
                start = at + 4 if kind == "text" else image.pointer(at + 4)
                end = image.data.find(b"\0", start, start + 2048)
                require(end >= start, "unbounded ALFE message")
                size = end - start + 1
            else:
                msg = _message(image, at + (4 if kind == "compressed" else 8))
                require(b"\0" not in msg[:-1], "embedded ALFE message terminator")
                size = len(msg)
            counts[kind] += 1
            sizes[kind] += size
    require(counts == dict(text=1064, compressed=880, format=41, compressed_format=52)
            and sizes == dict(text=42199, compressed=125832, format=1941, compressed_format=6605),
            "incomplete ALFE source dialogue")
    return dict(headers=counts, bytes_with_terminators=sizes)


def _matches(image, messages, pairs):
    require([(x[0], x[1]) for x in messages] == pairs, "missing ALFE message observations")
    for base, cursor, digest in messages:
        header = image.pointer(base + (cursor - 1) * 4)
        require(image.byte(header + 2) == 2 and
                hashlib.sha256(_message(image, header + 4)).hexdigest() == digest,
                "inconsistent ALFE dialogue buffer")


def _order(rows, caller, last, leader):
    require(rows and all(a[0] < b[0] for a, b in zip(rows, rows[1:])), "unordered ALFE observations")
    require(all(row[4] == 1 and row[5] == leader for row in rows), "inactive or changed ALFE actor")
    require([pair for pair, _ in groupby((r[1], r[2]) for r in rows)] ==
            [(caller, i) for i in range(1, last + 1)] + [(SPECIAL, i) for i in range(1, 27)],
            "missing ALFE cursor or redirect")
    require(not rows[0][6] and all(row[6] for row in rows if row[1] == SPECIAL)
            and not any(r[6] for r in rows if r[1] == caller and r[2] < last)
            and all(not a[6] or b[6] for a, b in zip(rows, rows[1:])),
            "flag 196 differs at ALFE redirect")


def _ending(image, case, main):
    i, leader, caller, last, address, xy = (
        (261, 0, 0x3DD044, 88, 0x03007CC8, [760, 444]) if main else
        (67, 5, 0x3C4E98, 29, 0x03007D50, [429, 1080]))
    initial = case["initial"]
    expected = [0, 1, 195] if main else [0, 1, 195, 302, 303, 305, 306]
    require(initial["area"] == i and initial["leader"] == leader and initial["flags"] == expected
            and initial["xy"] == xy and case["address"] == address
            and case["leader_xp"] == image.word(0x1D9834 + 49 * 4), "wrong ALFE ending setup")
    rows = case["rows"]
    _order(rows, caller, last, leader)
    require(rows[0][3] == i and rows[0][0] > initial["frame"]
            and rows[-1][0] - rows[0][0] + 1 == case["frames"]
            and [area for area, _ in groupby(x[3] for x in rows if x[1] == SPECIAL)]
            == [7 if main else 77, 167, 1, 145], "wrong ALFE ending areas")
    redirect = image.pointer(caller + 4 * last)
    require(image.byte(redirect + 2) == 5 and image.pointer(redirect + 4) == SPECIAL,
            "wrong ALFE redirect address")
    targets = []
    for event, end in [(caller, last), (SPECIAL, 26)]:
        for cursor in range(1, end + 1):
            if image.byte(image.pointer(event + (cursor - 1) * 4) + 2) == 2:
                targets.append((event, cursor))
    _matches(image, case["messages"], targets)
    credits = ("d484bc683854c7dc680085452623d7d5a44005f61384c6de2a176e3ec8dabae6" if main else
               "c0ab202bbc7a6e28cc0abc87915f4448c3aa5cb7d54b19d7675fd624f2ece32d")
    require(case["credits"] == credits and case["final"] == [145, 0, sorted(expected + [196])]
            and case["title"] == "1038d3b2c61693908d3f1665e162fa822d0c88e415a5d2ded54910fd2bc68bf1",
            "ALFE credits or return to title differs")
    return dict(caller=caller, source_area=i, dispatch=last + 1, post_credit_steps=26,
                matched_buffers=len(targets), frames=case["frames"], returned_to_title=True)


def check_staged(image, proof):
    require(proof["mode"] == "volatile" and proof["cold_flight"] == COLD[0][1],
            "ALFE probes must be identified as staged")
    require(proof["database"] == dict(states=[[150, True], [150, False], [150, True]],
            screen="97fd51fe2a2ad11a4fb034bf7617511490540a112915bc5a184afd682baa8889"),
            "ALFE terminal differs")
    require(len(proof["roshi"]) == len(proof["generator"]) == 3, "incomplete ALFE branches")
    for i, test in enumerate(proof["roshi"]):
        require(test["slot"] == i and test["base"] == 0x3E3A8C and test["active"] == 1
                and (test["old"], test["new"]) == (0x41, 0x45)
                and test["flags"] == [0, 1, 215 + i], "wrong ALFE lesson")
        _matches(image, [test["message"]], [(0x3E3A8C, 4 + 6 * i)])
        poses = test["poses"]
        require([(p["motion"], p["dy"]) for p in poses] ==
                [(0x03001F64, 0), (0x03001F6C, (12, 0, 12)[i])]
                and poses[0]["digest"] != poses[1]["digest"], "missing ALFE charged animation")
    for i, test in enumerate(proof["generator"]):
        delivered = [0, 1] + ([93] if i == 2 else []) + list(range(117, 118 + i))
        require(test["got"] == test["held"] == [0, 1, 114 + i] and test["delivered"] == delivered
                and test["blast"] == [[1, 2], [0, 0], [1, 2]], "wrong ALFE generator branch")
    require(proof["controls"] == [[["A10", state, 248, 330, True],
                                  ["D1N2D19", 0x03001F48, 248, 375, True],
                                  ["L20", 0x03001F44, 224, 330, True],
                                  ["S2N25", 0x03001F64, 248, 330, False]]
                                 for state in (0x03001F84, 0x03001F64)],
            "ALFE movement or action differs while carrying")
    return dict(earned=False, database="enemy statistics", lessons=3, deliveries=3,
                main=_ending(image, proof["main"], True),
                alternate=_ending(image, proof["alternate"], False))


def audit(image, cold, staged):
    """Validate two separate local reports against their verified source."""
    a, b = (data if isinstance(data, dict) else json.loads(Path(data).read_bytes())
            for data in (cold, staged))
    digest = hashlib.sha1(image.data, usedforsecurity=False).hexdigest()
    require(KNOWN.get(digest) == "legacy2" and a["source"] == b["source"] == digest
            and len(a["core"]) == 64 and a["core"] == b["core"], "wrong ALFE source or core")
    require(image.word(0x1D9838) == 50 and image.word(0x1D983C) > 60,
            "ALFE gate threshold changed")
    return dict(core=a["core"], cold=check_cold(a), staged=check_staged(image, b))
