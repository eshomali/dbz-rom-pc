"""Offline reconciliation of the authored routes with the two Legacy images."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import tempfile

from tools.inventory.rom import Invalid, read_image, require
from . import route, story_first, story_second

ROOT = Path(__file__).resolve().parents[2]


def _attach_steps(result, steps):
    """Keep route order and fail on missing, duplicate or reordered evidence."""
    rows = result["steps"]
    require(len({row["id"] for row in rows}) == len(rows), "duplicate story evidence")
    require(len(rows) == len(steps), "incomplete step coverage")
    for index, (row, step) in enumerate(zip(rows, steps), 1):
        require(row["id"] == step["id"] and row["after"] == step["after"],
                "story evidence does not follow the authored route")
        row.update(order=index, label=step["label"], location=step["location"],
                   path=step["path"], anchor=step["anchor"], args=list(step["args"]),
                   fight_target=step["level"])
    return result


def audit(paths):
    images = {}
    for path in paths:
        game, _, image = read_image(path)
        require(game not in images, "duplicate game")
        images[game] = image
    require({"legacy1", "legacy2"} <= images.keys(), "both standalone Legacy images are required")
    routes = route.read_routes()
    result = dict(schema=2, buu_identity_checked="buu" in images)
    for game, reader in (("legacy1", story_first), ("legacy2", story_second)):
        steps = routes[game]
        result[game] = _attach_steps(reader.reconcile(images[game], steps), steps)
    result["scope"] = ("Static evidence for Legacy I and II. Links include editorial associations. "
                       "The third game's story and live gameplay are outside this report.")
    rows = list(records(result))
    result["summary"] = dict(steps=sum(len(result[k]["steps"]) for k in ("legacy1", "legacy2")),
                             categories=dict(Counter(row["kind"] for row in rows)),
                             exceptions=dict(Counter(row["kind"] for row in rows if row["review"])))
    return result


def _row(game, kind, data, title="", links=(), review=False, key=None):
    return dict(game=game, kind=kind, id=key or data["id"], title=title,
                status=data.get("classification", "source"), review=bool(review),
                links=list(dict.fromkeys(links)), detail=data)


def records(report):
    """Join IDs in both directions without inferring that a link executes a script."""
    first, second = report["legacy1"], report["legacy2"]
    reverse = defaultdict(list)
    for game, source in (("I", first), ("II", second)):
        for step in source["steps"]:
            links = step["links"] + step.get("quests", [])
            for link in links:
                reverse[link].append(step["id"])
            title = f'{step["order"]:03}  {step["label"]} · {step["location"]} · {step["path"]}'
            review = step["classification"] in {"review", "outside_journal", "adaptation"}
            if game == "I" and step["id"] in first["unknowns"]["actor_mismatches"]:
                review = True
            yield _row(game, "Step", step, title, links, review)
    for q in first["quests"]:
        title = f'{len(q["tasks"])} tasks · {len(q["actions"])} actions'
        yield _row("I", "Quest", q, title, q["steps"] + q["prerequisites"], not q["steps"])
    for d in first["dependencies"]:
        yield _row("I", "Prerequisite", d, d["quest"] + " requires " + d["requires"],
                   [d["step"]] + d["sources"], d["classification"] != "earlier-anchor",
                   key=d["quest"] + "/" + d["requires"])
    for c in first["conversations"]:
        title = f'{c["entries"]} entries · {len(c["untraced"])} untraced'
        callers = [ref for call in c["calls"] for ref in call["sources"]]
        yield _row("I", "Conversation", c, title, reverse[c["id"]] + callers, c["untraced"])
    for s in first["scenes"]:
        title = f'{s["operations"]} operations · {len(s["calls"])} conversation calls'
        links = s["quests"] + [f'set{c["conversation"]:02}' for c in s["calls"]]
        yield _row("I", "Scene", s, title, links, not s["quests"])
    for j in second["journal"]:
        yield _row("II", "Journal", j, j["category"] + " · " + j["topic"], j["links"], not j["links"])
    for b in second["balls"]:
        yield _row("II", "Pickup", b, f'Area {b["area"]} · flag {b["flag"]}', reverse[b["id"]])
    yield _row("II", "Finale", second["games"], "Gate, party changes and forced switches", key="games")
    yield _row("II", "Bonus", second["bonus"], "Sixth party slot", key="bonus")


def render(report):
    limits = report["legacy1"]["unknowns"]["limits"] + report["legacy2"]["unknowns"]
    view = dict(rows=list(records(report)), scope=report["scope"], limits=limits,
                verified=report["buu_identity_checked"])
    data = json.dumps(view, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return HTML.replace("{{REPORT}}", data)


def export(report, checks):
    checks.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with tempfile.TemporaryDirectory(dir=checks, prefix="writing-") as temp:
        folder = Path(temp)
        (folder / "index.html").write_text(render(report), encoding="utf8", newline="\n")
        (folder / "story.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
        dest = checks / ("phase8d-" + stamp + "-" + folder.name.removeprefix("writing-"))
        folder.rename(dest)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare both Legacy routes with original source records.")
    parser.add_argument("first", type=Path, metavar="ALGE")
    parser.add_argument("second", type=Path, metavar="ALFE")
    parser.add_argument("third", type=Path, nargs="?", metavar="BG3E", help="optional identity check only")
    args = parser.parse_args(argv)
    paths = [args.first, args.second] + ([args.third] if args.third else [])
    try:
        report = audit(paths)
        dest = export(report, ROOT / "checks")
    except Invalid as exc:
        parser.error(str(exc))
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError, StopIteration):
        parser.error("unreadable or inconsistent source, route or output folder")
    print(f'Indexed {report["summary"]["steps"]} Legacy steps. {report["scope"]}')
    if report["buu_identity_checked"]:
        print("Third image identity verified.")
    print(f"Open checks/{dest.name}/index.html or story.json in the same directory.")


HTML = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Legacy story review</title>
<style>
body{margin:auto;max-width:1180px;padding:1.5rem;background:#101b27;color:#e9eff4;font:16px/1.5 system-ui}
h1{margin:.3rem 0;font-size:clamp(1.7rem,5vw,2.6rem)}p,li,small{color:#beccd7}
small{letter-spacing:.14em;font-weight:bold}form{position:sticky;top:0;padding:.9rem 0;background:#101b27;
display:flex;align-items:center;gap:.65rem;flex-wrap:wrap}input,select,button{background:#1d3044;color:inherit;
border:1px solid #59748a;border-radius:.38rem;font:inherit;padding:.45rem .7rem}
input[type=search]{flex:1;min-width:12rem}select,button,summary{cursor:pointer}button:hover{background:#37516a}
details{border-bottom:1px solid #314356;padding:.65rem .35rem}details[open]{background:#17293b}
summary:hover{color:white}b{color:#72dfcb;margin-right:1rem}em{color:#ffca80;font-style:normal}
span{color:#b1c8db;font-size:.9rem;margin-left:.6rem}pre{white-space:pre-wrap;overflow-wrap:anywhere;
max-height:55vh;overflow:auto;background:#0d1722;padding:1rem}#rows button{padding:.16rem .45rem;margin:.6rem .3rem 0 0}
output{color:#72dfcb}summary{overflow-wrap:anywhere}
</style>
<small>PHASE 8D · OFFLINE REVIEW</small>
<h1>Legacy story review</h1>
<p id="scope"></p>
<details><summary>Reading the evidence</summary>
<p>Steps follow route order within each game. Expand a row for source metadata. Choose a linked ID
to find related rows. Exceptions include steps outside the journal, source gaps and prerequisites that
share or fall outside the route chain. Each is a review prompt. Some changes are intentional.</p>
<ul id="limits"></ul></details>
<form id="filters">
<input id="search" type="search" aria-label="Filter records" placeholder="Find a step, quest, event, flag or area">
<select id="game" aria-label="Game"><option value="">Both games</option>
<option value="I">Legacy I</option><option value="II">Legacy II</option></select>
<select id="kind" aria-label="Record type"><option value="">All records</option></select>
<label><input type="checkbox" id="review"> Exceptions</label>
<button type="reset">Clear</button></form>
<output id="count" aria-live="polite"></output>
<main id="rows"></main>
<script type="application/json" id="report">{{REPORT}}</script>
<script>
const el=id=>document.getElementById(id)
const report=JSON.parse(el('report').textContent)
const entries=report.rows.map(r=>({row:r, search:JSON.stringify(r).toLowerCase()}))
function add(parent,tag,text){
  const node=document.createElement(tag)
  node.textContent=text
  parent.append(node)
  return node
}
el('scope').textContent=report.scope+(report.verified?' Third image identity checked.':'')
report.limits.forEach(limit=>add(el('limits'),'li',limit))
for(const kind of new Set(report.rows.map(r=>r.kind)))add(el('kind'),'option',kind)
function draw(){
  const words=el('search').value.toLowerCase().trim().split(/\s+/)
  const game=el('game').value, kind=el('kind').value, review=el('review').checked
  const rows=entries.filter(({row:r,search})=>(!game||game===r.game)&&(!kind||kind===r.kind)
    &&(!review||r.review)&&words.every(w=>search.includes(w)))
  el('count').textContent=rows.length+' of '+entries.length+' rows · '+rows.filter(x=>x.row.review).length+' exceptions'
  const box=document.createDocumentFragment()
  for(const {row:r} of rows){
    const d=add(box,'details',''), s=add(d,'summary','')
    add(s,'b',r.game+' / '+r.kind+' · '+r.id)
    s.append(r.title)
    if(r.links.length)add(s,'span',r.links.length===1?r.links[0]:r.links.length+' links')
    add(s,r.review?'em':'span','  '+r.status+(r.review?' · review':''))
    if(r.detail.note)add(d,'p',r.detail.note)
    for(const link of r.links){
      const btn=add(d,'button',link)
      btn.onclick=()=>{
        el('game').value=el('kind').value=''
        el('review').checked=false
        el('search').value=link
        draw()
        el('filters').scrollIntoView()
      }
    }
    d.ontoggle=()=>{if(d.open&&!d.querySelector('pre'))add(d,'pre',JSON.stringify(r.detail,null,2))}
  }
  el('rows').replaceChildren(box)
}
el('filters').oninput=draw
el('filters').onreset=()=>setTimeout(draw,0)
el('filters').onsubmit=e=>e.preventDefault()
draw()
</script></html>"""


if __name__ == "__main__":
    main()
