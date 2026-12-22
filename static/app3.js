/* FancyEdit 3.1 - podglad na zywo, wiele sciezek, klatki kluczowe wszystkiego, ciecia J/L, rytm, auto-reframe, prostszy uklad.
   Plik nadpisuje wybrane funkcje z app.js / app2.js (deklaracje funkcji sa globalne, wiec wywolania trafiaja tutaj). */
const ease3=p=>{p=clamp(p,0,1);return 1-(1-p)**3};

/* ---------- klatki kluczowe: obj.anim["tf.x"] = [[t, v], ...] (t od poczatku klipu / nakladki / utworu) ---------- */
function animAt(pts,t){const p=[...pts].sort((a,b)=>a[0]-b[0]);if(t<=p[0][0])return +p[0][1];if(t>=p.at(-1)[0])return +p.at(-1)[1];
 for(let i=0;i<p.length-1;i++){const[a,va]=p[i],[b,vb]=p[i+1];if(t<=b){let q=(t-a)/Math.max(1e-3,b-a);q=q*q*(3-2*q);return +va+(vb-va)*q}}return +p.at(-1)[1]}
function animObj(obj,prefix,base,t){const an=obj&&obj.anim;if(!an)return base;const out={...base};
 for(const k in an){const pts=an[k];if(!pts||!pts.length)continue;if(prefix&&k.startsWith(prefix+"."))out[k.slice(prefix.length+1)]=animAt(pts,t);else if(!prefix&&!k.includes("."))out[k]=animAt(pts,t)}return out}
const GRK=/^(b|c|s|temp|tint|sh|hl|lift|gamma|gain|hue|vig|grain|sharp)$/;
function kfInfo(p){if(!S||!PLAN||!p)return null;let m;
 if((m=p.match(/^seq\.(\d+)\.(tf\.[xysr]|grade\.(\w+)|vol)$/))){const i=+m[1],c=S.seq[i],pc=PLAN.clips.find(x=>x.idx===i);if(!c||!pc||(m[3]&&!GRK.test(m[3])))return null;return{obj:c,param:m[2],t0:pc.t0,t1:pc.t1}}
 if((m=p.match(/^over\.(\d+)\.(x|y|w|h|op)$/))){const o=S.over[+m[1]];if(!o||o.kind!=="media")return null;return{obj:o,param:m[2],t0:o.t0,t1:o.t0+o.dur}}
 if((m=p.match(/^music\.(\d+)\.vol$/))){const mu=(S.music||[])[+m[1]];if(!mu)return null;const t0=+mu.t0||0;return{obj:mu,param:"vol",t0,t1:t0+(+mu.dur||Math.max(1,PLAN.total-t0))}}
 return null}
const kfLocal=k=>+clamp(TL-k.t0,0,Math.max(0,k.t1-k.t0)).toFixed(2);
function kfSet(k,val){const an=k.obj.anim||(k.obj.anim={}),t=kfLocal(k);an[k.param]=(an[k.param]||[]).filter(p=>Math.abs(p[0]-t)>.04);an[k.param].push([t,+val]);an[k.param].sort((a,b)=>a[0]-b[0])}
function kfDecorate(root){if(!root||!S||!PLAN)return;root.querySelectorAll("input[type=range][data-path]").forEach(el=>{const k=kfInfo(el.dataset.path);if(!k)return;let b=el.nextElementSibling;
 if(!b||!b.classList.contains("kfb")){const w=document.createElement("span");w.className="sw2";el.replaceWith(w);w.append(el);b=document.createElement("button");b.className="kfb";b.dataset.kf=el.dataset.path;b.textContent="◆";w.append(b)}kfState(el,b,k)})}
function kfState(el,b,k){const pts=k.obj.anim&&k.obj.anim[k.param],lt=TL-k.t0,inr=TL>=k.t0-.01&&TL<=k.t1+.01,here=!!pts&&pts.some(p=>Math.abs(p[0]-lt)<.04);
 b.classList.toggle("has",!!pts);b.classList.toggle("on",here);b.disabled=!inr;b.title=!inr?"Ustaw kursor w czasie trwania elementu":pts?(here?"Usuń klatkę w kursorze":"Dodaj klatkę w kursorze")+` (klatek: ${pts.length})`:"Animuj: dodaj klatkę kluczową w kursorze";
 if(pts&&document.activeElement!==el)el.value=animAt(pts,clamp(lt,0,k.t1-k.t0))}
function kfRefresh(){kfDecorate($("#rbody"));if(TAB==="dzwiek")kfDecorate($("#panel"))}
document.addEventListener("click",e=>{const b=e.target.closest(".kfb");if(!b)return;e.preventDefault();const k=kfInfo(b.dataset.kf);if(!k)return;snap();
 const an=k.obj.anim||(k.obj.anim={}),pts=an[k.param],t=kfLocal(k),el=b.previousElementSibling;
 if(pts&&pts.some(p=>Math.abs(p[0]-t)<.04)){an[k.param]=pts.filter(p=>Math.abs(p[0]-t)>=.04);if(!an[k.param].length)delete an[k.param];if(!Object.keys(an).length)delete k.obj.anim}
 else kfSet(k,pts?animAt(pts,t):parseFloat(el.value));touch();drawTL();kfRefresh()});
