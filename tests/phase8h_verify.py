"""Replay a clean 8H release journey in one observer process and compare every slot."""
import argparse
import json
from pathlib import Path
import subprocess

from campaign import check, ROOT, EXE, CONTENT
from legacy_one import read
from phase8h import SLOT, environment, plan
from phase8h_complete import exchanges, permanent, native_flags
from r4_replay import digest, private
from r6_journal import EXPECTED
from replay_trace import commands, test_binary
from story_journal import PAGES


def journal(doc):
    progress = doc["progress"]
    claims = [v for v in progress["rewards"] if v.startswith("optional.")]
    expected = EXPECTED | {f"optional.{i}" for page in PAGES for i in page}
    expected |= {f"optional.{i}" for i in (*range(244, 272), 1190)}
    check(len(claims) == 113 and set(claims) == expected, "Missing or repeated Journal rewards")
    check({"ii.field.322", "ii.field.67", "iii.credits"} <= set(progress["events"]),
          "Missing guard drop, guest switch or credits")
    check(len(progress["quests"]) == 166 and set(progress["quests"].values()) == {"complete"},
          "Incomplete postgame objectives")


def museum(story):
    def flag(i):
        return story["flags"][i // 8] & (1 << (i % 8))

    check(all(flag(i) for i in range(216, 258)) and not any(story["supplies"][43:83]),
          "Missing donation or undelivered exhibit")
    check(all(12 in story["chars"][i]["skills"] for i in (0, 4)), "Missing Gogeta skill")


def sample_gaps(lines, timing):
    """Separate file growth from launch and shutdown, even for short runs."""
    check(lines and lines[0] == "seconds,state_bytes", "Missing timing header")
    last = size = longest = 0
    for line in lines[1:]:
        timestamp, length = line.split(",")
        now, current = float(timestamp), int(length)
        check(last < now <= timing["seconds"] + .001 and current > size, "Invalid timing sample")
        if size:
            longest = max(longest, now - last)
        else:
            check(timing["startup"] is not None and abs(now - timing["startup"]) < .001,
                  "Changed first progress time")
        last, size = now, current
    check(bool(size) == (timing["startup"] is not None), "Missing progress timing")
    if not size:
        return 0, 0
    tail = max(0, timing["seconds"] - last)
    check(max(tail, longest) <= timing["longest_poll_gap"] + .002, "Inconsistent polling gap")
    return longest, tail


def verify_run(directory, result):
    route = plan(directory / "plan.json", archive=directory)
    records = result["legs"]
    check(route["route"] == result["route"] and len(records) == len(route["legs"]),
          "Incomplete route or changed plan")
    previous = None
    credits = False
    achieved = set()
    for row, expected in zip(records, route["legs"]):
        name = expected["name"]
        part = private(directory / name)
        target = part / "result.sav"
        check(row["name"] == name and row["before"] == previous and row["after"] == digest(target)
              and row["after"] != previous, f"Broken save chain at {name}")
        check(row["buttons"] == expected["sha256"] == digest(part / "buttons.txt")
              and row["frames"] == expected["frames"], f"Changed controls at {name}")
        doc = read(target, expected["room"])
        complete = {k for k, v in doc["progress"]["quests"].items() if v == "complete"}
        check(len(complete) == expected["quests"] and achieved <= complete,
              f"Lost or changed objective at {name}")
        achieved = complete
        current = "iii.credits" in doc["progress"]["events"]
        check(current == expected["credits"] and not (credits and not current), "Credits mismatch")
        story = doc["story"]
        fields = dict(room=doc["room"], quests=len(complete), credits=current,
                      levels=[c["rec"]["level"] for c in story["chars"][:5]],
                      time=story["play_frames"], zenie=story["zenie"],
                      claims=sum(r.startswith("optional.") for r in doc["progress"]["rewards"]))
        for key, value in fields.items():
            check(row[key] == expected.get(key, value) == value, f"Changed {key} at {name}")
        timing = row["timing"]
        check(timing["dumps"] == max(1, row["frames"] // 900) and timing["seconds"] > 0
              and (timing["startup"] or 0) < 120 and (timing["longest_poll_gap"] or 0) < 10,
              f"Missing samples or slow release at {name}")
        previous, credits = row["after"], current
    check(credits and previous == digest(directory / "profile" / SLOT), "Missing final Continue")
    check(sum(r["credits"] for r in records) >= 2 and
          all(r["room"] == "iii.field.4.1.1" for r in records[-2:]), "Missing West City return and reload")
    count = {"main": 141, "mixed": 149, "full": 166}[route["route"]]
    check(len(doc["progress"]["quests"]) == count
          and set(doc["progress"]["quests"].values()) == {"complete"}, "Unexpected quest state")
    if route["route"] == "full":
        journal(doc)
        museum(doc["story"])
    return route


def observe(directory, route, binary):
    for info in route["legs"]:
        path = private(directory / info["name"] / "masks.txt")
        with path.open("x", encoding="ascii") as stream:
            for key, n in commands(info["buttons"]):
                print(f"{key},{n}", file=stream)
    env = dict(environment(), WF_8H_RUN=str(directory))
    with (directory / "observer.log").open("xb") as output:
        subprocess.run([binary, "--exact", "replay_test::phase8h::campaign", "--ignored",
                        "--nocapture", "--test-threads=1"], env=env, cwd=ROOT, check=True,
                       stdout=output, stderr=subprocess.STDOUT, timeout=3600)
    (directory / "observer/build.txt").write_text(digest(binary), encoding="ascii")


def outcome(rows, expected):
    check(len(rows) == len(expected), "Missing observation")
    total = 0
    titles, deaths, endings, clears, pickups = [], [], [], [], []
    visits = set()
    for entry, leg in zip(rows, expected):
        check(entry["leg"] == leg["name"] and entry["frames"] == leg["frames"]
              and entry["total"] == total + entry["frames"], "Wrong replay boundary")
        check(entry["slowest_us_frame"][0] < 10_000_000, "Simulation stalled")
        titles.extend(total + t for t in entry["titles"])
        # The title map recreates the defeated actor at zero HP. That is
        # evidence of the same loss, not a second defeat.
        deaths.extend(total + t for t, _, area in entry["zero_hp"]
                      if not (t in entry["titles"] and area == [1, 1, 1]))
        endings.extend(total + t for t in entry["credits"])
        clears.extend(total + t for t in entry["clear"])
        pickups.extend((total + t, item) for t, _, item, a, b in entry["exhibits"] if b > a)
        visits.update(map(tuple, entry["visits"]))
        total += entry["frames"]
    check(len(endings) == 1 and clears and titles and clears[0] < endings[0] < titles[-1] < total,
          "Bad ending order")
    # Postgame excursions can also end in defeat. Only the return from
    # credits has no associated KO.
    causes = sorted([*deaths, endings[0]])
    check(len(titles) == len(causes), "Review KOs against title returns")
    for i, cause in enumerate(causes):
        check((titles[i-1] if i else 0) < cause < titles[i], "Wrong retry order")
    return dict(frames=total, deaths=deaths, title_returns=titles, credits=endings[0],
                cleared=clears[0], locations=len(visits), pickups=sorted({row[1] for row in pickups}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--review-only", action="store_true")
    args = parser.parse_args()
    directory = private(args.release)
    result = json.loads((directory / "run.json").read_bytes())
    check(result["release"] == digest(EXE), "Changed candidate")
    route = verify_run(directory, result)
    if not args.review_only:
        binary = (args.exe or test_binary()).resolve(strict=True)
        print("Observer", digest(binary), flush=True)
        observe(directory, route, binary)
    log = (directory / "observer.log").read_bytes()
    check(b"test result: ok. 1 passed" in log, "Incomplete observer")
    f = directory / "observer/meter.jsonl"
    rows = [json.loads(line) for line in f.read_bytes().splitlines()]
    summary = outcome(rows, result["legs"])
    if result["route"] == "full":
        check(summary["pickups"] == list(range(43, 83)), "Missing museum pickup observations")
        summary.update(exchanges(rows))
        final = read(directory / "profile" / SLOT, "iii.field.4.1.1")
        permanent(final["progress"])
        scripts = (CONTENT / "base/scripts").glob("*/*.rhai")
        summary["native_flags"] = native_flags((p.read_text("utf8") for p in scripts),
                                               final["story"]["flags"])
        check(summary["native_flags"] == 271, "Check installed native script inventory")
    check(digest(directory / "observer" / SLOT) == digest(directory / "profile" / SLOT)
          == result["legs"][-1]["after"], "Final slot mismatch")
    timings = [r["timing"] for r in result["legs"]]
    gaps = [sample_gaps((directory / r["name"] / "time.csv").read_text("ascii").splitlines(),
                        r["timing"]) for r in result["legs"]]
    summary.update(observer=(directory / "observer/build.txt").read_text(), release=result["release"],
                   between_writes_seconds=round(max(g for g, _ in gaps), 4),
                   last_write_to_exit_seconds=round(max(t for _, t in gaps), 4),
                   launches=len(rows), samples=sum(t["dumps"] for t in timings),
                   release_seconds=round(sum(t["seconds"] for t in timings), 3),
                   longest_gap_seconds=max(t["longest_poll_gap"] or 0 for t in timings),
                   first_progress_seconds=max(t["startup"] or 0 for t in timings),
                   max_step_us=max(r["slowest_us_frame"][0] for r in rows))
    (directory / "verified.json").write_text(json.dumps(summary, indent=2), encoding="ascii")
    print(result["route"], summary["frames"], "steps,", len(summary["deaths"]), "defeats,",
          len(summary["pickups"]), "distinct exhibits,", len(rows), "matching saves")


if __name__ == "__main__":
    main()
