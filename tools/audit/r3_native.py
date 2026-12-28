"""Trace the III timeline from verified replay saves, including branches."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from tools.inventory.rom import require

# Original direct route handoff in tests/earned_walls.py.
DIRECT = "1e59eb74fdc6e7118e2df15b44a73a62414babcbc19405f61f29a7d7061d7789"
STAGES = (13, 43, 54, 73, 76, 119, 121, 125, 132, 137, 138, 147, 149)
FUSIONS = {5: (2, 3), 6: (0, 4), 7: (0, 4)}
SLOT = "saves/legacy-one/slot1.sav"


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _buttons(data):
    keys = b"ABESRLUDrl"
    for token in data.strip().split(b","):
        m = re.fullmatch(rb"(N|[ABESRLUDrl]+)([0-9]*)", token)
        require(m and len(set(m[1])) == len(m[1]), "invalid III replay buttons")
        mask = sum(1 << i for i, k in enumerate(keys) if k in m[1])
        count = int(m[2] or b"1")
        require(0 < count <= 100_000, "invalid III hold")
        yield b'"held":%d,' % mask, count


def _carry(path, expected, frames):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, "changed III carry evidence")
    rows, previous = {}, 0
    for line in data.splitlines():
        row = json.loads(line)
        n = row.pop("frame")
        require(previous < n <= frames, "out-of-order III carry evidence")
        previous = n
        known, visible, loadout = (row[k] for k in ("goku_known", "goku_visible", "goku_loadout"))
        require(all(isinstance(group, list) and len(group) == len(set(group))
                    and all(type(i) is int for i in group) for group in (known, visible, loadout))
                and set(loadout) <= set(known) and row["gohan_points"] >= 0,
                "invalid remembered III moves or points")
        if "credits" in row:
            require(type(row["credits"]) is bool and (not visible or visible == loadout),
                    "III live and remembered loadouts differ")
        rows[n] = row
    require(1 in rows, "missing III starting carry")
    return rows


def _frames(directory, key, record, changes):
    """Read one frame at a time. Decode full JSON only for observed changes and saves."""
    buttons = (directory / "buttons.txt").read_bytes()
    require(hashlib.sha256(buttons).hexdigest() == record["buttons"], "changed III buttons")
    wants = set(record["saves"].values()) | set(changes) | {1, record["frames"]}
    digest, seen, signature, absent, title = hashlib.sha256(), 0, None, False, False
    waiting_for_player = False
    with (directory / "trace.jsonl").open("rb", buffering=1024*1024) as stream:
        for held, frames in _buttons(buttons):
            for _ in range(frames):
                raw = stream.readline()
                seen += 1
                digest.update(raw)
                require(raw.startswith(b'{"frame":%d,' % seen) and held in raw[:96],
                        "missing III frame or changed held buttons")
                start = raw.index(b'"years":')
                stop = raw.index(b',"player":', start)
                flags = raw.index(b'"story_flags":', stop)
                now = raw[start:stop], raw[flags:raw.index(b',"flight":', flags)]
                on_title = b'"menu":"Title"' in raw
                if now != signature or seen in wants or title != on_title or waiting_for_player:
                    row = json.loads(raw)
                    waiting_for_player = (waiting_for_player or (title and not on_title)) and not row["player"]
                    title = on_title
                    signature = now
                    leader = row["current"]
                    require(leader in range(9), "unexpected III leader")
                    absent = leader != 8 and not row["party"][leader][1] & 1
                    yield row
                # A scripted hand-off can briefly remove the current leader
                # before changing slots. This must never persist into control.
                if absent:
                    require(b'"busy":true' in raw or b'"running":true' in raw,
                            "absent III fighter with player control")
        require(seen == record["frames"] and not stream.read(1) and digest.hexdigest() == key,
                "changed III trace digest or length")


def _state(row, carry):
    party, flags, current = row["party"], row["story_flags"], row["current"]
    require([v[0] for v in party] == list(range(11)) and all(len(v) == 5 for v in party),
            "invalid III roster")
    require(current in range(9) and party[9][1] == 0 and party[9][2] in (55, 56)
            and party[3][2] in range(21, 26), "Future Trunks leaked into III")
    stage = tuple(x for x in STAGES if x in flags)
    require(stage == STAGES[:len(stage)] and (row["years"] or current == 0),
            "skipped III milestone or bad time jump")
    if carry is not None:
        f = carry["future"]
        require([f["flags"], f["form"], f["rec"]["level"], f["rec"]["xp"]] == party[9][1:],
                "III trace disagrees with Future Trunks record")
    return dict(area=row["area"], current=current, years=row["years"], party=party, flags=flags, carry=carry)


def _mark(row, run):
    return dict(run=run, frame=row["frame"], area=row["area"], leader=row["current"],
                flags=[f[1] for f in row["party"]], event=row["nodes"][0] if row["nodes"] else None)


def _fusion(old, state, row, run, pending, episodes):
    before, after = old["current"], state["current"]
    party = state["party"]
    if before in FUSIONS and before != after:
        require(pending and pending["slot"] == before and
                all(party[c][1] & 1 for c in FUSIONS[before]), "III split lost a fighter")
        episode = dict(**pending, exit=_mark(row, run), retired=not bool(party[before][1] & 1))
        # The first Gotenks scene changes to a scripted guest while the
        # fused slot is still present. Track the later retirement separately.
        if not episode["retired"]:
            require((before, after) == (5, 8) and row["running"], "stale III fused leader")
        episodes.append(episode)
        pending = None
    if after in FUSIONS and before != after:
        require(before in FUSIONS[after] and party[after][1] & 1 and
                all(not party[c][1] & 1 for c in FUSIONS[after]),
                "III fusion did not replace both fighters")
        pending = dict(slot=after, entry=_mark(row, run))
    return pending


def _saved(state):
    # menu::save_data calls legacy::third::capture on a clone. The live
    # ledger can still refer to the prior loadout after a scripted swap.
    carry = state["carry"]
    if not carry or not carry["goku_visible"]:
        return state
    visible = carry["goku_visible"]
    return dict(state, carry=dict(carry, goku_loadout=visible,
                                  goku_known=sorted(set(carry["goku_known"]) | set(visible))))


def _transition(old, state, row, run, history, changes):
    def note(action, **kwargs):
        history.append(dict(action=action, **_mark(row, run), **kwargs))

    a, b = old["carry"], state["carry"]
    require(old["party"][9] == state["party"][9], "III altered Future Trunks")
    if a is not None:
        require(a["future"] == b["future"], "III overwrote the reserved Future Trunks record")
        require(set(a["goku_known"]) <= set(b["goku_known"]), "III forgot a learned Goku move")
        if a["goku_visible"] != b["goku_visible"]:
            moves = dict(visible=b["goku_visible"], loadout=b["goku_loadout"], known=b["goku_known"])
            note("moves", **moves)
        if a["gohan_points"] > b["gohan_points"]:
            require(row["menu"] == "Status", "Gohan lost points outside status allocation")
            changes.append(dict(**_mark(row, run), spent=a["gohan_points"] - b["gohan_points"]))
        if b.get("credits") and not a.get("credits"):
            require(149 in state["flags"], "credits before game clear")
            note("credits")
    if old["years"] != state["years"]:
        require(state["years"] and (old["current"], state["current"]) == (0, 1)
                and 13 in state["flags"] and state["area"][:2] == [2, 1]
                and row["nodes"] and row["nodes"][0][0] == 103, "bad III year change")
        if a is not None:
            require(a["gohan_points"] == b["gohan_points"] > 0
                    and a["goku_known"] == b["goku_known"] and 20 in b["goku_loadout"],
                    "time jump lost Gohan points or Goku skills")
        note("years", points=b["gohan_points"] if b else None)
    if old["party"][5][1] & 1 and not state["party"][5][1] & 1:
        note("gotenks_retired")
    for flag in STAGES:
        require(flag not in old["flags"] or flag in state["flags"], "III milestone rolled back")
        if flag in state["flags"] and flag not in old["flags"]:
            if flag == 149:
                require(row["nodes"] and row["nodes"][0][0] == 463, "III clear without story ending")
            note("milestone", flag=flag)
    current = state["current"]
    if old["current"] != current:
        note("leader", previous=old["current"], form=state["party"][current][2])


def _lineage(history, carry):
    """Check an actual continued clear branch, never pool events across forks."""
    require([m["flag"] for m in history if m["action"] == "milestone"] == list(STAGES),
            "incomplete III branch")
    year, = [t for t in history if t["action"] == "years"]
    controls = [m for m in history if m["action"] == "leader"]
    require([m["form"] for m in controls if m["leader"] == 8] == [52, 47],
            "incorrect guest order")
    require(any(m["leader"] == 3 for m in controls), "missing Kid Trunks play")
    require([m["leader"] for m in controls if m["leader"] in FUSIONS] == [5, 7, 5, 6]
            and [m["previous"] for m in controls if m["previous"] in FUSIONS] == [5, 7, 5, 6],
            "incomplete III story fusion chain")
    require(sum(m["action"] == "gotenks_retired" for m in history) >= 2,
            "Gotenks remained in the party")
    if carry is not None:
        moves = [m for m in history if m["action"] == "moves" and m["run"] == year["run"]]
        # The move is already remembered on the crossing. It is exposed in
        # the tournament, hidden on Earth and restored without losing history.
        enabled = [m for m in moves if m["frame"] < year["frame"] and 20 in m["visible"]]
        hidden = [m for m in moves if m["frame"] > year["frame"] and 20 not in m["visible"]]
        require(enabled and hidden and any(m["frame"] > hidden[0]["frame"] and 20 in m["visible"]
                                         for m in moves) and 20 in carry["goku_known"],
                "missing Goku skill restriction or restoration")
        require({20, 21, 22} <= set(carry["goku_known"]) and 20 in carry["goku_visible"]
                and 21 not in carry["goku_visible"] and carry["goku_loadout"] == carry["goku_visible"]
                and any(21 in m["visible"] and 20 not in m["visible"] for m in history
                        if m["action"] == "moves"), "unverified late Goku skill exchange")
    return history


def ending_steps(rows, changes):
    route, scripts, roll, title, pad = [], [], [], None, None
    last = 0
    for row in rows:
        n = row["frame"]
        require(n == last + 1 and row["years"] and 149 in row["story_flags"], "lost clear after ending flight")
        last = n
        if not route or row["area"] != route[-1]:
            route.append(row["area"])
        if row["last"] and row["last"][1] == "s011" and pad is None:
            require(row["area"] == [4, 1, 1], "wrong ending pad")
            pad = n
        if row["nodes"]:
            event = row["nodes"][0][0]
            if event in (190, 311, 312) and event not in scripts:
                if event == 190:
                    require(pad and row["area"] == [4, 21, 1], "wrong ending entrance")
                scripts.append(event)
        if row["menu"] == "Credits":
            require(scripts == [190, 311, 312] and title is None, "out-of-order credits")
            roll.append(n)
        if row["menu"] == "Title" and title is None:
            title = n
    require(route[:5] == [[14, 1, 1], [0, 50, 1], [4, 1, 1], [4, 20, 1], [4, 21, 1]]
            and len(roll) > 100 and title and title > roll[-1] and row["menu"] == "Title",
            "missing postgame flight, credits or title")
    require([(f, c["credits"]) for f, c in changes.items()] == [(1, False), (roll[0], True)]
            and all(changes[1][k] == changes[roll[0]][k] for k in changes[1] if k != "credits"),
            "unexpected carry change on credits")
    return dict(frames=last, west_pad=pad, scenes=scripts, first_credit=roll[0], credits_frames=len(roll),
                title=title, rooms=route)


def ending(path, earned):
    """Tie the controller-only credits and packaged Continue probes to an earned III pad."""
    report = json.loads(path.read_bytes())
    parent = earned["runs"][report["parent"]]
    start = parent["final"]
    require(parent["directory"] == "run019" and start in parent["saves"]
            and report["observer"] == earned["observer"], "ending from unverified save")
    root = path.parent
    journey = root / "journey"
    for name in ("start.sav", "trace.jsonl", "buttons.txt", "r3.jsonl", SLOT):
        expected = report["hashes"][name]
        require(_digest(journey / name) == _digest(root / "repeat" / name) == expected,
                f"ending evidence drift at {name}")
    require(report["hashes"]["start.sav"] == start, "ending has a different origin")
    before = json.loads((journey / "start.sav").read_bytes())
    after = json.loads((journey / SLOT).read_bytes())
    original, final = before["story"]["chars"], after["story"]["chars"]
    require(original[9] == final[9] and original[1]["rec"]["points"] == final[1]["rec"]["points"]
            and after["spawn"] == [152, 584] and after["room"] == "iii.field.4.1.1"
            and after["chapter"] == "III  Epilogue", "credits lost carry data or West City")
    old = before["progress"]
    require("iii.credits" not in old["events"] and after["progress"] ==
            dict(old, events=sorted(old["events"] + ["iii.credits"])), "credits changed other progress")
    buttons = (journey / "buttons.txt").read_bytes()
    length = sum(count for _, count in _buttons(buttons))
    side = _carry(journey / "r3.jsonl", report["hashes"]["r3.jsonl"], length)

    def frames():
        with (journey / "trace.jsonl").open("rb") as stream:
            for held, count in _buttons(buttons):
                for _ in range(count):
                    raw = stream.readline()
                    require(held in raw[:96], "ending controls changed")
                    yield json.loads(raw)
            require(not stream.read(1), "extra ending frames")

    result = ending_steps(frames(), side)
    for action in ("launcher", "title"):
        trace = root / action / "resume/state.jsonl"
        state = json.loads(trace.read_bytes().splitlines()[-1])
        require(_digest(trace) == report["boots"][action] and state["outcome"] == "Running"
                and state["field"]["area"] == "4-1" and state["story"]["current"] == 0
                and _digest(root / action / "profile" / SLOT) == report["hashes"][SLOT],
                "failed West City Continue")
    return dict(result, source=start, trace=report["hashes"]["trace.jsonl"], boots=["launcher", "title"])


def audit(report: Path) -> dict:
    """Verify an earned_walls report and sibling private evidence in a single streaming pass."""
    evidence = json.loads(report.read_bytes())
    records = evidence["runs"]
    require(evidence["schema"] == 1 and evidence["root"] == DIRECT and records
            and not evidence["pending"], "incomplete III replay report")
    enabled = all("r3" in s for s in records.values())
    require(enabled or not any("r3" in s for s in records.values()), "partial III carry evidence")
    runs, owners, episodes, unfinished, spends = [], {}, [], [], []
    root = completed = None
    deaths = []
    initial, saves, resumes = 0, 0, 0
    for index, (key, record) in enumerate(records.items()):
        name = record["directory"]
        require(name == f"run{index:03d}", "unordered or unsafe III replay directory")
        directory = report.parent / name
        start = record["start"]
        require(_digest(directory / "start.sav") == start and _digest(directory / SLOT) == record["final"],
                "wrong III start or final slot")
        expected = None
        if start == DIRECT:
            require(record["parent"] is None, "bad III root")
            history = []
            initial += 1
        else:
            require(start in owners, "III replay starts at an unearned save")
            parent, expected, path = owners[start]
            require(record["parent"] == parent, "wrong III parent run or frame")
            history = path.copy()
            resumes += 1
        stamps = {n: save for save, n in record["saves"].items()}
        require(len(stamps) == len(record["saves"]) and
                all(1 <= n <= record["frames"] for n in stamps)
                and stamps.get(max(stamps, default=0), start) == record["final"], "bad III save chronology")
        side = _carry(directory / "r3.jsonl", record["r3"], record["frames"]) if enabled else {}
        old = carry = pending = death = None
        checkpoint = None
        for row in _frames(directory, key, record, side):
            frame = row["frame"]
            carry = side.get(frame, carry)
            state = _state(row, carry)
            if old is None:
                if start == DIRECT:
                    require(not state["years"] and state["area"] == [1, 1, 1] and not state["flags"],
                            "unexpected III direct handoff")
                    require(root is None or state == root, "III direct handoff drifted")
                    root = state
                    if enabled:
                        require(carry["goku_visible"] == carry["goku_loadout"] == [7, 15, 14]
                                and 20 in carry["goku_known"], "wrong III starting skills")
                else:
                    require(state == expected, "III save/reload lost area, roster, flags or carry")
                    if 149 in state["flags"] and completed is None:
                        require(all(v[1] == 3 for v in state["party"][:5]), "wrong III postgame party")
                        completed = dict(resume=_mark(row, name), history=_lineage(history.copy(), carry))
                checkpoint = (1, state, history.copy())
            elif row["menu"] == "Title":
                if death is None:
                    require(row["last"] and row["last"][1] == "s000", "unexpected title return")
                    death = dict(run=name, script=row["last"][0], title=frame, checkpoint=checkpoint[0])
                    deaths.append(death)
            elif death:
                require(checkpoint[1] == state and frame - death["title"] < 600,
                        f"III death reload changed saved state at {name}/{frame}")
                if row["player"]:
                    require(row["player"][2] > 0, "III continue without revival")
                    history = checkpoint[2].copy()
                    death.update(continued=frame)
                    death = pending = None
            else:
                _transition(old, state, row, name, history, spends)
                pending = _fusion(old, state, row, name, pending, episodes)
            if frame in stamps:
                require(not pending and row["last"] and row["last"][1] == "s011",
                        "III save outside a normal pad")
                owner = dict(run=key, frame=frame)
                checkpoint = (frame, _saved(state), history.copy())
                owners.setdefault(stamps[frame], (owner, checkpoint[1], history.copy()))
                saves += 1
            old = state
        if pending:
            unfinished.append(pending)
        runs.append(dict(directory=name, trace=key, frames=record["frames"], starts_at=start,
                         saves=len(stamps), changes=len(side), clear=149 in old["flags"]))
    require(completed is not None, "no continued III ending from the direct handoff")
    for item in deaths:
        if "continued" not in item:
            item["next_runs"] = [
                dict(run=s["directory"], frame=parent["frame"]) for s in records.values()
                if (parent := s["parent"]) and parent["frame"] <= item["checkpoint"]
                and records[parent["run"]]["directory"] == item["run"]
            ]
            require(item["next_runs"], "unrecovered III game over")
    return dict(runs=runs, frames=sum(t["frames"] for t in runs), roots=initial, saves=saves, resumes=resumes,
                observer=evidence["observer"], carry_verified=enabled, point_spends=spends,
                deaths=deaths, fusions=episodes, unfinished_fusions=unfinished, completed=completed,
                credits=any(t["action"] == "credits" for t in completed["history"]))