const _applyField=applyField;
applyField=function(el,final){const k=el.type==="range"&&kfInfo(el.dataset.path);
 if(k&&k.obj.anim&&k.obj.anim[k.param]){if(snapOnce){snap();snapOnce=false}kfSet(k,parseFloat(el.value));touch(true,true);if(final)drawTL();kfState(el,el.nextElementSibling,k);return}
 return _applyField(el,final)};

/* ---------- podglad na zywo: proxy + CSS (ruch, kolor, przejscia z czerni) + arkusze klatek grafik z serwera ---------- */
const LIVE={sh:new Map(),cur:{},q:new Map(),busy:0,styled:null};
const SHW=()=>{const w=$("#vw").clientWidth*(devicePixelRatio||1);return w>520?360:270};
function sheetGet(kind,item,idx){const id=kind+":"+(item.id||idx),key=hashS(JSON.stringify([kind,item,S.canvas,SHW(),BRAND&&BRAND.colors]));const e=LIVE.sh.get(key);
 if(e&&e.img){LIVE.cur[id]=e;return e}
 if(!e){const old=LIVE.q.get(id);if(old)LIVE.sh.delete(old.key);LIVE.sh.set(key,{pending:true});LIVE.q.set(id,{kind,id:item.id,idx,key});pumpSheets()}
 return LIVE.cur[id]||null}
async function pumpSheets(){if(LIVE.busy>=2||!LIVE.q.size)return;const[qid,it]=[...LIVE.q.entries()].pop();LIVE.q.delete(qid);LIVE.busy++;
 try{const r=await fetch("/api/sheet/"+S.id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({project:S,ov:it.kind==="ov"?it.id:undefined,clip:it.kind==="clip"?it.idx:undefined,w:SHW()})});
  if(!r.ok)throw 0;const meta={};for(const k of["n","cols","fps","w","h"])meta[k]=+r.headers.get("X-"+k);const img=new Image();img.src=URL.createObjectURL(await r.blob());await img.decode();
  LIVE.sh.set(it.key,{img,meta});while(LIVE.sh.size>80){const[k0,e0]=LIVE.sh.entries().next().value;if(e0.img&&!Object.values(LIVE.cur).includes(e0))URL.revokeObjectURL(e0.img.src);LIVE.sh.delete(k0)}if(!playing)liveDraw()}
 catch(e){LIVE.sh.delete(it.key)}finally{LIVE.busy--;pumpSheets()}}
function drawSheet(x,e,lt){const m=e.meta,i=clamp(Math.floor(lt*m.fps),0,m.n-1);x.drawImage(e.img,(i%m.cols)*m.w,Math.floor(i/m.cols)*m.h,m.w,m.h,0,0,x.canvas.width,x.canvas.height)}
function mergeGrade(a,b){a=a||{};b=b||{};const g={};const add=k=>(+a[k]||0)+(+b[k]||0),mul=(k,d)=>(a[k]??d)*(b[k]??d);
 for(const k of["b","temp","tint","lift","hue","sh","hl"])g[k]=add(k);for(const k of["c","s","gain","gamma"])g[k]=mul(k,1);g.vig=Math.max(+a.vig||0,+b.vig||0);return g}
function gradeFilter(g){const b=g.b,c=g.c,s=g.s,h=g.hue,t=g.temp,ti=g.tint,l=g.lift,ga=g.gain,gm=g.gamma;
 if(Math.abs(b)<.5&&Math.abs(c-1)<.01&&Math.abs(s-1)<.01&&!h&&!t&&!ti&&!l&&Math.abs(ga-1)<.01&&Math.abs(gm-1)<.01&&!g.sh&&!g.hl)return"";
 const off=(l*.12).toFixed(3);$("#lgm").setAttribute("values",`${(ga*(1+.14*t)).toFixed(3)} 0 0 0 ${off} 0 ${(ga*(1-.08*ti)).toFixed(3)} 0 0 ${off} 0 0 ${(ga*(1-.14*t)).toFixed(3)} 0 ${off} 0 0 0 1 0`);
 const ex=(1/gm*(1-(g.sh||0)*.25)).toFixed(3),amp=(1-(g.hl||0)*.12).toFixed(3);for(const q of["#lgr","#lgg","#lgb"]){$(q).setAttribute("exponent",ex);$(q).setAttribute("amplitude",amp)}
 return `url(#lgf) brightness(${(1+b/140).toFixed(3)}) contrast(${c.toFixed(3)}) saturate(${s.toFixed(3)})${h?` hue-rotate(${h}deg)`:""}`}
