"""Deliver all three Legacy II parts in one continuous controller run after one staged landing."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.source_cast_two import arrival
from tests.source_two import _pose, buttons, flight
from tools.audit.cartridge import Game
from tools.audit.r3_source_ii import observe
from tools.inventory.rom import read_image, require


def carry(game, image):
    flight(game)
    arrival(game, image, game.save(), 252, {113: 1}, 0, 50, ticks=640)
    _pose(game, (248, 330))

    # From here to completion there are only button inputs and observations.
    rows = []

    def check(label, room, expected, control=None):
        row = observe(game, label)
        require(row["area"] == room and row["flags"] == sorted([0, 1, 113, *expected]),
                f"unexpected area or flags at {label}")
        require(row["leader"] == 0 and row["hp"] == 85, f"leader or HP differs at {label}")
        require(control is None or row["control"] == control, f"combat state differs at {label}")
        rows.append(row)

    check("start", 252, [], 1)
    for i, approach in enumerate(("U21 N8 A4 N55", "N20 U42 R52 U28 N6 A4 N55", "N20 U42 R84 U28 N6 A4 N55")):
        carrying = [114 + i, *range(117, 117 + i)]
        delivered = [*range(117, 118 + i)] + ([93] if i == 2 else [])
        buttons(game, approach)
        check(f"pickup-{i + 1}", 252, carrying, 0)
        buttons(game, ("D30 L19 D55", "D31 L52 D58", "D31 L84 D58")[i] + " N116")
        check(f"south-{i + 1}", 246, carrying, 0)
        # The narrow east passage is clear of the robots when entered at a run.
        buttons(game, "D38 N3 R1N2R95 N4 D1N2D119" if not i else "D36 N3 R1N2R95 N4 D1N2D123")
        check(f"east-{i + 1}", 246, carrying, 0)
        buttons(game, "N3 L1N2L59 N3 D1N2D31 N120")
        check(f"enter-{i + 1}", 253, carrying, 0)
        game.step("", 1140)
        check(f"installed-{i + 1}", 253, delivered)
        buttons(game, "A4N4*54")
        check(f"ready-{i + 1}", 253, delivered, 1)
        if i < 2:
            buttons(game, f"N{24 + i} L1N2L61 N4 U1N2U90 R23 U43 N101")
            check(f"north-{i + 1}", 246, delivered, 1)
            buttons(game, "U32 N4 R1N2R63 N3 U1N2U125 N3 L1N2L93 N3 U40 N100")
            check(f"return-{i + 1}", 252, delivered, 1)

    frames = rows[-1]["frame"] - rows[0]["frame"]
    require(len(rows) == 23 and frames == 9136, "unexpected ALFE carry route length")
    return dict(mode="single-staged-landing", source=game.source, core=game.digest,
                controller_frames=frames, deliveries=3, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    title, _, image = read_image(args.image)
    require(title == "legacy2", "use the standalone US Legacy II image")
    with Game(image) as game:
        proof = carry(game, image)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as output:
        json.dump(proof, output, indent=2)
    print("Verified three deliveries in one controller run after the initial staged landing")


if __name__ == "__main__":
    main()
