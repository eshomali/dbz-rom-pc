"""Reconcile the frozen R4 gaps with exact repeated controller observations."""
import argparse
from collections import Counter, defaultdict
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

from .r4_pixels import check_sample, digest, DIRECTIONS
from tools.inventory.rom import require
from tests.r4_branches import ROOT, INVENTORY, commands, private, targets, validate
from tests.r4_fighters import plans


def read(path):
    return json.loads(private(path).read_bytes())


def lines(path):
    with private(path).open("rb") as stream:
        yield from map(json.loads, stream)


def key(row):
    return row["sheet"], row["raw"]


def check_draw(row, track, end):
    check_sample(row, end)
    require(type(row["dir"]) is int and 0 <= row["dir"] < 4, "Invalid facing")
    face = DIRECTIONS[row["dir"]]
    require(row["raw"] == track["raw_index"] and any(
        (s["frame"], s.get("flip", False)) == (row["frame"], row["flip"])
        for s in track["directions"][face]), "Cel does not belong to selected motion")
    require(row["kind"] in ("actor", "enemy", "player", "hand", "scouter", "flight", "summon"), "Unknown role")


def verify_run(folder, inventory, tracks, shots, fixture=None, expected=None):
    """A plan must finish twice and both passes must agree on every logged draw."""
    folder = private(folder)
    proof = read(folder/"proof.json")
    require(proof["repeated"] is True and proof["inventory"] == inventory, "Stale or single run")
    for name, field in (("plan.json", "plan"), ("pixels.jsonl", "samples"), ("results.jsonl", "results"),
                        ("start.sav", "slot")):
        for directory in (folder, folder/"repeat"):
            path = private(directory/name)
            require((digest(path) if path.is_file() else None) == proof[field], f"Changed {path}")
    plan = read(folder/"plan.json")
    base = sum(count for mask, count in plan["base"])
    require(base == proof["base"] and (expected is None or plan["branches"] == json.loads(json.dumps(expected))), "Plan drift")
    validate(plan["branches"], base)
    if fixture:
        buttons = private(fixture/"buttons.txt")
        slot = private(fixture/"start.sav")
        require(proof["buttons"] == digest(buttons) and
                proof["slot"] == (digest(slot) if slot.is_file() else None), "Changed starting point")
        remaining = base
        prefix = []
        for mask, count in commands(buttons.read_text(encoding="ascii").strip()):
            prefix.append([mask, min(count, remaining)])
            remaining -= prefix[-1][1]
            if remaining == 0:
                break
        require(remaining == 0 and prefix == plan["base"], "Controller prefix mismatch")
        if not plan["branches"] and (fixture/"verified.json").exists():
            source = read(fixture/"verified.json")
            require(source["verified"] and source["frames"] == base and source["buttons"] == proof["buttons"],
                    "Incomplete baseline")
    bounds = {"base": (0, base)}
    for b in plan["branches"]:
        bounds[b["label"]] = (b["at"], b["at"] + sum(n for _, n in b["steps"]))
    results = list(lines(folder/"results.jsonl"))
    require(len(results) == len(bounds) and {x["label"]: x["tick"] for x in results} ==
            {k: t for k, (_, t) in bounds.items()}, "Unfinished controller trial")
    require(proof["frames"] == sum(t - a for a, t in bounds.values()) and
            proof["branches"] == len(bounds)-1, "Controller totals changed")
    count, observed, files = 0, set(), set()
    for row in lines(folder/"pixels.jsonl"):
        count += 1
        pair = key(row)
        if pair not in tracks:
            continue
        observed.add(pair)
        label, tick = row["label"], row["tick"]
        start, end = bounds[label]
        require(tick > start, "Capture precedes branch")
        check_draw(row, tracks[pair], end)
        if not row["file"]:
            continue
        require(row["file"] == f"pixels/{label}/{tick}.png", "Unexpected image path")
        image = private(folder/row["file"])
        require(image.is_relative_to(folder) and digest(image) == digest(private(folder/"repeat"/row["file"])),
                "Image changed between runs")
        files.add(pair)
        shot = dict(row, file=image.relative_to(ROOT).as_posix())
        if pair not in shots or shots[pair]["pixels"] < row["pixels"]:
            shots[pair] = shot
    require(count == proof["records"] and observed == files, "Missing witness")
    return dict(folder=folder.relative_to(ROOT).as_posix(), frames=proof["frames"], observer=proof["observer"],
                branches=proof["branches"], plan=proof["plan"], samples=proof["samples"], matched=len(files))