function liveNote(){const L=S.look||{},bg=(L.bg||{}).mode||"none",pf=L.person||{};return bg!=="none"||pf.shadow||pf.outline||pf.rim?"tło i efekty osoby: w trybie Render":""}
function liveDraw(){if(!S||!PLAN)return;const lc=$("#lc"),vw=$("#vw"),gp=$("#gfxph"),on=!pvFresh()&&!FM,dpr=devicePixelRatio||1;
 const W=Math.round(vw.clientWidth*dpr),H=Math.round(vw.clientHeight*dpr);if(lc.width!==W||lc.height!==H){lc.width=W;lc.height=H}const x=lc.getContext("2d");x.clearRect(0,0,W,H);
 const c=clipAt(TL);let tr="",op=1,fl="",tgt=null;
 if(on&&c&&c.kind!=="gfx"){const cl=S.seq[c.idx],lt=TL-c.t0,d=Math.max(.01,c.t1-c.t0),tf=animObj(cl,"tf",cl.tf||{},lt),z=1+(+cl.kb||0)*ease3(lt/d),sc=(tf.s??1)*z;
  if(tf.x||tf.y||tf.r||Math.abs(sc-1)>.001||tf.fh||tf.fv)tr=`translate(${(+tf.x||0)*100}%,${(+tf.y||0)*100}%) rotate(${+tf.r||0}deg) scale(${sc*(tf.fh?-1:1)},${sc*(tf.fv?-1:1)})`;
  if(cl.fin)op=Math.min(op,lt/cl.fin);if(cl.fout)op=Math.min(op,(d-lt)/cl.fout);
  const g=mergeGrade((S.look||{}).gp,animObj(cl,"grade",cl.grade||{},lt));fl=gradeFilter(g);if(g.vig>0){const r=x.createRadialGradient(W/2,H/2,Math.min(W,H)*.35,W/2,H/2,Math.hypot(W,H)/2);r.addColorStop(0,"rgba(0,0,0,0)");r.addColorStop(1,`rgba(0,0,0,${(g.vig*.7).toFixed(2)})`);LIVE.vig=r}else LIVE.vig=null;
  tgt=c.kind==="image"?gp:v}
 else LIVE.vig=null;
 const st=tr+"|"+op.toFixed(3)+"|"+fl+"|"+(tgt===gp?"g":"v");if(LIVE.styled!==st){LIVE.styled=st;for(const el of[v,gp]){const me=el===tgt;el.style.transform=me?tr:"";el.style.opacity=me?String(clamp(op,0,1)):"";el.style.filter=me?fl:""}}
 brollLive(on);if(!on)return;
 if(c&&c.kind==="gfx"){const e=sheetGet("clip",S.seq[c.idx],c.idx);if(e){drawSheet(x,e,TL-c.t0);gp.style.display="none"}}
 for(const o of S.over.filter(o=>o.kind==="graphic"&&TL>=o.t0&&TL<o.t0+o.dur).sort((a,b)=>(+a.track||2)-(+b.track||2))){const e=sheetGet("ov",o);if(e)drawSheet(x,e,TL-o.t0)}
 if(LIVE.vig){x.fillStyle=LIVE.vig;x.fillRect(0,0,W,H)}}
function brollLive(on){const b2=$("#b2"),v2=$("#v2"),o=on&&S.over.filter(o=>o.kind==="media"&&S.media[o.media]&&TL>=o.t0&&TL<o.t0+o.dur).sort((a,b)=>(+b.track||2)-(+a.track||2))[0];
 if(!o){if(b2.style.display!=="none"){b2.style.display="none";v2.pause()}return}
 const m=S.media[o.media],lt=TL-o.t0,av=animObj(o,"",{x:o.x??.5,y:o.y??.3,w:o.w??.5,h:o.h??.3,op:o.op??1},lt),cv=o.fit==="cover",fade=Math.min(1,lt/.25,(o.dur-lt)/.25);
 Object.assign(b2.style,{display:"block",left:cv?"0":((av.x-av.w/2)*100)+"%",top:cv?"0":((av.y-av.h/2)*100)+"%",width:cv?"100%":(av.w*100)+"%",height:cv?"100%":(av.h*100)+"%",opacity:String(clamp(av.op*fade,0,1)),borderRadius:cv?"0":"4%"});
 if(m.kind==="image"){v2.style.display="none";b2.style.backgroundImage=`url(${fileURL(m.file)})`;return}
 v2.style.display="block";b2.style.backgroundImage="";const url=mediaURL(o.media);if(v2.dataset.u!==url){v2.dataset.u=url;v2.src=url}
 let st=(+o.src_in||0)+lt;if(o.loop!==false&&m.dur>0)st%=m.dur;
 if(playing){if(v2.paused)v2.play().catch(()=>{});if(Math.abs(v2.currentTime-st)>.35)v2.currentTime=st}else{if(!v2.paused)v2.pause();if(Math.abs(v2.currentTime-st)>.05)v2.currentTime=st}}
