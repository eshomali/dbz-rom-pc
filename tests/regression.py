"""Exercise the installed Windows build using only local content and fresh save slots."""
import hashlib
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "bin" / "buus-fury.exe"
CONTENT = ROOT / "userdata" / "content"
INPUTS = ROOT / "tests" / "inputs"


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def play(out, route, source, frames, step):
    case = out / source
    case.mkdir()
    args = [
        EXE, "--headless", "--data", out / "profile", "--content", CONTENT,
        "--no-mods", "--launcher", "--launcher-keys", route,
        "--size", "960x640", "--dump", case, "--dump-every", str(step),
        "--input-file", INPUTS / (source + ".txt"), "--frames", str(frames),
    ]
    env = {k: v for k, v in os.environ.items() if k not in ("WF_ROM", "WF_WINDOW")}
    with (case / "run.log").open("wb") as log:
        result = subprocess.run(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                env=env, timeout=180)
    require(result.returncode == 0, f"{source} failed. See {case / 'run.log'}")
    states = [json.loads(line) for line in (case / "state.jsonl").read_text(encoding="utf-8").splitlines()]
    require(len(states) == frames // step, f"Missing frames in {case}")
    return states


def snapshot(row):
    p, field = row["players"][0], row["field"]
    return {k: field[k] for k in ("area", "name", "zenie")} | {
        k: p[k] for k in ("lv", "form", "x", "y", "hp", "hp_max", "ep", "ep_max", "skills")
    }


def opening(rows):
    """Extract quiet, controllable milestones without comparing money or the carried build."""
    trail = []
    for row in rows:
        field, story = row["field"], row["story"]
        # The title screen holds a stationary area 1-1 placeholder at frame zero.
        if not row["frame"] or not field or field["busy"] or field["transition"] or story["depth"] or 691 not in story["flags"]:
            continue
        player = row["players"][0]
        milestone = (field["area"], story["flags"], story["triggers"])
        if trail and trail[-1] == milestone:
            continue
        if not trail:
            require((player["x"], player["y"]) == (144, 152), "Wrong first playable position")
            require(story["g"] == story["l"] == [0] * 4 and not story["quests"], "Stale script state")
        require(story["bits"] == 2 and story["variant"] == 0 and story["current"] == 0,
                "Wrong Other World setup")
        require(story["party"] == [[0, 1, 2]] and player["skills"] == [7, 15, 14], "Wrong opening party")
        trail.append(milestone)
    require(trail and trail[0] == ("1-1", [691], 2), "Missing Snake Way arrival")
    require(trail[-1] == ("1-10", [1, 2, 588, 688, 689, 690, 691, 857], 3), "Missing mansion events")
    return trail


def main():
    require(EXE.is_file(), "Build the Windows executable first.")
    require((CONTENT / "base" / "pack.json").is_file(), "Import your game data first.")
    out = ROOT / "checks" / ("stock-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    (out / "profile").mkdir(parents=True)
    print("Isolated run", out, flush=True)
    story = play(out, "Enter,Enter", "story-first-save", 21695, 330)
    slot = out / "profile" / "saves" / "slot1.sav"
    require(slot.is_file() and slot.stat().st_size > 0, "No new story save")
    original = digest(slot)
    saved = snapshot(story[-1])
    require(story[-1]["dump"] == 21450 and saved["area"] == "1-10" and saved["zenie"] == 100,
            "The story route missed the first checkpoint")
    trail = opening(story)
    areas = {(s["field"] or {}).get("area") for s in story}
    require({"1-1", "1-2", "1-3", "1-4", "1-10"} <= areas, "Missing part of the opening route")

    menu = play(out, "Enter,ArrowDown,Enter", "continue-campaign", 450, 30)
    require(snapshot(menu[1]) == saved, "Launcher Continue mismatch")
    require(menu[-1]["field"]["area"] == "1-11", "Movement after load failed")
    require(digest(slot) == original, "Launcher Continue changed the save")

    title = play(out, "Enter,Enter", "continue-title", 1240, 50)
    require(snapshot(next(s for s in title if s["dump"] == 1100)) == saved, "Title Continue mismatch")
    require(digest(slot) == original, "Title Continue changed the save")

    battle = play(out, "ArrowDown,Enter,Enter", "fight-first", 500, 20)
    player = [s["players"][0] for s in battle]
    enemy = [s["enemies"][0] for s in battle]
    require(any(p["state"] == "punch" for p in player), "No punches recorded")
    require(player[-1]["hp"] < player[0]["hp"] and enemy[-1]["hp"] < enemy[0]["hp"],
            "Expected damage to both fighters")
    require(digest(slot) == original, "Battle changed the story save")
    result = dict(passed=True, opening=trail, executable=digest(EXE), slot1=original, restored=saved,
                  next_area=menu[-1]["field"]["name"], opponent=enemy[0]["name"],
                  player_hp=[player[0]["hp"], player[-1]["hp"]],
                  enemy_hp=[enemy[0]["hp"], enemy[-1]["hp"]])
    (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("PASS", out / "result.json")


if __name__ == "__main__":
    main()