def exclusions(groups, wanted):
    """A role-only absence cannot exclude an appearance on a different controller."""
    by_action = defaultdict(list)
    for rows in groups:
        for row in rows:
            if key(row) in wanted:
                require(row["action"] == wanted[key(row)], "Action mapping changed")
                by_action[key(row)].append(row)
    out = {}
    for pair, rows in by_action.items():
        if all(r["status"] == "excluded" for r in rows):
            out[pair] = " / ".join(sorted({r["reason"] for r in rows}))
    return out

def fighter(sheet, raw):
    # Limit exclusions to the campaign selectors. Raw animation numbers
    # aren't script indexes (the tables deliberately skip 17).
    if sheet in (95, 96):
        return "open", "Failed Gogeta fusion. Check both museum collections, the dance and damage during its timer."
    if sheet == 107 and raw in (3, 10, 13):
        return "unused", "Form 1 is controlled by the ending sequence (s190, s311, s312). No such pose or free combat."
    if (sheet, raw) in ((255, 13), (262, 2)):
        return "unused", "Ending guest in s190. No matching script command or controllable form during the story."
    if raw == 17:
        return "open", "The normal player and scene tables skip 17. Test sustained banking in 0-50 with this form."
    if raw == 14:
        return "unused", "The player pose in s344 follows set_form(26) on a different sheet. No matching actor command."
    if (sheet, raw) == (278, 16):
        return "unused", "Videl is a tournament guest. No world flight or ID 15 glide for this guest."
    if raw == 16:
        return "open", "Check straight flight in 0-50 and scripted glides. Departure can revert a powered form."
    # A form record can revert while the actor still draws its powered
    # sheet. Leave raw 18 open until a knockdown is checked on screen.
    if (sheet, raw) == (276, 11):
        return "unused", "Form 40 has no higher transformation or scripted power-up. Its entry uses form 39."
    if (sheet, raw) == (120, 19):
        return "unused", "Gotenks has skills 7, 20, 13 and 23, then 22. None select raw 19 and no scene requests it here."
    if raw == 20 and sheet in (101, 103, 105, 261):
        return "unused", ("No equipped release selects raw 20. The Saiyaman change and its scene calls "
                          "use different forms. These forms cannot use Instant Transmission.")
    if raw == 21 and sheet in (98, 102, 104, 114):
        return "unused", ("The BearHug encounter in 7-6 uses tournament Gohan. No scene assigns "
                          "this hold to the listed form.")
    if sheet in (275, 276) and raw == 15:
        return "unused", "Vegito is confined to the Buu sequence, outside the scripted object interactions and tournament."
    if sheet == 275 and raw == 12:
        return "unused", "The fusion has no lower form. Reverting from the powered form plays on sheet 276."
    reasons = {
        1: "Check idle during the optional transformation.",
        4: "Try a different equipped skill and combat room.",
        9: "Need uninterrupted idle long enough to enter the resting pose.",
        10: "Take a hit during this form's active window.",
        11: "Test the next transformation with the later skill unlocked.",
        12: "Revert from the powered form when permitted.",
        13: "Check level-up and scripted reactions in this form.",
        15: "Check the takeoff pose in s134 or s515, including any automatic reversion.",
        18: "Check defeat before the active form expires and scripted knockdown.",
        19: "Test a charged skill during the active window.",
        20: "Check the equipped skill list and its release in combat.",
        21: "Check a successful bear hug or a scripted hold.",
        22: "Check the stone attack or a scripted fusion pose.",
    }
    return "open", reasons.get(raw, "No verified campaign selection for this form.")


# A script id and a sprite raw index are different namespaces. These
# exclusions follow the installed boss states, auxiliary handlers and
# scene commands. Leave untriggered but legal counters open.
BOSS_RULES = {
    (29, 22): "Broly's rock stun selects raw 21. The s436 knockdown uses ID 16 (raw 18).",
    (40, 15): "The waypoint glide is on the absorbed variant. No matching Super Buu pose command.",
    (40, 22): "No such pose on the base Super Buu states or scene commands.",
    (42, 13): "Type 118 uses the minion sequence. The power-up belongs to a different Buu phase.",
    (42, 16): "Field defeat holds the current pose. The battle KO selector prefers raw 18 on this sheet.",
    (42, 19): "Type 118 summons a separate minion. No charge command selects this pose.",
    (43, 17): "Types 119 and 120 have no raw 17 handler. The scene animation table skips it.",
    (43, 19): "The stretch and candy states belong to other Buu variants, outside types 119 and 120.",
    (43, 20): "The stretch and candy states belong to other Buu variants, outside types 119 and 120.",
    (43, 22): "s474 through s476 use script ID 21, which selects raw 23. No matching AI selector.",
    (64, 18): "Dabura uses the scripted defeat sequence. No raw 18 selection in the type 18 handlers.",
    (64, 20): "Dabura's counter selects raw 19. The s319 fireball uses scene ID 19 (raw 21).",
    (64, 22): "Dabura's spit, aiming and stun use raw 21. There is no raw 22 command.",
    (64, 23): "Dabura's spit, aiming and stun use raw 21. There is no raw 23 command.",
}