const _ui=ui;ui=function(){_ui();liveDraw()};
const _seek=seek;seek=function(t){_seek(t);kfRefresh()};
/* render podgladu w tle (bez blokujacego okna) */
pvModal=function(show,p){$("#pvp i").style.width=show?(clamp(p||0,0,1)*100)+"%":"0"};
badge=function(msg){const e=$("#pvb");if(!e)return;if(msg!==undefined)PVMSG=msg;const f=pvFresh();e.textContent=f?"dokładny render ✓":pvJob?PVMSG:(S&&liveNote())||"";
 $$("#pvmode button").forEach(b=>b.classList.toggle("on",(b.dataset.pv==="full")===(f||!!pvJob)))};
$("#pvmode").onclick=e=>{const b=e.target.closest("button");if(!b||!S)return;if(b.dataset.pv==="full"){if(!pvFresh()&&!pvJob)schedulePreview(true)}else{if(pvJob){J("/api/job/"+pvJob.id+"/cancel",{});pvJob=null;pvModal(false)}PV=null;wasFresh=false;if(!playing)place(TL)}badge()};
$("#bcfg").onclick=e=>{e.stopPropagation();$("#cfgmenu").hidden=!$("#cfgmenu").hidden};document.addEventListener("click",e=>{if(!e.target.closest("#cfgmenu")&&e.target.id!=="bcfg")$("#cfgmenu").hidden=true});
setInterval(()=>{const n=$("#jb").textContent;$("#bjobs").hidden=n==="0"},800);

/* ---------- os czasu: sciezki V1..V6, tekst, A1 glos, A2 muzyka ---------- */
const TRH={ov:32,v:40,txt:26,a:40,m:32};
function tlRows(){const used=S.over.map(o=>+o.track||2),mx=Math.min(6,Math.max(2,...used)+1),rows=[];
 for(let t=mx;t>=2;t--)rows.push({id:"t-o"+t,kind:"ov",track:t,label:`<b>V${t}</b>${t===2?"Nakładki":t===mx?"(pusta)":""}`,h:TRH.ov});
 rows.push({id:"t-v",kind:"v",label:"<b>V1</b>Wideo",h:TRH.v},{id:"t-c",kind:"txt",label:"Napisy",h:TRH.txt},{id:"t-a",kind:"a",label:"<b>A1</b>Głos",h:TRH.a},{id:"t-m",kind:"m",label:"<b>A2</b>Muzyka",h:TRH.m});
 let y=28;for(const r of rows){r.top=y;y+=r.h}return{rows,height:y}}
