"""Join the Windows story checks to private source and controller evidence."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile

from tools.inventory.rom import Invalid, read_image, require
from . import r3_events, r3_first, r3_journal, r3_native, route, story_review

ROOT = Path(__file__).resolve().parents[2]
# Later runs collect six pack events before leaving II. The original III
# controller branches still have to prove their original parent slot.
PACK_DIRECT = "571e60b810c6e58ab77d8e2a081b4a4cd4a543ee9b17ad398a7aff30c3bb0152"
PACK_MARKERS = {"i.battle.road": 1000, "i.detour.nest": 1082, "i.spirit.guide": 1004}
CLASSIC = [38, 102, 103, 125, 126, 127, 191, 192, 260, 314, 327, 339, 325, 338, 340,
           341, 342, 344, 214, 218, 455, 455, 457, 458, 470, 476, 478, 482, 489, 463]
# Expected player ownership at fixed arrivals. Do not assert a specific
# leader on a free-choice leg, or equate an objective icon with a speaker.
SWITCHES = {
    "i.raditz": (0, 0), "i.revive": (0, 0), "i.ginyu": (0, 0), "i.restore": (0, 0),
    "i.frieza.final": (0, 9), "ii.training": (9, 9), "ii.loss": (9, 9),
    "ii.return": (9, 0), "ii.home": (0, 1), "ii.virus": (1, 4),
    "ii.absorb17": (10, 4), "ii.absorb18": (9, 9), "ii.mastery": (1, 0),
    "ii.games": (0, 0), "ii.duel": (0, 1), "ii.awaken": (1, 1),
    "ii.sacrifice": (1, 1), "ii.victory": (1, 10), "ii.farewell": (10, 9),
    "ii.report": (9, 9), "ii.depart": (9, 0),
}


def comparison(lines):
    rows = [json.loads(line[11:]) for line in lines if line.startswith("R3 classic ")]
    require([r["scene"] for r in rows] == CLASSIC, "missing or reordered Classic comparison")
    for row in rows:
        state = row["guided"]
        require(state == row["classic"] and set(state) == {"leader", "party", "flags"}
                and state["leader"] in range(9) and set(state["party"]) <= set(range(9))
                and state["flags"] == sorted(set(state["flags"])) and set(state["flags"]) <= set(range(512)),
                f"Classic divergence at {row['scene']}")
    require(13 in rows[2]["guided"]["flags"] and 149 in rows[-1]["guided"]["flags"],
            "missing jump or free travel")
    endings = [line for line in lines if re.fullmatch(
        r"Event 190 in \d+ ticks, leader \d+, area .+, credits [1-9]\d+, title true", line)]
    require(len(endings) == 2 and endings[0] == endings[1], "ending or credits mismatch")
    return rows


def transition(row, goal, done):
    key = row["id"]
    a, b = row["before"], row["after"]
    require((row["room"], row["icon"], row["leader"]) == (goal["room"], goal["icon"], a["leader"]),
            f"incorrect objective location or owner at {key}")
    require(set(a["completed"]) == done and len(a["completed"]) == len(done)
            and key not in done and key in a["active"] and key not in b["active"]
            and (not goal["after"] or goal["after"] in done)
            and set(b["completed"]) == done | {key} and len(b["completed"]) == len(done) + 1,
            f"broken handoff at {key}")
    for field in ("rewards", "events"):
        require(set(a[field]) <= set(b[field]), f"lost {field} at {key}")
    if key in SWITCHES:
        require((a["leader"], b["leader"]) == SWITCHES[key], f"wrong leader at {key}")
    if key in ("i.ginyu", "i.restore"):
        require(a["loadout"] == b["loadout"] and 15 in a["loadout"]
                and (15 in a["skills"]) == (key == "i.ginyu")
                and (15 in b["skills"]) == (key == "i.restore"), "body swap forgot a move")
    if key == "ii.depart":
        require(b["skills"] == [7, 15, 14] and b["form"] == 2 and 20 in b["goku_known"]
                and all(a[x] == b[x] for x in ("goku_known", "gohan_points", "future_level", "future_xp")),
                "carry record changed at Snake Way")
    if key in ("i.raditz", "i.revive", "ii.loss", "ii.awaken"):
        require(b["form"] == {"i.raditz": 2, "i.revive": 0, "ii.loss": 56, "ii.awaken": 17}[key],
                f"wrong form at {key}")


LOCKED = set("""i.raditz i.revive i.ginyu i.swap i.frieza.final ii.depart.future
                ii.games ii.duel ii.pass ii.juniors ii.awaken ii.fall ii.sacrifice
                ii.farewell ii.report""".split())
ORDERS = {"i.island.return": 6, "i.bridge.cross": 6, "i.spirit.guide": 6, "i.detour.lab": 2}


def returns(lines, steps, observed):
    src = (route.SOURCE / "second.rs").read_text(encoding="utf8")
    rooms = [0] + [int(v) for v in re.findall(r'\((\d+),\s*"[^"]+"\)', route.table(src, "AREAS"))]
    out, orders = {}, {}
    for line in lines:
        if line.startswith("R3 delivery "):
            m = re.fullmatch(r"R3 delivery (\S+) (\d+) orders, partial saves and duplicate rejection", line)
            require(m and m[1] not in orders, "invalid delivery trial")
            orders[m[1]] = int(m[2])
        if line.startswith("R3 return "):
            m = re.fullmatch(r"R3 return (\S+) (\d+) (locked|sheet (\d+))", line)
            require(m and m[1] in steps and m[1] not in out, "invalid return trial")
            key, room = m[1], int(m[2])
            source = steps[key]["room"]
            dest = rooms.index(source) + 42 if key.startswith("ii.") else source
            require(room == dest and (key in LOCKED) == (m[3] == "locked"), f"return access changed at {key}")
            sheet = int(m[4]) if m[4] else None
            if sheet:
                require(sheet == observed[key]["full"]["actors"][1], f"wrong returning actor at {key}")
            out[key] = dict(room=room, source=source, locked=sheet is None, sheet=sheet)
    require(orders == ORDERS, "missing or incomplete delivery trials")
    require(out.keys() == steps.keys() - {"ii.depart"}, "missing return trial")
    return out


def handoffs(windows, replay):
    require(windows in (r3_native.DIRECT, PACK_DIRECT), "unrecognized Windows handoff")
    require(replay == r3_native.DIRECT, "unexpected controller replay root")
    return dict(windows=windows, replay=replay, identical=windows == replay)


def check_marker(key, icon, sheet, cameos):
    # The optional Legacy I set supplies actors at two otherwise empty
    # objectives. Both routes must agree with the road encounter's set.
    if key in PACK_MARKERS:
        require(sheet == (PACK_MARKERS[key] if cameos else icon), f"wrong marker at {key}")
    else:
        require(sheet >= 0 and (sheet > 0) == (icon != 0), f"wrong marker at {key}")


def timeline(lines):
    steps = {q["id"]: q for group in route.read_routes().values() for q in group}
    require(len(steps) == 166, "review revised route")
    paths = {"full": [], "direct": [], "deferred": []}
    actors, resume = {}, Counter()
    for line in lines:
        if line.startswith("R3 step "):
            row = json.loads(line[8:])
            if row["route"] in paths:
                paths[row["route"]].append(row)
        if line.startswith("R3 actors "):
            _, _, branch, key, marker, next_marker = line.split()
            if branch in paths:
                require((branch, key) not in actors, "duplicate actor observation")
                actors[branch, key] = [int(marker), int(next_marker)]
        if line.startswith("R3 resume "):
            m = re.fullmatch(r"R3 resume (\S+) before after", line)
            require(m, "bad Continue observation")
            resume[m[1]] += 1
    require(resume == Counter(steps.keys() - {"ii.depart"}), "missing Continue branch")
    require([len(v) for v in paths.values()] == [166, 141, 25] and len(actors) == 332,
            "incomplete Windows story evidence")
    require(("full", "i.battle.road") in actors, "missing road encounter")
    cameos = actors["full", "i.battle.road"][0] == PACK_MARKERS["i.battle.road"]
    observed = {}
    for label, rows in (("full", paths["full"]), ("direct", paths["direct"] + paths["deferred"])):
        done = set()
        prior = None
        for n, row in enumerate(rows, 1):
            key = row["id"]
            require(key in steps, "unknown guided objective")
            if prior and prior["route"] == row["route"]:
                continuity(prior, row)
            transition(row, steps[key], done)
            marker = actors[row["route"], key]
            check_marker(key, steps[key]["icon"], marker[0], cameos)
            require((key == "ii.depart") == (n == (166 if label == "full" else 141)), "wrong departure")
            observed.setdefault(key, {})[label] = dict(order=n, branch=row["route"], actors=marker,
                                                       leader=row["leader"], next_leader=row["after"]["leader"])
            done.add(key)
            prior = row
        require(done == steps.keys(), "unfinished route")
    reviews = {}
    for key, (room, after, prompt) in story_review.STEPS.items():
        require(steps[key]["room"] == room and steps[key]["after"] == after, f"review changed at {key}")
        reviews[key] = dict(question=prompt, observations=observed[key],
                            scope="Guided actor, order, leader and persistence. Original scene equivalence unproven.")
    return dict(routes=paths, observed=observed, reviews=reviews, resumes=sum(resume.values()),
                returns=returns(lines, steps, observed), orders=ORDERS)


def continuity(previous, current):
    """Only the beginning of the II journey adds story events between guided objectives."""
    out, incoming = previous["after"], current["before"]
    events = set(out["events"])
    if (previous["id"], current["id"]) == ("ii.training", "ii.spar"):
        events.update(("ii.timeline", "ii.journey"))
    require(set(incoming["events"]) == events and all(out[k] == incoming[k] for k in (
        "rewards", "completed", "goku_known", "loadout", "goku_xp", "gohan_points", "future_xp", "future_level")),
        f"carry drift between {previous['id']} and {current['id']}")


def review(story, one, journal):
    """Pin each R1 question to its evidence without treating a visit as source verification."""
    out = {"Step": story["reviews"]}
    quests = {q["id"]: q for q in one["quests"]}
    meetings = one["windows"]["meetings"]
    out["Quest"] = {}
    for key, question in story_review.QUESTS.items():
        encounter = quests[key]["meeting"]
        require(meetings.get(encounter) == 1, f"unverified meeting at {key}")
        out["Quest"][key] = dict(question=question, encounter=encounter,
                                 scope="Windows encounter, cancellation, reward and reload")
    paired = {f"{row['quest']}/{row['requires']}": row for row in one["dependencies"]}
    out["Prerequisite"] = {}
    for key, (step, question) in story_review.DEPENDENCIES.items():
        row = paired[key]
        require(row["step"] == step and set(row["receipts"]) == {"Full", "Main"}, f"missing link at {key}")
        together = {t["merged"] for t in row["receipts"].values()}
        require(len(together) == 1, f"changed hand-in at {key}")
        out["Prerequisite"][key] = dict(question=question, step=step, receipts=row["receipts"],
            scope="Shared confirmation" if True in together else "Earlier confirmation")
    out["Conversation"] = {}
    for key, question in story_review.DIALOGUE.items():
        row = one["conversations"][int(key[3:])]
        require(row["id"] == key and (row["untraced"] or row["recovered"]), f"missing conversation at {key}")
        out["Conversation"][key] = dict(question=question, recovered=row["recovered"], missing=row["untraced"],
            scope="See the source selector audit for dormant and suppressed entries")
    out["Scene"] = {}
    for key, question in story_review.SCENES.items():
        row = one["scenes"][int(key[5:])]
        require(row["id"] == key and not row["unclassified_operations"], f"incomplete scene review at {key}")
        out["Scene"][key] = dict(question=question, operations=row["operations"],
                                 scope="No independent trigger found in the US dispatch tables")
    out["Journal"] = {}
    for n, (_, question) in story_review.JOURNAL.items():
        row = journal["topics"][n]
        require(row["index"] == n and row["previously_unmatched"] and row["verified"],
                f"missing Journal link at {n}")
        out["Journal"][row["id"]] = dict(question=question, adaptation=row["adaptation"],
            objectives=row["objectives"], receipts=row["receipts"], scope="Static predicate and guided visit")
    require({k: len(v) for k, v in out.items()} == story_review.EXPECTED, "review inventory changed")
    return out


def collect(first, second, log, content, earned, observer, ending):
    titles = [read_image(f) for f in (first, second)]
    require([r[0] for r in titles] == ["legacy1", "legacy2"], "use the two standalone US Legacy images in order")
    raw = log.read_bytes()
    lines = raw.decode("utf8").splitlines()
    require(not any("panicked at" in l or "test result: FAILED" in l for l in lines), "failed Windows test")
    for test in ("legacy_test::play_legacy_one", "legacy_test::play_legacy_two", "third_test::play_third"):
        require(lines.count(f"test {test} ... ok") == 1, f"missing single passing {test}")
    roots = re.findall(r"Trilogy test output [^\r\n]*?(third-run-\d+-\d+)", raw.decode("utf8"))
    require(len(roots) == 1, "missing or duplicate direct handoff")
    windows = hashlib.sha256((ROOT / "checks" / roots[0] / "start.sav").read_bytes()).hexdigest()
    replay = json.loads(earned.read_bytes())
    starts = handoffs(windows, replay["root"])
    story = timeline(lines)
    classic = comparison(lines)
    one = r3_first.audit(titles[0][2], content, lines)
    journal = r3_journal.audit(titles[1][2], content, lines)
    events = r3_events.audit(titles[1][2], content, lines)
    require(events["objective_visits"] == 166, "missing II area comparison")
    questions = review(story, one, journal)
    a, b = one["summary"], journal["counts"]
    require(a["meetings"] == 6 and a["escapes"] == 1 and a["dialogue_installed"]
            and a["dialogue_phases"] == a["expected_phases"] == 56
            and a["flare_checks"] == 5 and a["xp_only_matches"] == 2, "missing first-game branch coverage")
    require(b["verified_topics"] == b["topics"] == 43 and b["total_visits"] == 84
            and b["charged_hits"] == 6, "incomplete Journal checks")
    binary = hashlib.sha256(observer.read_bytes()).hexdigest()
    require(replay["observer"] == binary, "different native observer")
    native = r3_native.audit(earned)
    require(native["carry_verified"] and native["observer"] == binary, "missing III carry evidence")
    credits = r3_native.ending(ending, replay)
    counts = dict(objectives=len(story["observed"]), title_resumes=story["resumes"], classic=len(classic),
                  returns=sum(not r["locked"] for r in story["returns"].values()), locks=len(LOCKED),
                  delivery_orders=sum(ORDERS.values()),
                  first=a, journal=b, frames=native["frames"], saves=native["saves"], resumes=native["resumes"],
                  review_questions=sum(map(len, questions.values())), controller_credits=credits["credits_frames"],
                  ending_frames=credits["frames"], ending_reloads=len(credits["boots"]))
    return dict(schema=1, counts=counts, log_sha256=hashlib.sha256(raw).hexdigest(),
                timeline=story, review=questions, classic=classic, first=one, journal=journal, events=events,
                native=native, ending=credits, handoffs=starts,
                limits=one["limits"] + [
                    "The event graph is static. Only explicit runtime observations establish execution.",
                    "Classic comparisons use staged callbacks. Controller branches are reported separately.",
                    "The coverage figures do not certify visual, camera or source-game parity."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("first", "second", "log", "earned", "observer", "ending"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "userdata/content")
    parser.add_argument("--source-runs", type=Path, help="Private cold input and staged field observations")
    args = parser.parse_args()
    try:
        result = collect(args.first, args.second, args.log, args.content, args.earned, args.observer, args.ending)
        if args.source_runs:
            from . import r3_runtime
            result["cartridges"] = r3_runtime.join(args.source_runs, read_image(args.first)[2],
                                                   read_image(args.second)[2], result["first"], result["events"])
        payload = json.dumps(result, ensure_ascii=True, separators=(",", ":"))
        out = Path(tempfile.mkdtemp(dir=ROOT / "checks", prefix="r3-story-")) / "story.json"
        out.write_text(payload + "\n", encoding="ascii")
        print(json.dumps(result["counts"], indent=2))
        print("Private report", out)
    except (Invalid, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
