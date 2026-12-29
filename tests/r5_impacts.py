"""Record read-only impact geometry, damage and layer visibility on earned encounters."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat
import json
import os
from pathlib import Path
import sys

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r5_guided import play_frames
from r5_native import CASES, CHAIN, SLOT, Trace, check, commands, digest, load, prefix, private


def masks(path):
    controls = path.read_text(encoding="ascii").strip()
    return [mask for k, n in commands(controls) for mask in repeat(k, n)]


def enemy(state, ty):
    p = state["player"]
    if not p or p[2] < 1 or state["running"]:
        return None
    return min((e for e in state["enemies"] if e[1] == ty and e[4] > 0),
               key=lambda e: abs(e[2]-p[0]) + abs(e[3]-p[1]), default=None)


def face(state, foe, aim=False):
    dx, dy = foe[2]-state["player"][0], foe[3]-state["player"][1]
    axis = abs(dx) >= abs(dy)
    horizontal = "R" if dx > 0 else "L"
    vertical = "D" if dy > 0 else "U"
    if aim and min(abs(dx), abs(dy)) > 5:
        stride = min(10, max(1, min(abs(dx), abs(dy)) // 2))
        return (vertical if axis else horizontal) + str(stride)
    return horizontal if axis else vertical


class Experiment:
    def __init__(self, t, stream, label, ty):
        self.t = t
        self.label = label
        self.ty = ty
        self.stream = stream
        self.first = t.send("mark setup")
        self.evidence = {}
        self.pad = digest(t.directory / SLOT) if (t.directory / SLOT).is_file() else None

    def branch(self, name, keys):
        t = self.t
        check(t.send("back setup") == self.first, "Changed opening")
        label = self.label + "_" + name
        t.send("impact " + label)
        offset = len(t.buttons)
        keys(t)
        t.send("impact off")
        rows = [json.loads(line) for line in self.stream]
        check(rows and all(r["probe"] == label for r in rows), "Inconsistent probe labels")
        check(len(rows) == t.state["frame"] - self.first["frame"], "Missing impact rows")
        self.evidence[name] = ",".join(t.buttons[offset:])
        return rows

    def play(self, t, action):
        ty = self.ty
        if action == "idle":
            t.play("N480")
            return
        if action.startswith("shot"):
            index = int(action[-1])
            t.play("N2," + "l1,N4," * index + "N2")
        for _ in range(100):
            foe = enemy(t.state, ty)
            if not foe or t.state["frame"] - self.first["frame"] >= 360:
                break
            aim = face(t.state, foe, action.startswith("shot"))
            if action == "melee":
                t.play(aim + "A1," + aim + "6")
            elif action.startswith("shot"):
                if len(aim) > 1:
                    t.play(aim)
                else:
                    t.play(aim + "B6,N5")
            elif action == "block":
                t.play(aim + "5,r380")
            elif action == "shield":
                t.play(aim + "5,r5," + "rB42,r3," * 9 + "N1")

    def pressure(self, t, plan, reach=32, cycle=0):
        """Approach on a cardinal axis and turn toward the active target."""
        start = t.state["frame"]
        if cycle:
            t.play("N3," + "l1,N4," * cycle + "N2")
        for _ in range(140):
            foe = enemy(t.state, self.ty)
            if not foe or t.state["frame"] - start > 620:
                break
            p = t.state["player"]
            dx, dy = abs(foe[2]-p[0]), abs(foe[3]-p[1])
            direction = face(t.state, foe)
            if max(dx, dy) > reach:
                t.play(direction + str(min(14, max(2, (max(dx, dy)-reach)//2))))
            elif min(dx, dy) > 6:
                t.play(face(t.state, foe, True))
            elif plan == "approach":
                t.play(direction + "1,N85")
            elif plan == "guard":
                t.play(direction + "3,r92")
            elif plan == "cast":
                t.play(direction + "3,B16,N8")
            else:
                t.play(direction + "A1,N6")

    def incoming(self, rows, guard=False):
        for i, row in enumerate(rows):
            sources = {u[0] for u in row["units"] if u[1] == self.ty}
            if self.ty == 51:  # Janemba's striking hand is a separate actor.
                sources.update(h[0] for h in row["hands"])
            for h in row["hits"]:
                if h["target_type"] is not None or h["attacker"] not in sources:
                    continue
                if guard and h["blocking"] and h["roll"] is not None and (
                        h["damage"] is not None and h["roll"] > h["damage"]):
                    return i
                if not guard and h["damage"]:
                    return i
        return None

    def timed(self, baseline, control):
        """Aim at the observed impact tick. Leave the original world untouched."""
        step = self.incoming(baseline)
        if step is None:
            return dict(status="no incoming hit")
        first_hit = baseline[step]
        if not any(u[1] == self.ty for u in first_hit["units"]):
            return dict(status="phase ended")
        delay = step + 1
        t = self.t
        attempts = []
        t.send("back setup")
        span = min(44, delay)
        if delay > span:
            t.play(prefix(control, delay-span))
        masks = [key for key, n in commands(control) for _ in range(n)]
        t.send("mark approach")
        for lead in range(1, span + 1):
            t.send("back approach")
            if span > lead:
                play_frames(t, masks[delay-span:delay-lead])
            foe = enemy(t.state, self.ty)
            if not foe:
                continue
            direction = face(t.state, foe)
            t.send("mark exchange")
            for key in ("A", "B"):
                t.send("back exchange")
                tag = f"{self.label}_{lead}{key}_scan"
                t.send("impact " + tag)
                token = direction + key + "1"
                if lead > 1:
                    token += f",N{lead-1}"
                t.play(token)
                t.send("impact off")
                samples = [json.loads(line) for line in self.stream]
                attempts.append((lead, token))
                check(all(row["probe"] == tag for row in samples), "Stale timing sample")
                for row in samples:
                    if not row.get("pixels"):
                        continue
                    actors = {u[0] for u in row["units"] if u[1] == self.ty}
                    dealt = [h for h in row["hits"] if h["damage"] and h["target_type"] == self.ty]
                    if any(h["damage"] and h["target_type"] is None and h["attacker"] == d["target"]
                           and d["attacker"] == h["target"] and d["target"] in actors
                           for h in row["hits"] for d in dealt):
                        return dict(status="trade", delay=delay, at=row["frame"], attempts=attempts)
        return dict(status="separate", delay=delay, attempts=attempts)

    def evade(self, baseline, control):
        """Try to sidestep the first received impact with movement alone."""
        step = self.incoming(baseline)
        if step is None:
            return None
        due = step + 1
        origin = max(0, due - 36)
        original = next(u for u in baseline[step]["units"] if u[1] == -1)
        start = prefix(control, origin) + "," if origin else ""
        for direction in ("U", "D", "L", "R"):
            keys = start + direction + str(due - origin + 12)
            rows = self.branch("move" + direction, lambda t: t.play(keys))
            clean = all(not h["damage"] for r in rows[origin:] for h in r["hits"]
                        if h["target_type"] is None)
            foes = [u for u in rows[step]["units"] if u[1] == self.ty and u[2] > 0]
            pl = next((u for u in rows[step]["units"] if u[1] == -1), None)
            if clean and foes and pl and pl[2] > 0 and pl[4:6] != original[4:6]:
                return direction
        return None

    def visible_shot(self, records):
        for row in records:
            for hit in row["hits"]:
                if hit["shot"] and hit["target_type"] == self.ty and hit["damage"]:
                    pixels = row.get("pixels", {})
                    if all(pixels.get(str(hit[k]), [0])[0] > 0 for k in ("target", "source")):
                        return True
        return False

    def collect(self):
        defense = []
        idle = self.branch("idle", lambda t: self.play(t, "idle"))
        setup = "idle"
        if self.label == "n34":
            defense.extend(self.branch("hand", lambda t: t.play("D25,r1600")))
        # Long starts may spend the first 480 frames outside the AI's approach radius.
        if self.incoming(idle) is None:
            idle = self.branch("wait", lambda t: t.play("N1800"))
            setup = "wait"
        if self.incoming(idle) is None:
            idle = self.branch("approach", lambda t: self.pressure(t, "approach", 22))
            setup = "approach"
        for task in ("melee", "block", "shield"):
            rows = self.branch(task, lambda t: self.play(t, task))
            if self.incoming(idle) is None and self.incoming(rows) is not None:
                idle, setup = rows, task
            defense.extend(rows)
        for reach in (26, 14, 44):
            if self.incoming(defense, guard=True) is not None:
                break
            rows = self.branch(f"face{reach}", lambda t: self.pressure(t, "guard", reach))
            if self.incoming(idle) is None and self.incoming(rows) is not None:
                idle, setup = rows, f"face{reach}"
            defense.extend(rows)
        timing = self.timed(idle, self.evidence[setup])
        timing["setup"] = setup
        timing["evaded"] = self.evade(idle, self.evidence[setup])
        if timing.get("delay", 0) > 8:
            for turn in "ULRD":
                if self.incoming(defense, guard=True) is not None:
                    break
                keys = prefix(self.evidence[setup], timing["delay"] - 8) + "," + turn + "2,r90"
                defense.extend(self.branch(f"turn{turn}", lambda t: t.play(keys)))
        for slot in range(4):
            branch = f"shot{slot}"
            shot = self.branch(branch, lambda t: self.play(t, branch))
            if self.visible_shot(shot):
                break
        else:
            for reach in (60, 28):
                if any(self.visible_shot(self.branch(f"cast{reach}x{slot}",
                           lambda t: self.pressure(t, "cast", reach, slot))) for slot in range(4)):
                    break
        check(self.t.send("back setup") == self.first, "Changed approach")
        file = self.t.directory / SLOT
        check((digest(file) if file.exists() else None) == self.pad, "A variant changed the slot")
        return dict(frame=self.first["frame"], ty=self.ty, area=self.first["area"],
                    timing=timing, inputs=self.evidence)


def native(root, out, binary, run):
    baseline = load(root / "native.json")
    check(baseline["chain"] == CHAIN, "Use a verified native route")
    route = root / "verified" / f"run{run:03}"
    frames = masks(route / "buttons.txt")
    windows = sorted(((i, c) for i, c in enumerate(CASES) if c[0] == run),
                     key=lambda x: x[1][2])
    records = {}
    with Trace(out, route / "start.sav", binary) as t, (out / "impacts.jsonl").open("rb") as stream:
        for i, (_, ty, start, end, _, _) in windows:
            if t.state["frame"] < start:
                play_frames(t, frames[t.state["frame"]:start])
            marker = baseline["cases"][str(i)]
            check(t.state["frame"] == start and t.state["enemies"] == marker["enemies"]
                  and all(t.state[k] == marker["opening"][k]
                          for k in ("area", "player", "current", "party", "story_flags")),
                  f"Wrong native phase {i}")
            key = f"n{i:02}"
            records[key] = Experiment(t, stream, key, ty).collect()
            t.send("impact " + key + "_route")
            play_frames(t, frames[start:end])
            t.send("impact off")
            stream.seek(0, 2)
            check(all(t.state[k] == marker["last"][k] for k in ("area", "player", "current", "party")),
                  "Probe altered native combat")
            print(key, ty, flush=True)
    (out / "controls.json").write_text(json.dumps(records, indent=2))


def guided(run, out, binary, second):
    controls = run / ("second.txt" if second else "buttons.txt")
    frames = masks(controls)
    slot = run / SLOT if second else None
    records = {}
    active = None
    with Trace(out, slot, binary, new_campaign=not second) as t, (out / "impacts.jsonl").open("rb") as stream:
        while t.state["frame"] < len(frames):
            offset = t.state["frame"]
            # In 99-69 a punch can already be in progress at the first 24-frame
            # poll. Start from the first playable tick to retain the full windup.
            stride = 1 if t.state["area"] and t.state["area"][:2] == [99, 69] else 24
            row = play_frames(t, frames[offset:offset+stride])
            if active is not None and enemy(row, active) is None:
                t.send("impact off")
                stream.seek(0, 2)
                active = None
            if not row["enemies"] or row["arrival"] or row["busy"] or row["fade"] != "Normal":
                continue
            ty = row["enemies"][0][1]
            key = f"g{ty}"
            if not 500 <= ty < 1300 or key in records or not enemy(row, ty):
                continue
            check(active is None, "Overlapping guided encounters")
            records[key] = Experiment(t, stream, key, ty).collect()
            active = ty
            t.send("impact " + key + "_route")
            print(out.name, key, flush=True)
        t.send("impact off")
        check(t.state["frame"] == len(frames), "Wrong guided route duration")
    check(len(records) == (41 if second else 23), "Incomplete guided route")
    (out / "controls.json").write_text(json.dumps(records, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--run", type=Path)
    p.add_argument("--native", type=Path)
    p.add_argument("--fallback", "--content", type=Path, help="isolated guided content directory")
    p.add_argument("--photos", action="store_true")
    p.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    args = p.parse_args()
    out, binary = private(args.out), args.exe.resolve(strict=True)
    check(args.run or args.native, "Provide a guided or native route")
    out.mkdir(parents=True)
    for key in ("WF_LEGACY_TEST_CONTENT", "WF_R4_PIXELS", "WF_R5_PHOTOS"):
        os.environ.pop(key, None)
    os.environ["WF_MUSEUM_PILOT"] = "1"
    os.environ["WF_R5_IMPACTS"] = "1"
    if args.photos:
        os.environ["WF_R5_PHOTOS"] = "1"
    if args.fallback:
        check(args.run and not args.native, "Only guided fights have fallback art")
        os.environ["WF_LEGACY_TEST_CONTENT"] = str(private(args.fallback))
        os.environ["WF_R4_PIXELS"] = "1"
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        work = []
        if args.run:
            for second in (False, True):
                target = out / ("second" if second else "first")
                work.append(pool.submit(guided, private(args.run), target, binary, second))
        if args.native:
            for run in sorted({case[0] for case in CASES}):
                target = out / f"run{run:03}"
                work.append(pool.submit(native, private(args.native), target, binary, run))
        for job in work:
            job.result()
    (out / "observer.txt").write_text(digest(binary), encoding="ascii")


if __name__ == "__main__":
    main()