const kfDiamonds=(obj,t0,extra=[])=>{const ts=new Set(extra);for(const k in (obj.anim||{}))for(const p of obj.anim[k])ts.add(+p[0]);return[...ts].map(t=>`<i class="kd" style="left:${(t0+t)*pps}px"></i>`).join("")};
drawTL=function(){if(!S||!PLAN)return;const total=Math.max(PLAN.total,10),W=Math.max(total*pps+120,$("#tl").clientWidth),L=tlRows();$("#tli").style.width=W+"px";$("#tli").style.height=L.height+"px";
 const rw=$("#rows"),sig=L.rows.map(r=>r.id).join();if(rw.dataset.sig!==sig){rw.dataset.sig=sig;
  rw.innerHTML=L.rows.map(r=>`<div class="tk ${r.kind==="txt"?"txt":""}" id="${r.id}" ${r.track?`data-track="${r.track}"`:""} style="top:${r.top}px;height:${r.h}px">${r.kind==="a"?'<canvas id="wv" height="40" style="position:absolute;left:0;top:0"></canvas><div id="jlw"></div>':""}</div>`).join("");
  $("#tl-ll").innerHTML=L.rows.map(r=>`<div style="top:${r.top-28}px;height:${r.h}px">${r.label}</div>`).join("")}
 const rl=$("#ruler");rl.innerHTML="";const step=pps>60?1:pps>30?2:pps>15?5:10;for(let t=0;t<=total;t+=step){const s=document.createElement("span");s.style.left=t*pps+"px";s.textContent=t+"s";rl.append(s)}
 if(EXS.a!==""||EXS.b!==""){const io=document.createElement("i");io.className="io";const a=+(EXS.a||0),b=EXS.b===""?PLAN.total:+EXS.b;io.style.left=a*pps+"px";io.style.width=Math.max(2,(b-a)*pps)+"px";io.title="Zakres eksportu (I/O)";rl.append(io)}
 (S.markers||[]).forEach(m=>{const k=document.createElement("b");k.className="mk";k.style.left=m.t*pps+"px";k.style.background=m.c||"#ffd600";if(m.label==="beat")k.style.width="1px";k.title=m.label||"";rl.append(k)});
 const blk=(cls,t0,t1,txt,attrs="",sty="")=>`<div class="bl ${cls}" ${attrs} style="left:${t0*pps}px;width:${Math.max(8,(t1-t0)*pps)}px;${sty}">${txt}</div>`;
 const hdl=(x,attrs,sty="top:5px;height:30px")=>`<div style="position:absolute;left:${x}px;${sty};width:6px;background:var(--acc);cursor:ew-resize" ${attrs}></div>`;
 let h="",jl="";PLAN.clips.forEach(c=>{const cl=S.seq[c.idx],sel=SEL&&SEL.t==="clip"&&SEL.id===cl.id,nm=c.kind==="gfx"?(INFO.templates.find(t=>t.id===cl.tpl)?.name||"Plansza"):(S.media[cl.media]?.name||"?");
  h+=blk((c.kind==="gfx"?"g":"v")+(sel?" sel":""),c.t0,c.t1,(cl.anim?"◆ ":"")+esc(nm)+(c.sp!==1?` ×${c.sp}`:""),`data-clip="${cl.id}"`);
  if(sel&&c.kind==="video")h+=hdl(c.t0*pps,`data-trim="0" data-clip="${cl.id}"`)+hdl(c.t1*pps-6,`data-trim="1" data-clip="${cl.id}"`);
  if(sel)h+=kfDiamonds(cl,c.t0);
  if(c.ov>0)h+=`<div class="tr" style="left:${c.t0*pps+c.ov*pps/2}px" data-tr="${cl.id}" title="Przejście">${c.tt.slice(0,2)}</div>`;
  else if(c.idx>0)h+=`<div class="tr" style="left:${c.t0*pps}px;background:#333;color:#fff" data-tr="${cl.id}" title="Przejście: cięcie">|</div>`;
  if(c.kind==="video"&&(+cl.lead||+cl.tail)){if(+cl.lead)jl+=`<div style="position:absolute;bottom:0;height:5px;background:#5ad1ff;left:${(c.t0-cl.lead)*pps}px;width:${cl.lead*pps}px" title="J: dźwięk wcześniej"></div>`;if(+cl.tail)jl+=`<div style="position:absolute;bottom:0;height:5px;background:#5ad1ff;left:${c.t1*pps}px;width:${cl.tail*pps}px" title="L: dźwięk dłużej"></div>`}});
 $("#t-v").innerHTML=h;const jw=$("#jlw");if(jw)jw.innerHTML=jl;
 for(const r of L.rows.filter(r=>r.kind==="ov")){$("#"+r.id).innerHTML=S.over.filter(o=>(+o.track||2)===r.track).map(o=>{const sel=SEL&&SEL.t==="ov"&&SEL.id===o.id,nm=o.kind==="graphic"?(INFO.templates.find(t=>t.id===o.tpl)?.name||o.tpl):("▶ "+(S.media[o.media]?.name||"b-roll"));
  return blk("o"+(sel?" sel":""),o.t0,o.t0+o.dur,((o.anim||o.kf)?"◆ ":"")+esc(nm),`data-ov="${o.id}"`,"top:4px;height:24px;line-height:22px")+(sel?hdl((o.t0+o.dur)*pps-6,`data-ovr="${o.id}"`,"top:4px;height:24px")+kfDiamonds(o,o.t0,(o.kf||[]).map(k=>+k.t)):"")}).join("")}
 $("#t-c").innerHTML=PLAN.chunks.map(c=>blk("c",c.t0,c.t1,esc(c.text))).join("")+PLAN.keys.map(k=>blk("k2",k.t0,k.t1,"",`title="${esc(k.text)}"`)).join("");
 $("#t-m").innerHTML=(S.music||[]).map((m,i)=>{const sel=SEL&&SEL.t==="mu"&&SEL.id===i,t0=+m.t0||0;return blk("m"+(sel?" sel":""),t0,t0+(+m.dur||Math.max(1,PLAN.total-t0)),"♪ "+esc(S.media[m.media]?.name||""),`data-mu="${i}"`,"top:4px;height:24px;line-height:22px")+(sel?kfDiamonds(m,t0):"")}).join("");
 drawWave();ui()};
$("#tl").addEventListener("pointerdown",e=>{const b=e.target.closest(".bl[data-ov]");if(!b||!S)return;const o=S.over.find(x=>x.id===b.dataset.ov);if(!o)return;
 const mv=ev=>{const row=$$("#rows .tk[data-track]").find(r=>{const rc=r.getBoundingClientRect();return ev.clientY>=rc.top&&ev.clientY<rc.bottom});if(row&&+row.dataset.track!==(+o.track||2)){o.track=+row.dataset.track;drawTL()}};
 const up=()=>{removeEventListener("pointermove",mv);removeEventListener("pointerup",up)};addEventListener("pointermove",mv);addEventListener("pointerup",up)});
