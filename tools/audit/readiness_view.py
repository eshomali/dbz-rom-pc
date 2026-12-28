"""Single-file private browser. Treat all installed metadata as text."""
import json


def render(report):
    data = json.dumps(report, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    return PAGE.replace("{{DATA}}", data)


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Trilogy · Readiness</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:2% 4%;background:#f3f5fa;color:#15233c}
h1{margin-bottom:0;font-size:27px}p{max-width:94ch}h2{font-size:18px}
form,article{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap}
form{background:#162541;padding:12px;border-radius:8px;margin:1em 0;position:sticky;top:0}
input,select,button{font:inherit;background:white;border:1px solid #ced6e1;padding:.45rem;border-radius:4px}
input{flex:1}article{margin:10px 0}button,summary,select{cursor:pointer}small{display:block;color:#415274}
strong,a{color:#005a75}table{border-collapse:collapse;background:white;width:100%;margin:1rem 0}
td,th{padding:10px;vertical-align:top;border-bottom:1px solid #d9dfec;text-align:left;overflow-wrap:anywhere}
th{background:#dae1eb}td:first-child{width:18%}td:nth-child(2){width:17%}td:last-child{width:30%}
pre{white-space:pre-wrap;overflow-wrap:anywhere;max-width:53ch}summary{color:#005a75}
</style>
<h1>Trilogy · Readiness</h1><p id="scope"></p>
<a href="historical.json">Historical inventory</a> · <a href="readiness.json">Current inventory and evidence</a>
<details><summary>Totals, layers and reference limits</summary><p id="limits"></p><pre id="totals"></pre></details>
<form id="filters">
<select id="section" aria-label="Table"></select>
<select id="game" aria-label="Game"></select>
<select id="category" aria-label="Category"></select>
<select id="status" aria-label="Status"></select>
<select id="owner" aria-label="Owner"></select>
<input id="query" type="search" aria-label="Search all fields" placeholder="Find ID, variant, evidence or trace">
</form>
<article><button id="prev">Previous</button><button id="next">Next</button><strong id="matches"></strong></article>
<table><thead><tr><th>Source / variant</th><th>Assessment</th><th>Evidence</th><th>Next trace</th></tr></thead>
<tbody id="body"></tbody></table>
<script type="application/json" id="data">{{DATA}}</script>
<script>
"use strict";
const el=id=>document.getElementById(id), data=JSON.parse(el('data').textContent), size=80;
const sections={
  "Inventory":data.active,
  "Story review":data.story.rows.map(r=>({...r,status:r.classification,category:r.kind})),
  "II travel":data.travel.second.map(r=>({...r,game:"II",category:r.kind,status:r.mounted?"mounted":"excluded",
    variant:r.from+" → "+r.to,evidence:r.reason,state:JSON.stringify(r.rect)})),
  "Era sheets":Object.values(data.art.sheets).map(r=>({...r,category:r.style,status:r.layer,
    variant:r.uses.join(", "),evidence:JSON.stringify(r.adapted)})),
  "Journal":Object.entries(data.travel.journal).map(([k,r])=>({...r,id:k,category:"stop",game:"II",
    status:r.adapted?"adapted anchor":"matching anchor",owner:"R7",evidence:"Area "+r.area+" at "+r.xy,
    trace:"Check access, cancellation, award, return and reload."})),
  "Layers":data.layers.map(r=>({...r,id:r.name,category:"pack",evidence:r.files+" files, "+r.effective+" winning paths",
    status:Object.keys(r.shadows).length+" shadowed paths"}))
};
if(data.fields?.progression){
  sections["Door progression"]=data.active.filter(r=>r.category==="gate").map(r=>{
    if(r.game==="legacy2" && r.campaign_summary){
      return {...r,id:r.register,variant:r.id,...r.campaign_summary,state:r.evidence};
    }
    if(r.earned){
      const e=r.earned, c=e.crossing, d=e.denials[0];
      const at=(entry,frame)=>data.fields.earned.runs[entry.run].directory+" at frame "+frame.toLocaleString("en-US");
      const status=c?"Crossed in replay":d?"Refusal only":e.returns.length?"Return only":"No crossing";
      const evidence=[];
      if(c)evidence.push("Level "+c.level+" · "+c.xp.toLocaleString("en-US")+" XP · "+
        c.position.join(", ")+" → "+c.end.join(", ")+" in "+at(c,c.crossing)+".");
      if(d)evidence.push((d.reason==="level"?"Blocked below level "+d.required+" at level "+d.level:
        "Blocked with another fighter")+" in "+at(d,d.push_frame)+".");
      if(e.returns.length)evidence.push("Southbound return in "+at(e.returns[0],e.returns[0].crossing)+".");
      if(!c)evidence.push("A northbound crossing still needs a replay.");
      return {...r,id:r.register,variant:r.id,status,evidence:evidence.join(" "),state:r.state};
    }
    const status=r.roster_windows?(r.register==="Label2"?"Shared display":
      r.register==="II20"?"Guest drills":"Guided roster measured"):r.tournament?"Played through":"Staged only";
    const evidence=r.roster_windows?Object.entries(r.roster_windows).map(([route,v])=>{
      if(!v.first)return route+" · "+v.status;
      const start=route+" · "+v.first.objective+" at level "+v.first.level;
      if(r.register==="Label1")return start+", character check only";
      return v.first.shortfall?start+", "+v.first.shortfall+" XP short of source requirement, qualified at "+
        v.qualified.objective:start+", source level already met";
    }).join(". "):r.tournament?"Reached level 65 during the tournament route and opened the gate.":
      "Training estimate only. "+r.training_projection.last_level_xp+" XP for the last level.";
    return {...r,id:r.register,variant:r.id,status,evidence,
      state:r.evidence};
  });
}
const add=(parent,tag,text)=>{const node=document.createElement(tag);node.textContent=text??"";parent.append(node);return node};
el("scope").textContent=data.scope;el("limits").textContent=data.story.scope+" "+data.art.guest;
if(data.summary.r2){
  const n=data.summary.r2;
  el("scope").textContent="R2 · "+n.pending+" of "+n.records+" field records unresolved. "+
    n.native_gates_awaiting_earned_run+" of 26 native wall stages still need an earned-level run. "+
    (data.fields.earned?"Native replay covers "+data.fields.earned.frames.toLocaleString("en-US")+
      " frames across "+Object.keys(data.fields.earned.runs).length+" runs including branches. ":"")+
    "Door progression shows each result. Roster opportunities assume map access. "+data.scope;
}
el("totals").textContent=JSON.stringify(data.summary,null,2);
const keys=["game","category","status","owner"];
let rows=[],matches=[],offset=0;
function display(){
  const body=el("body");body.replaceChildren();
  el("matches").textContent=(matches.length?offset+1:0)+"–"+Math.min(matches.length,offset+size)+" of "+matches.length;
  el("prev").disabled=!offset;el("next").disabled=offset+size>=matches.length;
  for(const r of matches.slice(offset,offset+size)){
    const tr=add(body,"tr"),key=add(tr,"td"),status=add(tr,"td");
    add(key,"strong",[r.game,r.category,r.id].filter(v=>v!==undefined).join(" · "));
    if(r.variant!==r.id)add(key,"small",r.variant);
    add(status,"strong",r.status);add(status,"small",r.owner);
    if(r.previous)add(status,"small","8A · "+r.previous);
    const cell=add(tr,"td",r.evidence);add(cell,"small",r.state);
    const detail=add(cell,"details");add(detail,"summary","Record and links");
    detail.ontoggle=()=>{if(detail.open&&detail.children.length===1)add(detail,"pre",JSON.stringify(r,null,2))};
    add(tr,"td",r.trace);
  }
}
function filter(){
  const q=el("query").value.toLowerCase().trim();
  matches=rows.filter(([r,s])=>keys.every(k=>!el(k).value||r[k]===el(k).value)&&s.includes(q)).map(v=>v[0]);
  offset=0;display();
}
function reset(){
  el("query").value="";
  const source=sections[el("section").value];
  for(const k of keys){
    const target=el(k);target.replaceChildren(new Option("All · "+k,""));
    for(const value of [...new Set(source.map(r=>r[k]).filter(Boolean))].sort())target.add(new Option(value,value));
  }
  rows=source.map(r=>[r,JSON.stringify(r).toLowerCase()]);filter();
}
for(const key of Object.keys(sections))el("section").add(new Option(key,key));
el("section").onchange=reset;el("query").oninput=filter;
for(const k of keys)el(k).onchange=filter;
el("filters").onsubmit=e=>e.preventDefault();
el("prev").onclick=()=>{offset-=size;display()};el("next").onclick=()=>{offset+=size;display()};reset();
</script></html>"""
