"""Replay the Legacy II opening using buttons only, or run separate staged probes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.audit.cartridge import Game
from tools.inventory.rom import BUS, read_image, require
from tools.audit import r3_source_ii as source


def buttons(game, sequence):
    for token in sequence.split():
        require(re.fullmatch(r"(?:[A-Za-z]+[1-9]\d*)+(?:\*[1-9]\d*)?", token), "bad button sequence")
        group, _, count = token.partition("*")
        for _ in range(int(count or 1)):
            for key, duration in re.findall(r"([A-Za-z]+)(\d+)", group):
                game.step("" if key == "N" else key, int(duration))


def flight(game):
    """Play through both training rocks and activate the flight pad."""
    require(game.frame == 0, "start from a fresh cold boot")
    buttons(game, """
        S3N5*96 A4N4*286 N15U1N2U42L30N3 A4N4*45 D9L5N2 A4N4*80 N120U18R18N20L3
        A4N4*36 U1N2U60N6 A4N4*35 U1N2U70N12R23U4 B5N8*5 N48 A4N4*340 U26L22N4
        A4N4*35 U1N2U88R38U1N2U70U1N2U45N7L47U1N2U45N8R33U1N2U45N8U32L22
        A4N4*348 N18L18U8N30A1N55 A4N4*35 N16U75D12A3N80
    """)
    require(game.frame == 12141 and game.read(0x03002080, 3) == bytes((1, 5, 1))
            and game.u8(0x03000E90) == 3 and game.u8(0x03000F44) == 3, "training flight differs")


# The first visit to the mountain gate is below its required level.
# The duel uses only normal attacks, energy blasts and movement.
STEPS = {
    "bedroom": """
        A4N4*100
        N15R51U2N3U165L20U2N3U100U2N3U120N18D30R2N3R85N10D17R2N3R145N12L18U2N3U126N12L2N3L212N12
        A4N4*540
    """,
    "book": """
        N20D8R110N120R30D81U15R80U61N85U30L80D110 A4N4*65 N19L8D45 A4N4*61
    """,
    "refused": """
        N22U95R87D67N105D35L79U68L65N155 A4N4*75 N21D36L34D67N65 A4N4*95 N14L11U8N6 A4N4*132
        N18U47R2N3R139U2N3U82R2N3R146R158N98R134 A4N4*50 N22R1N2R114R10U1N2U74 A4N4*42 N16U1N2U80
        A4N4*52 N16U70N80L9U1N2U130 A4N4*41 N20U48N7 A4N4*50 N18U53N109
    """,
    "duel": """
        N12D40R1N2R158U33N3R1N2R99N95 A4N4*127
    """,
    "victory": """
        A2N4*4 R14U10U5B3N3B3N3B3N3N1L14U10U1N2U21 B2N4*4 L14U10U24U5B3N3B3N3B3N3N1L14U10 B2N4*4
        U5B3N3B3N3B3N3N1U5A3N3A3N3A3N3N1 B2N4*4 U5A3N3A3N3A3N3N1 A2N4*8 L1N2L21 A2N4*4 L5A3N3A3N3A3N3N1
        A2N4*12
    """,
    "awake": """
        A4N4*122
    """,
    "return": """
        N16D30R95N90 A4N4*167 N18L52D33R130N105R31D86 A4N4*50 N20D20D49R110N10D10 A4N4*141 N20D88L46D58N112
        D86N110R1N2R130U1N2U136L115U1N2U112L15U49R1N2R135N110R130N110R1N2R139N8L6N4U1N2U120N6 A4N4*25
        N10U60N120
    """,
    "crossed": """
        A3N65U52N104
    """,
    "hill": """
        U40R68 A4N4*70 N15R56 A4N4*66 N20L22U67 A4N4*84 N15U73N92N14L53U25 A4N4*61 N14D27L15U9N6 A4N4*70
        N18R51U70N104U1N2U107R22U1N2U112R16U48 A4N4*65 N14U73N8 A4N4*40
    """,
    "wild": """
        N24D70L15D114L23D93N111D46L90D59N110D1N2D104N4L1N2L150N114L1N2L242D95N4L1N2L109N4D1N2D280R12N3D1
        N2D172N150
    """,
}


def play(game):
    flight(game)
    rows = [source.observe(game, "flight")]
    for name, sequence in STEPS.items():
        buttons(game, sequence)
        rows.append(source.observe(game, name))
    evidence = dict(mode="cold", source=game.source, core=game.digest, rows=rows)
    source.check_cold(evidence)
    return evidence


def _pose(game, xy):
    # Place only the disposable field actor after normal area initialization.
    import ctypes
    address = game.u32(0x03001FA8)
    memory, size = game.regions[0x02000000]
    start = address - 0x02000000
    require(0 <= start <= size - 0x160 and game.u32(address) == 0x08025604,
            "missing staged player")
    x, y = xy
    ctypes.memmove(memory + start + 0x158, struct.pack("<II", x << 8, y << 8), 8)
    game.step("", 30)


def _screen(game):
    return hashlib.sha256(game.screen().tobytes()).hexdigest()


def _message(game, image, address):
    """Verify the allocated decompression buffer without exporting text."""
    base = game.u32(address) - BUS
    cursor = game.u16(address + 8)
    header = image.pointer(base + 4 * (cursor - 1))
    obj = game.u32(address + 24)
    if image.byte(header + 2) != 2 or not (0x02000000 <= obj <= 0x0203FFF8):
        return None
    if game.u32(obj) != 0x080256EC:
        return None
    expected = source._message(image, header + 4)
    actual = game.read(obj + 8, len(expected))
    require(actual == expected, "live message differs from decoded ALFE source")
    return [base, cursor, hashlib.sha256(actual).hexdigest()]


def _ending(game, image, setup, main):
    if main:
        setup(261, (760, 444), 0, [195])
        address, actions = 0x03007CC8, "U14 N5 A4 N70"
    else:
        setup(67, (429, 1080), 5, [195, 302, 305, 303, 306])
        address, actions = 0x03007D50, "U48 N8 L18 U50 R9 U44 N10 R9 U5 N6 A4 N70 U36 N8"
    initial = source.observe(game, "setup")
    xp = game.u32(0x03000EAC + 28 * initial["leader"])
    buttons(game, actions)
    rows, messages, credits = [], [], None
    for tick in range(33000):
        game.step("A" if tick % 8 < 4 else "")
        if tick == (18000 if main else 10000):
            credits = _screen(game)
        values = [game.u32(address) - BUS, game.u16(address + 8), source.area(game),
                  game.u8(0x03001FDC), game.u8(0x03000E90), bool(game.u8(0x03000F5C) & 16)]
        if not rows or values != rows[-1][1:]:
            rows.append([game.frame, *values])
        if tick % 5 == 0:
            record = _message(game, image, address)
            if record and record not in messages:
                messages.append(record)
        if values[:2] == [0x3B8140, 26]:
            break
    else:
        raise RuntimeError("ALFE post-credit sequence did not reach the last step")
    game.step("", 1250)
    return dict(messages=messages, initial=initial, leader_xp=xp, address=address,
                frames=tick + 1, rows=rows, credits=credits, title=_screen(game),
                final=[source.area(game), game.u8(0x03001FDC), source.flags(game)])


def _lesson(game, image, setup, slot):
    from tests.source_cast_two import set_ram

    setup(294, (136, 112), slot)
    field = 0x03000EB0 + 28 * slot
    old = game.u32(field)
    buttons(game, "U12 N6 A4 N100 L17 N8 A4 N80")
    base, active = game.u32(0x03007CC8) - BUS, game.u8(0x03001FDC)
    message = _message(game, image, 0x03007CC8)
    buttons(game, "A4N4*58")
    row = dict(message=message, slot=slot, base=base, active=active, old=old,
               new=game.u32(field), flags=source.flags(game), poses=[])
    # The interior disallows combat. Compare both observed masks on the
    # same combat field, with held A followed by a 12-frame release.
    setup(252, (248, 330), slot)
    check = game.save()
    for mask in (old, row["new"]):
        game.restore(check)
        set_ram(game, field, struct.pack("<I", mask))
        actor = game.u32(0x03001FA8)
        y = game.u32(actor + 0x15C) >> 8
        buttons(game, "A38 N12")
        require(game.u32(actor) == 0x08025604, "lost lesson actor")
        row["poses"].append(dict(motion=game.u32(actor + 24), dy=(game.u32(actor + 0x15C) >> 8) - y,
                                 digest=_screen(game)))
    return row


def _part(game, setup, i):
    def blast():
        energy = game.u16(0x03000EA0)
        game.step("B", 24)
        return [game.u32(0x0300208C), energy - game.u16(0x03000EA0)]

    setup(252, (248 + 40 * i, 330))
    start = game.save()
    before = blast()
    game.restore(start)
    buttons(game, "U21 N8 A4 N55")
    got = source.flags(game)
    buttons(game, "D18 " + ("R32" if i < 2 else "L32") + " U19 N8 A4 N40")
    held = source.flags(game)
    carried = blast()
    # Delivery starts afresh with the corresponding part and any earlier
    # installations present. This does not test the walk between the rooms.
    setup(247, (304, 333), 0, [114 + i, *range(117, 117 + i)])
    buttons(game, "U16 N6 A4 N80 A4N4*156")
    return dict(got=got, held=held, delivered=source.flags(game), blast=[before, carried, blast()])


def _controls(game, setup):
    setup(252, (248, 330))
    values = []
    for carrying in (False, True):
        if carrying:
            buttons(game, "U21 N8 A4 N55")
            _pose(game, (248, 330))
        actor = game.u32(0x03001FA8)
        trials = []
        check = game.save()
        for code in ("A10", "D1N2D19", "L20", "S2N25"):
            game.restore(check)
            buttons(game, code)
            trials.append([code, game.u32(actor + 24), game.u32(actor + 0x158) >> 8,
                           game.u32(actor + 0x15C) >> 8, game.u32(0x03001FA8) != 0])
        game.restore(check)
        values.append(trials)
    return values


def _terminal(game, setup):
    def state():
        return [source.area(game), game.u32(0x03001FA8) != 0]

    setup(150, (124, 155))
    buttons(game, "U30 N8")
    before = state()
    buttons(game, "A4 N180")
    modal, screen = state(), _screen(game)
    buttons(game, "B3 N120")
    return dict(states=[before, modal, state()], screen=screen)


def experiments(game, image):
    """Disposable staged branches. No battery image, state or game data is written."""
    from tests.source_cast_two import arrival, set_ram

    flight(game)
    # The original bedroom form lacks the later charged combat animation.
    set_ram(game, 0x03000EA4, bytes([2]))
    checkpoint = game.save()

    def setup(index, xy, leader=0, flags=()):
        arrival(game, image, checkpoint, index, dict.fromkeys(flags, 1), leader, 50, ticks=640)
        _pose(game, xy)

    proof = dict(source=game.source, core=game.digest, mode="volatile", cold_flight=game.frame,
                 database=_terminal(game, setup),
                 roshi=[_lesson(game, image, setup, i) for i in range(3)],
                 generator=[_part(game, setup, i) for i in range(3)],
                 controls=_controls(game, setup), main=_ending(game, image, setup, True),
                 alternate=_ending(game, image, setup, False))
    source.check_staged(image, proof)
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--staged", action="store_true", help="run separate volatile branches")
    args = parser.parse_args()
    title, _, image = read_image(args.image)
    require(title == "legacy2", "use the standalone US Legacy II image")
    with Game(image) as game:
        evidence = experiments(game, image) if args.staged else play(game)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(evidence, output, indent=2)
    if args.staged:
        print("Verified both staged endings, the terminal, three lessons and three deliveries")
    else:
        print(f"Verified {len(evidence['rows'])} checkpoints in {evidence['rows'][-1]['frame']} frames")


if __name__ == "__main__":
    main()