$("#tl").addEventListener("scroll",()=>{$("#tl-ll").scrollTop=$("#tl").scrollTop});
$("#zin").onclick=()=>{pps=clamp(pps*1.3,8,300);drawTL()};$("#zout").onclick=()=>{pps=clamp(pps/1.3,8,300);drawTL()};
const cuts=()=>PLAN?[0,...PLAN.clips.map(c=>c.t0),PLAN.total]:[0];
$("#bprev").onclick=()=>{const b=cuts().filter(t=>t<TL-.05);seek(b.length?Math.max(...b):0)};$("#bnext").onclick=()=>{const b=cuts().filter(t=>t>TL+.05);if(b.length)seek(Math.min(...b))};
addEventListener("keydown",e=>{if(!S||e.ctrlKey||e.metaKey||e.altKey||e.target.isContentEditable||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||!$("#tour").hidden)return;
 if(e.key==="ArrowUp"){e.preventDefault();$("#bprev").click()}else if(e.key==="ArrowDown"){e.preventDefault();$("#bnext").click()}});

/* ---------- lewy panel: 5 zakladek ---------- */
const TABS3=[["media","Media"],["napisy","Napisy"],["grafiki","Grafiki"],["look","Kolor"],["dzwiek","Dźwięk"]];
renderTabs=function(){if(TAB==="osoba")TAB="look";$("#tabs").innerHTML=TABS3.map(([k,l])=>`<button data-tab="${k}" class="${TAB===k?"on":""}">${l}</button>`).join("");$$("#tabs button").forEach(b=>b.onclick=()=>{TAB=b.dataset.tab;renderTabs();renderPanel()})};
function pMedia3(){return `<div class="quick">${ACTB("reframe","9:16","Zrób pion 9:16 (twarz)","pri")}${ACTB("reframe","1:1","Kwadrat 1:1 (twarz)")}</div><p class="mu" style="margin-top:-4px">Auto-reframe wykrywa twarz w klipach i prowadzi kadr za nią, a potem zmienia format.</p>`+pMedia()}
function pKolor(){const bg=((S.look||{}).bg||{}).mode||"none";if(bg!=="none"&&ADVO.osoba===undefined)ADVO.osoba=true;return pLook()+ADV("osoba","Wycinanie osoby (maska)",pOsoba())}
function pDzwiek3(){const h=pDzwiek();if(!(S.music||[]).length)return h;return h.replace("<h4>Muzyka</h4>",`<h4>Muzyka</h4><div class="quick">${ACTB("beat","markers","Markery na beatach")}${ACTB("beat","snap","Cięcia do beatu")}</div><p class="mu" id="bpm" style="margin-top:-4px">${BPM?`Tempo ≈ ${BPM} BPM`:"Wykrywa tempo pierwszego utworu. Cięcia przesuwają się maks. o 0,3 s."}</p>`)}
renderPanel=function(){if(!S)return;if(TAB==="osoba")TAB="look";const p=$("#panel"),st=p.scrollTop;p.innerHTML=({media:pMedia3,napisy:pNapisy,grafiki:pGrafiki,look:pKolor,dzwiek:pDzwiek3}[TAB]||pMedia3)();p.scrollTop=st;if(TAB==="look")loadMasks();kfDecorate(p)};

