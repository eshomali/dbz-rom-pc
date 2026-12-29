"""Single-file offline viewer. Only the working copy's local PNGs are referenced."""

import hashlib
import json
import os
from urllib.parse import quote


def version(row):
    """Exclude repeated runs. Invalidate marks if pixels, bindings or motion change."""
    body = {k: v for k, v in row.items() if k not in ("draws", "review")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def write(data, content, out):
    root = quote(os.path.relpath(content.resolve(), out.resolve()).replace("\\", "/"), safe="/")
    rows = [r for bucket in ("sheets", "portraits") for r in data.get(bucket, {}).values()]
    versions = {r["image"]: version(r) for r in rows}
    document = json.dumps(dict(data, root=root, versions=versions), ensure_ascii=True,
                          separators=(",", ":")).replace("<", "\\u003c")
    (out/"index.html").write_text(PAGE.replace("__DATA__", document), encoding="utf8")


PAGE = """<!doctype html>
<html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Trilogy • Private sprite review</title>
<style>
:root{color-scheme:dark;background:#12191c;color:#e8efee;font:15px/1.5 system-ui}
body{max-width:1350px;margin:auto;padding:1rem}h1,h2,h3{margin:.3em 0;line-height:1.25}
h1{font-size:1.55rem}h2{font-size:1.3rem}p{margin:.5em 0}small,summary,.dim{color:#a6bdbe}
header,section,aside,details{background:#1a2328;border:1px solid #354247;padding:1rem;border-radius:8px}
header{border-left:4px solid #8bd4c3}main{display:grid;grid-template-columns:minmax(240px,28%) 1fr;gap:1rem;margin:1rem 0}
aside{align-self:start}section{min-width:0}details{margin-top:.7em}summary,button{cursor:pointer}
input,select,button{font:inherit;background:#0f1719;color:inherit;padding:.35rem;border:1px solid #46555b;border-radius:4px;max-width:100%}
button:hover,:focus-visible{outline:2px solid #8bd4c3}#pick,#query{width:100%;box-sizing:border-box;margin:.6em 0}
select option{padding:.25rem}option:checked{background:#2f5f5b}
#controls,.line{display:flex;flex-wrap:wrap;gap:.5em;align-items:center;margin:1em 0}
button:disabled{opacity:.45;cursor:default}#notes{min-width:0;flex:1 1 14rem}#import{box-sizing:border-box}
button[aria-pressed=true]{background:#255d53}#flag[aria-pressed=true]{background:#813b23}
#viewer{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,165px),1fr));gap:.6rem}
figure{margin:0;text-align:center}figcaption{font:13px/1.5 monospace}
canvas,img{vertical-align:middle;image-rendering:pixelated;background:#11181a;max-width:100%;height:auto}
pre{font:13px/1.5 monospace;overflow:auto;max-height:24rem;white-space:pre-wrap;overflow-wrap:anywhere}
#status{color:#fdcd80}#facts{color:#8bd4c3}#plate{overflow:auto}
@media(max-width:760px){main{grid-template-columns:1fr}#pick{height:11rem}}
</style>
<header><small>TRILOGY / R4 / PRIVATE REVIEW</small><h1>Character and pose inventory</h1>
<p id=total></p><p class=dim>Source placements, expected bindings, gameplay draws and staged probes are separate.
Animation timing uses the mounted tracks. Check the actual controller in play.</p>
<div class=line><button id=export>Save review file</button><label>Resume review <input type=file id=import accept=".json"></label></div>
<output id=notice>Marks stay in this tab until you save a review file. Keep the file private.</output></header>
<main><aside>
<label>Campaign <select id=game><option value="">All</option><option>I</option><option>II</option><option>III</option></select></label>
<label>Show <select id=kind><option value="">All records</option><option>Era art</option><option>Fallback</option>
<option>Native</option><option>Portrait</option><option>Source only</option><option>Unseen</option><option>Shared</option>
<option>Invisible cels</option><option>Adapted</option></select></label>
<input type=search id=query placeholder="Goal, sheet, form, room or name" aria-label="Search references">
<div id=count></div><select id=pick size=21 aria-label="Review record"></select>
<p class=dim>Search includes stage IDs, source placements and recorded roles. A source-only actor has no dedicated Legacy sheet in the mounted packs.</p>
</aside><section><div id=plate><h2 id=title></h2><p id=status></p><p id=facts></p>
<div id=controls><label>Action <select id=action></select></label>
<button id=play>Play</button><button id=step>Next tick</button><button id=next>Next cel</button>
<label>Scale <select id=scale><option value=1>1×</option><option value=2 selected>2×</option><option value=3>3×</option></select></label>
<output id=tick></output></div>
<div id=viewer></div>
<div id=scene hidden></div>
<div id=review hidden><p class=dim id=scope></p>
<div class=line><button id=approve>Approve</button><button id=flag>Needs work</button><button id=clear>Clear mark</button>
<input id=notes type=text maxlength=500 aria-label="Note for this action" placeholder="Direction, cel, issue or reference"></div></div>
<div id=info></div></div></section></main>
<div id=other></div><script type="application/json" id=data>__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent), $=s=>document.getElementById(s), S=D.summary
const text=(s,t)=>$(s).textContent=t
const reviews=new Map(), valid=new Set()
const token=(r,a)=>JSON.stringify([r.image,D.versions[r.image],a])
for(const r of [...Object.values(D.sheets),...Object.values(D.portraits)]){
 const actions=Object.keys(r.animations||{})
 for(const a of actions.length?actions:['*'])valid.add(token(r,a))
}
function totals(){
 let yes=0,no=0
 for(const v of reviews.values()){if(v.mark==='approved')yes++;if(v.mark==='flagged')no++}
 text('total',S.sheets+' sheets · '+S.portraits+' portraits · '+S.frames+' cels · '+S.tracks+' tracks · '+S.steps+' steps · '+yes+' of '+valid.size+' actions and portraits approved · '+no+' flagged')
}
function current(){return record?.row.image?token(record.row,$('action').value||'*'):''}
function review(){
 totals()
 const key=current(), enabled=valid.has(key)&&image?.naturalWidth>0
 $('review').hidden=!enabled
 if(!enabled)return
 const value=reviews.get(key)||{mark:'pending',note:''}
 text('scope',(record.row.frames?'Selected action across all shown directions':'Selected portrait')+' · '+value.mark)
 $('approve').setAttribute('aria-pressed',value.mark==='approved')
 $('flag').setAttribute('aria-pressed',value.mark==='flagged')
 $('notes').value=value.note
}
function mark(state){
 const key=current()
 if(!valid.has(key)||!image?.naturalWidth)return
 if(!state)reviews.delete(key)
 else reviews.set(key,{mark:state,note:$('notes').value})
 text('notice','Unsaved changes. Save a review file to keep these marks.')
 review()
}
$('approve').onclick=()=>mark('approved')
$('flag').onclick=()=>mark('flagged')
$('clear').onclick=()=>mark(null)
$('notes').oninput=()=>mark(reviews.get(current())?.mark||'pending')
$('export').onclick=()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify({schema:1,marks:[...reviews]})],{type:'application/json'}))
 a.download='private-r4-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 text('notice','Review file requested. Keep it with your private checks.')
}
$('import').onchange=async e=>{
 const file=e.target.files[0]
 if(!file)return
 e.target.value=''
 try{
  if(file.size>12000000)throw Error()
  const data=JSON.parse(await file.text())
  if(data.schema!==1||!Array.isArray(data.marks))throw Error()
  const incoming=new Map()
  for(const [key,v] of data.marks){
   if(!['approved','flagged','pending'].includes(v.mark)||typeof v.note!=='string'||v.note.length>500)throw Error()
   if(valid.has(key)&&!reviews.has(key))incoming.set(key,v)
  }
  for(const [k,v] of incoming)reviews.set(k,v)
  review()
  text('notice',incoming.size+' loaded · '+(data.marks.length-incoming.size)+' skipped because they changed or already have marks')
 }catch{ text('notice','Cannot read this review file. Current marks are unchanged.') }
}
totals()
function detail(node,title,obj,open=false){
 const d=document.createElement('details'),s=document.createElement('summary'),p=document.createElement('pre')
 s.textContent=title;p.textContent=JSON.stringify(obj,null,2);d.open=open;d.append(s,p);node.append(d)
}
for(const [name,item] of Object.entries({'Coverage and gaps':S,'Windows runs':D.runs,'Objective bindings':D.bindings,
 'II fighter and form records':[D.fighters_ii,D.forms_ii],'III forms':D.native.forms,
 'III character slots and props':[D.native.dynamic,D.native.character_scripts,D.native.props],
 'III scripted characters':[D.native.script_summary,D.native.resolved_scripts],'Unresolved script calls':D.native.unresolved}))detail($('other'),name,item)
const list=[]
function add(t,label,row,ref){
 const tags=[t], present=row.draws||[]
 const names=row.game==='III'?(row.forms||[]).map(id=>D.native.forms[id]?.name):[]
 if(D.pixels && row.image){
  const evidence=D.pixels.samples[row.image]||{}
  if(!Object.keys(evidence).length)tags.push('No gameplay sample')
  if(Object.keys(row.animations||{}).some(a=>!evidence[a]))tags.push('Unsampled motions')
 }
 if(row.image&&!present.length)tags.push('Unseen')
 if(row.shared?.length)tags.push('Shared')
 if(row.blanks?.length)tags.push('Invisible cels')
 if(row.adapted&&Object.keys(row.adapted).length)tags.push('Adapted')
 list.push({label,row,ref,tags,search:(label+JSON.stringify([row.uses,ref,present,row.forms,row.state,names])).toLowerCase()})
}
if(D.pixels)for(const label of ['No gameplay sample','Unsampled motions'])$('kind').add(new Option(label))
for(const s of Object.values(D.sheets)){
 const ref=s.game=='III'?D.native.sheets[s.sheet]:D.cast[s.game][s.actor]
 add(s.game=='III'?'Native':s.pack=='legacy-art'?'Era art':'Fallback',s.game+' / '+s.sheet+' · '+s.name,s,ref)
}
for(const [path,p] of Object.entries(D.portraits))add('Portrait',p.game+' / Face '+p.id+' · '+path.split('/')[1],p,null)
for(const [game,refs] of Object.entries(D.cast))for(const ref of Object.values(refs))
 if(!ref.sheets.length)add('Source only',game+' / Source '+ref.actor,{game},ref)
let record,image,clock=0,timer=0,panes=[],period=1
function filter(){
 const q=$('query').value.trim().toLowerCase(),game=$('game').value,kind=$('kind').value,p=$('pick')
 p.replaceChildren()
 list.forEach((r,i)=>{if((!game||r.row.game==game)&&(!kind||r.tags.includes(kind))&&r.search.includes(q))p.add(new Option(r.label,i))})
 const exact=[...p.options].find(o=>String(list[o.value].row.sheet)===q)
 text('count',p.length+' results');p.selectedIndex=exact?.index??0;show()
}
function pause(){clearInterval(timer);timer=0;text('play','Play')}
function scene(){
 const panel=$('scene'),row=record.row,action=$('action').value||'*'
 panel.replaceChildren()
 if(!D.pixels||!row.image)return
 panel.hidden=false
 const match=D.pixels.samples[row.image]?.[action],caption=document.createElement('p')
 panel.append(caption)
 if(!match){
  caption.textContent=row.frames&&action==='*'?'Select a motion for gameplay evidence.':
   'Isolated render passed. No matching gameplay sample in these routes.'
  return
 }
 const r=match.shot, img=new Image()
 img.src=r.src;img.width=480;img.alt='Game at controller frame '+r.tick
 caption.textContent=(r.kind==='dialog'?'Dialog layout with portrait':
   match.seen+' of '+match.total+' distinct directional cels seen · cels may be shared between motions')+
   ' · frame '+r.tick+' · area '+(r.area||[]).join(' / ')+' · '+r.pixels+' changed pixels'
 panel.append(img)
}
if(D.pixels)detail($('other'),'Framebuffer checks',D.pixels.summary)
if(D.register)detail($('other'),'R4 readiness items · '+D.register.total,D.register)
function show(){
 $('scene').hidden=true
 $('review').hidden=true
 pause();$('viewer').replaceChildren();$('info').replaceChildren();$('action').replaceChildren()
 record=list[$('pick').value];$('plate').hidden=!record;image=null
 if(!record)return
 const {row:r,ref}=record,info=$('info'),draws=r.draws||[]
 text('title',record.label);text('status',record.tags.join(' · '))
 text('facts',r.image?[r.layer,r.category,r.state,r.style,r.shared?.length?'Same pixels as '+r.shared.join(', '):'',
   draws.filter(d=>!d.probe).length+' gameplay draws',draws.filter(d=>d.probe).length+' probes'].filter(Boolean).join(' · '):'No dedicated installed sheet')
 $('controls').hidden=!r.frames;$('controls').style.display=r.frames?'flex':'none'
 if(r.uses)detail(info,'Expected stage bindings · '+r.uses.length,r.uses.map(u=>D.bindings.find(b=>u.goal===b.goal&&u.stage===b.stage)))
 if(r.image)detail(info,'Observed draw calls · '+draws.length,draws)
 const matches=D.pixels?.roles?.matched.filter(m=>m.shot.sheet===r.sheet)||[]
 if(matches.length){
  const block=document.createElement('details'),head=document.createElement('summary')
  head.textContent='Room, body and role matches · '+matches.length
  block.append(head)
  for(const m of matches){
   const a=document.createElement('a')
   a.href=m.shot.src;a.target='_blank';a.rel='noopener';a.style.color='#8bd4c3'
   a.textContent=m.goal+' / '+m.stage+' · '+m.mode+' · '+m.role+' · frame '+m.shot.tick
   block.append(a,document.createElement('br'))
  }
  info.append(block)
 }
 if(ref)detail(info,'Source record · '+ref.placements.length+' placements',ref,!r.image)
 if(r.frames)detail(info,'Frame provenance, borrowed poses and anchors',{adapted:r.adapted,source_form:r.source_form,portrait:r.portrait,
   blanks:r.blanks,unused:r.unused,animations:r.animations,frames:r.frames})
 if(!r.image)return
 if(!r.frames)detail(info,'Portrait assignments',r)
 for(const [key,track] of Object.entries(r.animations||{})){
  const sample=D.pixels?.samples[r.image]?.[key]
  if($('kind').value==='Unsampled motions' && sample)continue
  const count=D.pixels?(sample?' · '+sample.seen+'/'+sample.total+' seen':' · no sample'):''
  $('action').add(new Option(track.raw_index+' · '+key+count,key))
 }
 if(r.frames)$('action').add(new Option('All cels','*'))
 const img=new Image();image=img
 img.onload=()=>{if(img===image){if(r.frames)prepare();else{$('viewer').append(img);review();scene()}}}
 img.onerror=()=>{if(img===image)text('status','PNG unavailable. Regenerate from the mounted content folder.')}
 img.src=D.root+'/'+r.image.split('/').map(encodeURIComponent).join('/')
}
function prepare(){
 scene()
 review()
 pause();clock=0;period=1;panes=[];$('viewer').replaceChildren()
 const r=record.row, a=r.animations[$('action').value], z=Number($('scale').value)
 const dirs=a?a.directions:{all:r.frames.map((_,i)=>({frame:i,duration_frames:8,flip:false}))}
 const width=Math.max(72,...r.frames.map(f=>2*Math.max(Math.abs(f.anchor.x),Math.abs(f.w-f.anchor.x))+6))
 const above=Math.max(56,...r.frames.map(f=>f.anchor.y+4)),below=Math.max(16,...r.frames.map(f=>f.h-f.anchor.y+4))
 for(const [name,track] of Object.entries(dirs)){
  const fig=document.createElement('figure'),canvas=document.createElement('canvas'),caption=document.createElement('figcaption')
  canvas.width=width;canvas.height=above+below;canvas.style.width=width*z+'px';canvas.setAttribute('aria-label',name)
  fig.append(canvas,caption);$('viewer').append(fig)
  const length=track.reduce((v,f)=>v+f.duration_frames,0)
  panes.push({canvas,name,track,length,above,caption});period=Math.max(period,length)
 }
 draw()
}
function step(p,n){
 let t=n%p.length
 for(const s of p.track){if(t<s.duration_frames)return s;t-=s.duration_frames}
}
function draw(){
 text('tick',(clock%period+1)+' / '+period)
 for(const p of panes){
  const c=p.canvas,ctx=c.getContext('2d'),s=step(p,clock)
  ctx.clearRect(0,0,c.width,c.height);if(!s)continue
  const f=record.row.frames[s.frame]
  ctx.fillStyle='#396064';ctx.fillRect(0,p.above,c.width,1);ctx.save();ctx.translate(c.width/2,p.above)
  if(s.flip)ctx.scale(-1,1)
  ctx.drawImage(image,f.x,f.y,f.w,f.h,-f.anchor.x,-f.anchor.y,f.w,f.h);ctx.restore()
  p.caption.textContent=p.name+' · '+s.frame+' × '+s.duration_frames+'t '+(f.fallback||f.adaptation||'')
 }
}
$('play').onclick=()=>{if(timer)return pause();text('play','Pause');timer=setInterval(()=>{clock++;draw()},1000/60)}
$('step').onclick=()=>{pause();clock++;draw()}
$('next').onclick=()=>{pause();let n=1;while(n<period&&panes.every(p=>step(p,clock)===step(p,clock+n)))n++;clock+=n;draw()}
$('action').onchange=$('scale').onchange=prepare
$('pick').onchange=show;$('game').onchange=$('kind').onchange=$('query').oninput=filter
filter()
</script></html>"""