def resolve(pair, sheet, shots, excluded, cast):
    if pair in shots:
        item = shots[pair]
        return "visible", f"{item['kind']} in {item['label']} at {item['tick']}, {item['pixels']} changed pixels"
    if sheet["pack"] != "base":
        require(pair in excluded, f"Unresolved guided action {pair}")
        return "unused", excluded[pair]
    if sheet.get("forms"):
        return fighter(*pair)
    row = cast[pair]
    if row["status"] == "pending" and pair in BOSS_RULES:
        return "unused", BOSS_RULES[pair]
    status = {"unbound": "unused", "not_selected": "unused", "hidden": "transparent", "pending": "open"}
    require(row["status"] in status, f"No corroboration for {pair}")
    return status[row["status"]], row["reason"]


def collect(root, path, source, extra, enemies):
    data = read(path)
    inventory = digest(path)
    wanted = targets(data)
    require(len(wanted) == 1052, "Use the original 1,052 gap inventory")
    sheets = data["sheets"]
    tracks = {pair: sheets[str(pair[0])]["animations"][name] for pair, name in wanted.items()}
    outfits = read(root/"outfits/report.json")
    opponents = read(root/"enemies/report.json")
    cast = read(root/"cast/proof.json")
    require(cast["inventory"] == inventory, "Stale cast report")
    excluded = exclusions([outfits["rows"], opponents["rows"]], wanted)
    motion = {key(a): a for a in cast["motions"]}
    require(len(motion) == len(cast["motions"]) == 426, "Incomplete non-roster scope")
    shots, runs = {}, []

    def add(folder, fixture=None, expected=None):
        item = verify_run(folder, inventory, tracks, shots, fixture, expected)
        runs.append(item)
        return item

    for name in [f"run{n:03}" for n in range(35)] + ["travel", "retry"]:
        add(root/"baseline"/name, (source if name.startswith("run") else extra)/name, [])
    for group, n, steps in plans():
        name = f"run{n:03}"
        add(root/group/name, source/name, steps)
    for p in cast["runs"]:
        require(add(ROOT/p["path"])["plan"] == p["plan"], "Cast plan changed")
    for p in outfits["runs"]:
        require(add(root/"outfits"/p["run"])["plan"] == p["plan"], "Outfit plan changed")
    for p in opponents["runs"]:
        require(add(enemies/p["run"])["plan"] == p["plan"], "Opponent plan changed")
    add(root/"finalRestore", expected=[dict(at=16232, label="mallet",
        steps=[[256, 15], [0, 6], [16, 3], [0, 3], [16, 55], [0, 42]])])
    add(root/"scenes/run013", source/"run013", [
        dict(at=304898, label="janemba_retry", steps=list(commands("A,N3,"*1800+"N80")))])
    require(len({r["folder"] for r in runs}) == len(runs), "Repeated trial folder")
    rows = []
    for pair, name in sorted(wanted.items()):
        s = sheets[str(pair[0])]
        state, reason = resolve(pair, s, shots, excluded, motion)
        group = "Guided" if s["pack"] != "base" else "Roster" if s.get("forms") else "Cast"
        rows.append(dict(sheet=pair[0], raw=pair[1], actor=s["name"], action=name, group=group,
                         pack=s["pack"], status=state, reason=reason, shot=shots.get(pair)))
    no_role = {key(r) for r in opponents["rows"] if not r["roles"] and r["status"] == "excluded"}
    unbound = [r for r in rows if r["status"] == "unused" and
               ((r["group"] == "Guided" and key(r) in no_role)
                or (key(r) in motion and motion[key(r)]["status"] == "unbound"))]
    require(not {r["sheet"] for r in unbound}.intersection(k for k, _ in shots),
            "An unbound sheet has a controller witness. Review the role map.")
    for row in unbound:
        row["status"] = "unbound"
    counts = dict(status=Counter(r["status"] for r in rows),
                  unbound_sheets=sorted({r["sheet"] for r in unbound}), groups={
        name: Counter(r["status"] for r in rows if r["group"] == name)
        for name in ("Guided", "Roster", "Cast")}, runs=len(runs),
        branches=sum(r["branches"] for r in runs), frames=sum(r["frames"] for r in runs))
    return dict(schema=1, inventory=inventory, summary=counts, runs=runs, rows=rows)