/* ---------- prawy panel: Wlasciwosci (prostszy uklad, zwijane sekcje) ---------- */
const _rEl=rEl,KFH='<p class="mu">◆ obok suwaka = klatka kluczowa w miejscu kursora. Gdy parametr ma klatki, suwak zmienia klatkę pod kursorem.</p>';
const trackRow=(b,o)=>ROW("Ścieżka",SELH(b+"track",[[2,"V2"],[3,"V3"],[4,"V4"],[5,"V5"],[6,"V6"]],+o.track||2,'data-t="n" data-plan="0" data-rr="right"'));
function rClip3(i){const c=S.seq[i],b=`seq.${i}.`;
 const bar=`<div class="tb">${ACTB("split","","Podziel (S)")}${ACTB("dup","","Duplikuj")}${ACTB("del","","Usuń")}${ACTB("mvl",i,"←")}${ACTB("mvr",i,"→")}</div>`;
 const io=ADV("c_io","Wejście, wyjście i przejście",`${ROW("Z czerni (s)",RNG(b+"fin",0,3,.05,c.fin||0))}${ROW("Do czerni (s)",RNG(b+"fout",0,3,.05,c.fout||0))}${i>0?ROW("Przejście",SELH(b+"tr.type",INFO.transitions,c.tr?.type||"cut"))+ROW("Czas przejścia (s)",RNG(b+"tr.dur",.1,1.2,.05,c.tr?.dur||.4)):""}`);
 const tf=c.tf||{},tfr=ADV("c_tf","Transformacja",`${ROW("Pozycja X",RNG(b+"tf.x",-.5,.5,.005,tf.x||0))}${ROW("Pozycja Y",RNG(b+"tf.y",-.5,.5,.005,tf.y||0))}${ROW("Skala",RNG(b+"tf.s",.25,3,.01,tf.s??1))}${ROW("Obrót (°)",RNG(b+"tf.r",-180,180,.5,tf.r||0))}${ROW("Odbij poziomo",CHK(b+"tf.fh",tf.fh))}${ROW("Odbij pionowo",CHK(b+"tf.fv",tf.fv))}${ACTB("ctfreset",i,"Reset")}`);
 const col=ADV("c_col","Kolor tego klipu",`<p class="mu">Nakłada się na look projektu.</p>${gradeRows(b+"grade",c.grade||{})}<div class="tb">${ACTB("gcopy",i,"Kopiuj")}${ACTB("gpaste",i,"Wklej")}${ACTB("gclr",i,"Wyczyść")}</div>`);
 if(c.kind==="gfx"){const T=INFO.templates.find(t=>t.id===c.tpl);return `<h4>Plansza: ${esc(T?.name||c.tpl)}</h4>${bar}${ROW("Czas (s)",RNG(b+"dur",.5,15,.1,c.dur))}${T?paramForm(T,b+"p."):""}${io}`}
 const m=S.media[c.media];if(!m)return"";const kb=ROW("Powolny zoom (Ken Burns)",RNG(b+"kb",0,.4,.01,c.kb||0));
 if(m.kind==="image")return `<h4>${esc(m.name)}</h4>${bar}${ROW("Czas (s)",RNG(b+"dur",.5,15,.1,c.dur||3))}${kb}${tfr}${col}${io}${KFH}`;
 const rf=c.reframe||{},tr=c.trim||[0,m.dur];
 return `<h4>${esc(m.name)}</h4>${bar}${ROW("Głośność",RNG(b+"vol",0,2,.05,c.vol??1))}${ROW("Prędkość",NUM(b+"speed",c.speed||1,'min="0.25" max="4" step="0.05"'))}${ROW("Wycisz",CHK(b+"mute",c.mute))}
 ${ADV("c_trim","Przycięcie i cięcia J/L",`${ROW("Początek w pliku (s)",NUM(b+"trim.0",tr[0]))}${ROW("Koniec w pliku (s)",NUM(b+"trim.1",tr[1]))}${ROW("Dźwięk wcześniej (J, s)",RNG(b+"lead",0,2,.05,c.lead||0))}${ROW("Dźwięk dłużej (L, s)",RNG(b+"tail",0,2,.05,c.tail||0))}<p class="mu">J: głos tego klipu słychać, zanim pojawi się obraz. L: głos trwa pod następnym klipem.</p>`)}
 ${ADV("c_frame","Kadr i ruch",`${ROW("Kadr",SELH(b+"reframe.mode",[["center","Środek"],["offset","Ręczny"],["face","Śledzenie twarzy"],["track","Śledzenie osoby (maska)"]],rf.mode||"center",'data-rr="right"'))}${(rf.mode||"center")==="offset"||rf.mode==="center"||!rf.mode?ROW("Pozycja X",RNG(b+"reframe.x",0,1,.01,rf.x??.5)):""}${rf.mode==="face"?`<div class="tb">${ACTB("reframe","|"+c.media,"Znajdź twarz")}</div>`:""}
  ${ROW("Punch-in",RNG(b+"punch",1,1.3,.01,c.punch||S.motion?.punch||1.06))}${kb}${ROW("Stabilizacja",RNG(b+"stab",0,1,.05,c.stab||0))}
  <div class="tb">${ACTB("zoomkf","","+ Zoom w kursorze")}${ACTB("freeze","","Stop-klatka 1 s")}</div>${(c.zoom||[]).map((z,k)=>ROW(`Zoom @ ${z.t.toFixed(1)} s`,RNG(b+`zoom.${k}.z`,1,2,.02,z.z)+ACTB("zoomdel",i+"|"+k,"×"))).join("")}${(c.freezes||[]).map((z,k)=>ROW(`Stop @ ${z.t.toFixed(1)} s`,NUM(b+`freezes.${k}.dur`,z.dur)+ACTB("frzdel",i+"|"+k,"×"))).join("")}<p class="mu">Śledzenie twarzy działa po kliknięciu „Znajdź twarz” (albo Media → Zrób pion). Stabilizacja wydłuża render.</p>`)}
 ${tfr}${col}${io}${KFH}`}
function rOvMedia(i){const o=S.over[i],b=`over.${i}.`,mm=Object.entries(S.media).filter(([k,m])=>m.kind!=="audio");
 return `<h4>B-roll</h4><div class="tb">${ACTB("dup","","Duplikuj")}${ACTB("del","","Usuń")}</div>${trackRow(b,o)}${ROW("Start (s)",NUM(b+"t0",o.t0,'min="0" step="0.1"'))}${ROW("Czas (s)",NUM(b+"dur",o.dur,'min="0.3" step="0.1"'))}${ROW("Plik",SELH(b+"media",mm.map(([k,m])=>[k,m.name]),o.media))}${ROW("Układ",SELH(b+"fit",[["pip","Okienko"],["cover","Pełny ekran"]],o.fit||"pip",'data-rr="right"'))}
 ${o.fit==="cover"?"":ROW("X (środek)",RNG(b+"x",0,1,.01,o.x??.5))+ROW("Y (środek)",RNG(b+"y",0,1,.01,o.y??.3))+ROW("Szerokość",RNG(b+"w",.1,1,.01,o.w??.5))+ROW("Wysokość",RNG(b+"h",.1,1,.01,o.h??.3))}${ROW("Krycie",RNG(b+"op",0,1,.01,o.op??1))}${ADV("o_more","Więcej",ROW("Zapętlaj",CHK(b+"loop",o.loop!==false))+ROW("Od (s) w pliku",NUM(b+"src_in",o.src_in||0)))}${KFH}`}
function rMusic3(i){const m=S.music[i];if(!m)return"";const b=`music.${i}.`;
 return `<h4>Muzyka: ${esc(S.media[m.media]?.name||"")}</h4><div class="tb">${ACTB("del","","Usuń")}${ACTB("beat","markers","Markery na beatach")}${ACTB("beat","snap","Cięcia do beatu")}</div>${ROW("Głośność",RNG(b+"vol",0,1,.01,m.vol??.18))}${ROW("Start na osi (s)",NUM(b+"t0",m.t0||0))}${ROW("Od (s) w pliku",NUM(b+"src_in",m.src_in||0))}${ROW("Długość (s, puste = do końca)",NUM(b+"dur",m.dur??"",'data-null="1"'))}${ROW("Wejście (s)",RNG(b+"fi",0,5,.1,m.fi??.4))}${ROW("Wyjście (s)",RNG(b+"fo",0,8,.1,m.fo??1.5))}${KFH}`}
rEl=function(){if(!SEL)return '<p class="mu">Kliknij element na osi czasu, żeby zobaczyć jego właściwości.</p>'+_rEl().replace('<p class="mu">Zaznacz klip, nakładkę albo muzykę na osi czasu.</p>',"");
 if(SEL.t==="clip"){const i=S.seq.findIndex(c=>c.id===SEL.id);return i<0?"":rClip3(i)}
 if(SEL.t==="ov"){const i=S.over.findIndex(o=>o.id===SEL.id);if(i<0)return"";const o=S.over[i];if(o.kind==="media")return rOvMedia(i);return _rEl().replace("</h4>","</h4>"+trackRow(`over.${i}.`,o))}
 if(SEL.t==="mu")return rMusic3(SEL.id);return""};
const _renderRight=renderRight;renderRight=function(){_renderRight();kfDecorate($("#rbody"))};

/* ---------- akcje: auto-reframe, rytm ---------- */
let BPM=null;
Object.assign(ACT,{
 reframe:async a=>{const[cv,mid]=String(a).split("|");if(!S.seq.some(c=>c.media&&S.media[c.media]?.kind==="video"))return toast("Najpierw dodaj klip wideo na oś.");await saveNow();
  const r=await J("/api/reframe/"+S.id,{canvas:cv||null,mids:mid?[mid]:null});if(r.error)return toast(r.error,8000);toast("Szukam twarzy… (postęp w ⟳ Zadania)",4000);
  try{const j=await waitJob(r.job,j=>badge("twarz "+Math.round(j.p*100)+"%"));await syncExternal();setCanvas();if(cv)await reproxy();badge("");toast(j.res?.note||`Gotowe: kadr śledzi twarz (klipów: ${j.res?.faces||0}).`,8000)}catch(e){badge("");toast("Auto-reframe: "+e.message,10000)}},
 beat:async mode=>{if(!(S.music||[]).length)return toast("Najpierw dodaj muzykę (Media → Jako muzyka).");await saveNow();toast("Wykrywam beat…",0);
  const r=await J("/api/beats/"+S.id,{music:SEL&&SEL.t==="mu"?SEL.id:0,snap:mode==="snap",markers:true}).catch(e=>({error:e.message}));if(r.error)return toast(r.error,9000);
  if(r.project)applyExternal(r.project,"job");BPM=r.bpm;if(TAB==="dzwiek")renderPanel();toast(`Tempo ≈ ${r.bpm} BPM · markery co takt`+(mode==="snap"?` · przesunięte cięcia: ${r.changed||0}`:""),7000)}});

/* ---------- eksport: GPU i render rownolegly ---------- */
const _renderExport=renderExport;renderExport=function(){_renderExport();const h=[...$$("#mb h4")].find(x=>x.textContent==="Dodatki");if(!h)return;const ex=S.export||{};
 h.insertAdjacentHTML("beforebegin",`<h4>Szybkość</h4>${ROW("Kodowanie",SELH("export.accel",[["auto","Karta graficzna, jeśli jest (NVENC / QSV / AMF)"],["cpu","Tylko procesor (x264)"]],ex.accel||"auto",'data-plan="0"'))}${ROW("Render równoległy (dłuższe filmy)",CHK("export.parallel",ex.parallel!==false,'data-plan="0"'))}<p class="mu">Film dłuższy niż ok. 15 s dzieli się na fragmenty renderowane jednocześnie i sklejane bez straty jakości.</p>`)};