def page(report, report_dir):
    """Offline reviewer. Load only the requested local witness."""
    def option(value, label):
        return f'<option value="{value}">{label}</option>'

    summary = report["summary"]
    statuses = ("open", "visible", "unbound", "unused", "transparent", "story", "launcher",
                "command", "dojo", "fixture", "excluded", "hidden", "inactive")
    filters = "".join(option(k, f"{k.title()} ({summary['status'][k]})")
                      for k in statuses if summary["status"].get(k))
    body = []
    for row in report["rows"]:
        shot = row["shot"]
        detail = ""
        if shot:
            link = quote(os.path.relpath(private(ROOT/shot["file"]), report_dir).replace(os.sep, "/"))
            detail = f'<a href="{link}" target="_blank" rel="noopener">Frame {shot["tick"]}</a><br>'
        for caption, image in row.get("controls", []):
            link = quote(os.path.relpath(private(ROOT/image["file"]), report_dir).replace(os.sep, "/"))
            detail += f'<a href="{link}" target="_blank" rel="noopener">{escape(caption)} {image["tick"]}</a><br>'
        fields = (row["group"], f'{row["sheet"]} · {row["actor"]}', f'{row["raw"]} · {row["action"]}',
                  row["status"], row["reason"])
        cells = "".join(f"<td>{escape(t)}</td>" for t in fields)
        body.append(f'<tr data-status="{row["status"]}">{cells}<td>{detail}</td></tr>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>R4 motion evidence</title>
<style>
body{margin:0;background:#111827;color:#edf0fa;font:15px/1.45 system-ui}
main{padding:0 4vw 3rem}h1{letter-spacing:-.035em;margin-bottom:.3em}
p{max-width:78ch;color:#c3cfe1}header{position:sticky;top:0;background:#111827;padding:.9rem 0}
input,select{font:inherit;color:inherit;background:#20304b;border:1px solid #586783;padding:.55rem;border-radius:.4rem}
section{overflow:auto}table{border-collapse:collapse;width:100%;min-width:760px}
th,td{padding:.6rem;text-align:left;border-bottom:1px solid #344155}
th{color:#a7c6e8}td:nth-child(4){font-weight:600}td:last-child{white-space:nowrap}
tr[data-status=open] td:nth-child(4){color:#fcd385}
a,tr[data-status=visible] td:nth-child(4),tr[data-status=story] td:nth-child(4){color:#87e6cf}
tr[data-status=fixture] td:nth-child(4){color:#fcd385}
@media(max-width:600px){header{display:grid;gap:.4rem}}
</style><main><h1>R4 motion evidence</h1>
""" + (f"<p>{escape(report['legend'])}</p>" if "legend" in report else """
<p>One row per previously unmatched action. Visible means an exact repeated draw.
Unbound indicates no campaign assignment found for the sheet. Unused indicates a controller
or script excludes the action on an assigned sheet. Transparent means all authored frames are blank.
Open means there is no decisive evidence yet.</p>""") + """
<header><input id="q" type="search" aria-label="Filter rows" placeholder="Actor, sheet or move">
<select id="status" aria-label="Status"><option value="">All statuses</option>""" + filters + """
</select> <output id="count" aria-live="polite"></output></header>
<section><table><thead><tr><th>Scope<th>Sheet and actor<th>Motion<th>Status<th>Evidence<th>Capture</tr></thead>
<tbody>""" + "".join(body) + """</tbody></table></section></main>
<script>
const q=document.getElementById("q"), select=document.getElementById("status")
const rows=Array.from(document.querySelectorAll("tbody tr"))
function filter(){
  let n=0
  for(const row of rows){
    row.hidden=(select.value && row.dataset.status!==select.value) ||
      !row.textContent.toLowerCase().includes(q.value.toLowerCase().trim())
    if(!row.hidden) n++
  }
  document.getElementById("count").value=n+" of "+rows.length
}
function fromHash(){
  const value=location.hash.slice(1)
  select.value=Array.from(select.options).some(o=>o.value===value)?value:""
  filter()
}
select.onchange=()=>{location.hash=select.value; filter()}
window.onhashchange=fromHash
q.oninput=filter
fromHash()
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT/"checks/r4next")
    parser.add_argument("--source", type=Path, default=ROOT/"checks/r4close/stable")
    parser.add_argument("--extra", type=Path, default=ROOT/"checks/r4close/scriptProof")
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    parser.add_argument("--enemies", type=Path)
    parser.add_argument("--require-closed", action="store_true")
    args = parser.parse_args()
    root = private(args.root)
    report = collect(root, private(args.inventory), private(args.source), private(args.extra),
                     private(args.enemies or root/"enemies/after/final"))
    output = private(root/"review")
    output.mkdir(exist_ok=True)
    (output/"motions.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    (output/"index.html").write_text(page(report, output), encoding="utf8")
    print(json.dumps(report["summary"]))
    require(not args.require_closed or not report["summary"]["status"].get("open"), "Open motions remain")


if __name__ == "__main__":
    main()
