/* FancyEdit 3.1 - rdzen: stan, projekt, plan, odtwarzacz, timeline */
document.documentElement.dataset.theme=localStorage.getItem("fe_theme")||"dark";
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],v=$("#v");
const J=(u,b,m)=>fetch(u,b!==undefined?{method:m||"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)}:{}).then(r=>r.json());
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let S=null,INFO=null,PLAN=null,BRAND=null,DICT=[],TAB="media",RTAB="tx",SEL=null,TL=0,playing=false,pps=60,U=[],R=[],FM=null,PK={},JOBS=[],wsel=new Set(),anchor=null,curKey="",last=0,saveT=null,planT=null,fxT=null,snapOnce=true,PV=null,pvJob=null,pvT=null,HC="",wasFresh=false,PVMSG="";
const toast=(t,ms=3500)=>{const e=$("#toast");e.textContent=t;e.style.display="block";clearTimeout(e._t);if(ms)e._t=setTimeout(()=>e.style.display="none",ms)};
const bar=p=>$("#bar").style.width=(p*100)+"%";
const getPath=(o,p)=>p.split(".").reduce((a,k)=>a==null?a:a[k],o);
function setPath(o,p,val){const ks=p.split(".");let a=o;for(let i=0;i<ks.length-1;i++){if(a[ks[i]]==null)a[ks[i]]=/^\d+$/.test(ks[i+1])?[]:{};a=a[ks[i]]}a[ks.at(-1)]=val}
const uid=()=>Math.random().toString(36).slice(2,8);
const fileURL=n=>`/api/file/${S.id}/${n}`;
const mediaURL=mid=>{const m=S.media[mid];return fileURL(m.proxy||m.file)};
const vmedia=()=>Object.entries(S.media).filter(([k,m])=>m.kind==="video");

/* ---------- undo / zapis ---------- */
const state=()=>JSON.stringify(S);
function snap(){U.push(state());if(U.length>60)U.shift();R=[]}
function restore(s){const rv=S.rev;S=JSON.parse(s);S.rev=rv;touch(true,true);renderAll()}
function undo(){if(U.length){R.push(state());restore(U.pop())}}function redo(){if(R.length){U.push(state());restore(R.pop())}}
let saving=0;
function save(){clearTimeout(saveT);saveT=setTimeout(doSave,500)}
async function doSave(){saveT=null;if(!S)return;saving++;try{const r=await J("/api/project/"+S.id,S);if(r.conflict)applyExternal(r.project,r.origin);else if(r.rev)S.rev=r.rev}catch(e){toast("Nie udało się zapisać projektu: "+e.message,8000)}finally{saving--}}
async function saveNow(){clearTimeout(saveT);await doSave()}
/* zmiany z zewnatrz (Claude Code przez MCP, zadania, przywrocenie kopii) - wczytaj na zywo, Ctrl+Z cofa */
function applyExternal(P,origin){if(!P||!P.id)return;snap();S=P;HC=curHash();$("#pn").textContent=S.name;if(SEL&&SEL.t==="clip"&&!S.seq.some(c=>c.id===SEL.id))SEL=null;if(SEL&&SEL.t==="ov"&&!S.over.some(o=>o.id===SEL.id))SEL=null;
 refreshPlan(true);renderAll();if(!playing)place(TL);toast(origin==="claude"?"Claude zmienił projekt (Ctrl+Z cofa)":origin==="restore"?"Przywrócono kopię zapasową":"Projekt zaktualizowany",3500);schedulePreview()}
async function syncExternal(){if(!S||saveT||saving)return;const r=await J("/api/rev/"+S.id);if(saveT||saving)return;
 if(r.active&&r.active!==S.id&&r.active_by==="claude"){await load(r.active);toast("Claude otworzył projekt: "+S.name,5000);return}
 if(r.rev>(S.rev||0)&&r.origin!=="ui"){const P=await J("/api/project/"+S.id);if(!saveT&&!saving)applyExternal(P,r.origin)}}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const hashS=s=>{let h=5381;for(let i=0;i<s.length;i++)h=((h<<5)+h+s.charCodeAt(i))|0;return (h>>>0).toString(36)};
const curHash=()=>hashS(JSON.stringify(S,(k,v)=>k==="name"||k==="id"||k==="rev"?undefined:v));
const pvFresh=()=>!!(PV&&PV.key===HC);
function touch(plan=true,fx=true){save();if(typeof scopeSoon==="function")scopeSoon();HC=curHash();if(plan)refreshPlan();if(wasFresh&&!pvFresh()){wasFresh=false;if(!playing)place(TL)}badge();if(fx)schedulePreview();if(typeof feTouch==="function")feTouch()}
function badge(msg){const e=$("#pvb");if(!e)return;if(msg!==undefined)PVMSG=msg;e.textContent=pvFresh()?"podgląd z efektami ✓":(PVMSG||"podgląd nieaktualny")}
function schedulePreview(force){clearTimeout(pvT);if(!S||!PLAN)return;if(!force&&(!$("#auto").checked||playing))return;pvT=setTimeout(renderPreview,force?0:2200)}
function pvModal(show,p,msg){const m=$("#pvmodal");m.classList.toggle("on",!!show);if(show){$("#pvbar").style.width=(p*100)+"%";$("#pvtxt").textContent=msg||Math.round(p*100)+"%"}}
$("#pvcancel").onclick=()=>{if(pvJob)J("/api/job/"+pvJob.id+"/cancel",{});pvJob=null;pvModal(false);badge("podgląd anulowany")};
async function renderPreview(){if(!S||!PLAN||!PLAN.total||pvFresh()||pvJob)return;const key=HC;badge("renderuję podgląd…");pvModal(true,0,"Przygotowuję…");stop();
 let r;try{r=await J("/api/preview/"+S.id,{project:S,key,w:+$("#pvq").value})}catch(e){pvModal(false);toast("Podgląd: "+e.message,9000);return}pvJob={id:r.job,key};
 for(;;){const j=await J("/api/job/"+r.job);if(!pvJob||pvJob.id!==r.job){pvModal(false);return}pvModal(true,j.p,Math.round(j.p*100)+"%  "+(j.msg||""));badge("renderuję podgląd "+Math.round(j.p*100)+"%");
  if(j.state==="done"){PV={key,url:`/api/file/${S.id}/${j.res.name}`};pvJob=null;pvModal(false);if(PV.key===HC){badge();if(!playing)place(TL)}else{badge("podgląd nieaktualny")}if(j.res.note)toast(j.res.note,9000);return}
  if(j.state==="error"){pvJob=null;pvModal(false);badge("błąd podglądu");toast("Podgląd: "+j.msg,15000);return}if(j.state==="canceled"){pvJob=null;pvModal(false);return}await sleep(400)}}
function refreshPlan(now){clearTimeout(planT);const go=async()=>{if(!S)return;PLAN=await J("/api/plan/"+S.id,S);TL=clamp(TL,0,PLAN.total);drawTL();ui();renderRight();if(TAB==="osoba"||TAB==="napisy")renderPanelSoft()};now?go():planT=setTimeout(go,120)}

/* ---------- start ---------- */
async function init(){
 [INFO,BRAND,DICT]=await Promise.all([J("/api/info"),J("/api/brand"),J("/api/dict")]);
 if(!INFO.ffmpeg)toast("Brak ffmpeg – zainstaluj ffmpeg albo użyj wersji .exe.",0);
 const h=location.hash.slice(1);
 if(h)await load(h).catch(()=>newProject());else{const ps=await J("/api/projects");ps.length?await load(ps[0].id):await newProject()}
 pollJobs();
}
async function newProject(name,canvas){S=await J("/api/project",{name:name||"Nowy projekt",canvas:canvas||"9:16"});location.hash=S.id;await afterLoad()}
async function load(pid){S=await J("/api/project/"+pid+"?ui=1");if(!S.id)throw 0;location.hash=pid;await afterLoad()}
async function afterLoad(){U=[];R=[];SEL=null;TL=0;PK={};PV=null;pvJob=null;wasFresh=false;v.removeAttribute("src");v.dataset.u="";$("#pn").textContent=S.name;setCanvas();PLAN=await J("/api/plan/"+S.id,S);HC=curHash();renderAll();place(0);schedulePreview();startTourIfFirst()}
function setCanvas(){const[a,b]=S.canvas.split(":").map(Number),vw=$("#vw");vw.style.aspectRatio=a+"/"+b;const mh=$("main").clientHeight-48;vw.style.height=Math.min(mh,($("main").clientWidth-20)*b/a)+"px";vw.style.width=(parseFloat(vw.style.height)*a/b)+"px"}
addEventListener("resize",()=>S&&setCanvas());
function renderAll(){renderTabs();renderPanel();renderRight();drawTL();ui()}

/* ---------- odtwarzacz sterowany osia czasu ---------- */
const clipAt=t=>{let r=null;if(PLAN)for(const c of PLAN.clips)if(t>=c.t0&&t<c.t1)r=c;return r};
const segAt=(c,t)=>c.segs.find(s=>t>=s.t0&&t<s.t1);
function place(t){
 TL=clamp(t,0,PLAN?PLAN.total:0);const c=clipAt(TL),gp=$("#gfxph");curKey="";
 if(pvFresh()){const url=PV.url;if(v.dataset.u!==url){v.dataset.u=url;v.src=url}v.playbackRate=1;if(Math.abs(v.currentTime-TL)>.12||!playing)v.currentTime=TL;v.style.visibility="visible";gp.style.display="none";curKey="pv";wasFresh=true;if(playing)v.play().catch(()=>{});else v.pause();return}
 if(c&&c.kind==="video"){const seg=segAt(c,TL),cl=S.seq[c.idx];
  if(seg&&(seg.kind==="vid"||seg.kind==="frz")){const url=mediaURL(cl.media);if(v.dataset.u!==url){v.dataset.u=url;v.src=url}
   const st=seg.s0+(seg.kind==="vid"?(TL-seg.t0)*c.sp:0);v.playbackRate=c.sp;if(Math.abs(v.currentTime-st)>.15||!playing)v.currentTime=st;
   v.style.visibility="visible";gp.style.display="none";curKey=c.idx+":"+seg.t0;if(playing&&seg.kind==="vid")v.play().catch(()=>{});else v.pause();return}}
 v.pause();v.style.visibility="hidden";gp.style.display="grid";
 const cl=c&&S.seq[c.idx];gp.style.background="";gp.textContent=!c?"(pusto)":c.kind==="gfx"?"Plansza: "+(INFO.templates.find(t=>t.id===cl.tpl)?.name||"")+" — „Klatka z efektami” pokaże podgląd":"Obraz: "+(S.media[cl.media]?.name||"")
 if(c&&c.kind==="image"){gp.style.background=`center/cover url(${fileURL(S.media[cl.media].file)})`;gp.textContent=""}
 curKey=c?c.idx+":g":""
}
function seek(t){playing=false;TL=clamp(t,0,PLAN.total);place(TL);ui();autoFx();if(typeof scopeSoon==="function")scopeSoon();$("#pp").textContent="Play";if(typeof feSync==="function")feSync()}
function play(){if(!PLAN||!PLAN.total)return;if(TL>=PLAN.total-.05)TL=0;playing=true;last=performance.now();clearFx();if(typeof feHide==="function")feHide();place(TL);$("#pp").textContent="Pauza"}
function stop(){playing=false;v.pause();$("#pp").textContent="Play";autoFx()}
$("#pp").onclick=()=>playing?stop():play();
function loop(now){
 if(S&&PLAN&&playing){if(pvFresh()){TL=v.currentTime;if(v.ended||TL>=PLAN.total-.03)stop();ui();requestAnimationFrame(loop);return}const dt=(now-last)/1000;last=now;const c=clipAt(TL),seg=c&&segAt(c,TL),key=c?(seg?c.idx+":"+seg.t0:c.idx+":g"):"";let driven=false;
  if(c&&c.kind==="video"&&seg&&seg.kind==="vid"&&key===curKey&&!v.paused&&v.readyState>=2){const pred=seg.t0+(v.currentTime-seg.s0)/c.sp;if(Math.abs(pred-(TL+dt))<.4){TL=pred;driven=true}}
  if(!driven)TL+=dt;
  const c2=clipAt(TL),s2=c2&&segAt(c2,TL),k2=c2?(s2?c2.idx+":"+s2.t0:c2.idx+":g"):"";if(k2!==curKey)place(TL);
  if(TL>=PLAN.total)stop();ui()}
 requestAnimationFrame(loop)}
requestAnimationFrame(loop);

/* ---------- podglad efektow (render klatki) ---------- */
let fxBusy=false;
function clearFx(){$("#fi").hidden=true;FM=null;btns()}
function btns(){$("#bf").classList.toggle("on",FM==="fx");$("#bm").classList.toggle("on",FM==="mask");$("#bb").classList.toggle("on",FM==="before")}
function autoFx(){schedulePreview()}
async function showFrame(kind,quiet){
 if(kind==null){clearFx();return}if(fxBusy&&quiet)return;fxBusy=true;
 if(!quiet)toast(kind==="mask"?"Liczę maskę…":"Renderuję klatkę…",0);
 try{const r=await fetch("/api/frame/"+S.id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({project:S,t:TL,mask:kind==="mask",before:kind==="before"})});
  if(!r.ok){toast("Błąd: "+(await r.json()).error,12000);return}
  const note=r.headers.get("X-Note"),fi=$("#fi");fi.src=URL.createObjectURL(await r.blob());fi.hidden=false;FM=kind;btns();
  if(note)toast(note,12000);else if(!quiet)$("#toast").style.display="none"}finally{fxBusy=false}}
$("#bf").onclick=()=>{PV=null;wasFresh=false;badge("renderuję podgląd…");if(!playing)place(TL);schedulePreview(true)};$("#bm").onclick=()=>showFrame(FM==="mask"?null:"mask");$("#bb").onclick=()=>showFrame(FM==="before"?null:"before");$("#fi").onclick=clearFx;
$("#auto").onchange=()=>schedulePreview();$("#pvq").onchange=()=>{PV=null;wasFresh=false;if(!playing)place(TL);schedulePreview(true)};

/* ---------- nakladki podgladu (napisy / slowa-klucze) ---------- */
function ui(){
 if(!S||!PLAN)return;const st=INFO.styles.find(s=>s.id===S.style),cap=$("#cap"),gh=$("#ghost"),cc=S.cap||{};
 $("#tm").textContent=TL.toFixed(1)+" / "+PLAN.total.toFixed(1);$("#ph").style.left=TL*pps+"px";
 let h="";if(cc.on!==false&&!pvFresh()&&!FM){const ch=PLAN.chunks.find(c=>TL>=c.t0&&TL<c.t1);if(ch){const ws=PLAN.words.filter(w=>w.s>=ch.t0-.01&&w.e<=ch.t1+.3),a=ws.filter(w=>w.s<=TL).length-1;
  h=ws.map((w,i)=>`<span style="${i===a&&cc.box?`background:${cc.hl||st.hl};color:${cc.stroke||st.stroke};-webkit-text-stroke:0;padding:0 .15em;border-radius:.2em`:`color:${i===a?(cc.hl||st.hl):(cc.color||st.color)}`}">${esc((cc.upper??st.upper)?w.w.toUpperCase():w.w)}</span>`).join(" ")}}
 cap.innerHTML=h;cap.style.top=((cc.y??.74)*100)+"%";
 const k=PLAN.keys.find(k=>TL>=k.t0&&TL<=k.t1),km=(S.key&&S.key.place)||st.kmode;
 if(k&&!pvFresh()&&!FM){gh.style.display="block";gh.style.top=((S.key?.ky??st.ky)*100)+"%";gh.style.color=S.key?.color||(st.kcolor==="#18181c"?"#fff":st.kcolor);gh.textContent=k.text}else gh.style.display="none";
 const now=PLAN.words.findIndex(w=>TL>=w.s&&TL<w.e);document.querySelector(".w.now")?.classList.remove("now");
 if(now>=0){const w=PLAN.words[now],e=document.querySelector(`.w[data-i="${w.i}"][data-m="${w.mid}"]`);e?.classList.add("now")}
 if(playing){const tl=$("#tl"),x=TL*pps;if(x>tl.scrollLeft+tl.clientWidth-40||x<tl.scrollLeft)tl.scrollLeft=x-80}
}

/* ---------- timeline ---------- */
function drawTL(){
 if(!S||!PLAN)return;const total=Math.max(PLAN.total,10),W=Math.max(total*pps+120,$("#tl").clientWidth);$("#tli").style.width=W+"px";
 const rl=$("#ruler");rl.innerHTML="";const step=pps>60?1:pps>30?2:pps>15?5:10;for(let t=0;t<=total;t+=step){const s=document.createElement("span");s.style.left=t*pps+"px";s.textContent=t+"s";rl.append(s)}
 if(typeof EXS!=="undefined"&&(EXS.a!==""||EXS.b!=="")){const io=document.createElement("i");io.className="io";const a=+(EXS.a||0),b=EXS.b===""?PLAN.total:+EXS.b;io.style.left=a*pps+"px";io.style.width=Math.max(2,(b-a)*pps)+"px";io.title="Zakres eksportu (I/O)";rl.append(io)}
 (S.markers||[]).forEach(m=>{const k=document.createElement("b");k.className="mk";k.style.left=m.t*pps+"px";k.style.background=m.c||"#ffd600";k.title=m.label||"";rl.append(k)});
 const blk=(cls,t0,t1,txt,attrs="")=>`<div class="bl ${cls}" ${attrs} style="left:${t0*pps}px;width:${Math.max(8,(t1-t0)*pps)}px">${txt}</div>`;
 let html="";PLAN.clips.forEach(c=>{const cl=S.seq[c.idx],sel=SEL&&SEL.t==="clip"&&SEL.id===cl.id,nm=c.kind==="gfx"?(INFO.templates.find(t=>t.id===cl.tpl)?.name||"Plansza"):(S.media[cl.media]?.name||"?");
  html+=blk((c.kind==="gfx"?"g":"v")+(sel?" sel":""),c.t0,c.t1,esc(nm)+(c.sp!==1?` ×${c.sp}`:""),`data-clip="${cl.id}"`+(sel&&c.kind==="video"?"":""))+(sel&&c.kind==="video"?`<div class="hd l" style="position:absolute;left:${c.t0*pps}px;top:5px;height:30px;width:6px;background:var(--acc);cursor:ew-resize" data-trim="0" data-clip="${cl.id}"></div><div style="position:absolute;left:${c.t1*pps-6}px;top:5px;height:30px;width:6px;background:var(--acc);cursor:ew-resize" data-trim="1" data-clip="${cl.id}"></div>`:"");
  if(c.ov>0)html+=`<div class="tr" style="left:${c.t0*pps+c.ov*pps/2}px" data-tr="${cl.id}" title="Przejście">${c.tt.slice(0,2)}</div>`;
  else if(c.idx>0)html+=`<div class="tr" style="left:${c.t0*pps}px;background:#333;color:#fff" data-tr="${cl.id}" title="Przejście: cięcie">|</div>`});
 $("#t-v").innerHTML=html;
 $("#t-o").innerHTML=S.over.map(o=>{const sel=SEL&&SEL.t==="ov"&&SEL.id===o.id,nm=o.kind==="graphic"?(INFO.templates.find(t=>t.id===o.tpl)?.name||o.tpl):(S.media[o.media]?.name||"b-roll");
  return blk("o"+(sel?" sel":""),o.t0,o.t0+o.dur,esc(nm),`data-ov="${o.id}"`)+(sel?`<div style="position:absolute;left:${(o.t0+o.dur)*pps-6}px;top:5px;height:30px;width:6px;background:var(--acc);cursor:ew-resize" data-ovr="${o.id}"></div>`:"")}).join("");
 $("#t-c").innerHTML=PLAN.chunks.map(c=>blk("c",c.t0,c.t1,esc(c.text))).join("");
 $("#t-k").innerHTML=PLAN.keys.map(k=>blk("k",k.t0,k.t1,esc(k.text))).join("");
 $("#t-m").innerHTML=(S.music||[]).map((m,i)=>{const sel=SEL&&SEL.t==="mu"&&SEL.id===i;return blk("m"+(sel?" sel":""),m.t0||0,(m.t0||0)+(m.dur||Math.max(1,PLAN.total-(m.t0||0))),"♪ "+esc(S.media[m.media]?.name||""),`data-mu="${i}"`)}).join("");
 drawWave();ui()}
async function peaksOf(mid){if(PK[mid])return PK[mid];try{PK[mid]=await J(`/api/peaks/${S.id}/${mid}`)}catch(e){PK[mid]=[]}return PK[mid]}
async function drawWave(){const c=$("#wv");if(!c||!PLAN)return;const W=Math.max(PLAN.total*pps+120,10);c.width=W;const x=c.getContext("2d");x.fillStyle=getComputedStyle(document.documentElement).getPropertyValue("--wave").trim()||"#d0d0d0";
 for(const cl of PLAN.clips){if(cl.kind!=="video")continue;const mid=S.seq[cl.idx].media;if(!S.media[mid]?.audio)continue;const pk=await peaksOf(mid);if(!pk.length)continue;
  for(const sg of cl.segs){if(sg.kind!=="vid")continue;const x0=Math.floor(sg.t0*pps),x1=Math.floor(sg.t1*pps);for(let i=x0;i<x1;i++){const ts=sg.s0+((i/pps)-sg.t0)*cl.sp,p=(pk[Math.min(pk.length-1,Math.floor(ts*50))]||0)/255,h=Math.max(1,p*36);x.fillRect(i,20-h/2,1,h)}}}}
const tlX=e=>e.clientX-$("#tli").getBoundingClientRect().left;
$("#ruler").onpointerdown=e=>{seek(tlX(e)/pps);const mv=ev=>seek(tlX(ev)/pps),up=()=>{removeEventListener("pointermove",mv);removeEventListener("pointerup",up)};addEventListener("pointermove",mv);addEventListener("pointerup",up)};
$("#tl").addEventListener("wheel",e=>{if(e.ctrlKey||e.metaKey){e.preventDefault();pps=clamp(pps*(e.deltaY<0?1.15:.87),8,300);drawTL()}},{passive:false});
$("#tl").addEventListener("pointerdown",e=>{
 const t=e.target;if(!S)return;
 if(t.dataset.trim!=null){e.preventDefault();snap();const cl=S.seq.find(c=>c.id===t.dataset.clip),m=S.media[cl.media],side=+t.dataset.trim;let tr=cl.trim||[0,m.dur];cl.trim=[...tr];const x0=tlX(e),orig=[...tr];
  const mv=ev=>{const dt=(tlX(ev)-x0)/pps*(cl.speed||1);cl.trim[side]=+clamp(orig[side]+dt,side?orig[0]+.3:0,side?m.dur:orig[1]-.3).toFixed(2);touch(true,false)};const up=()=>{removeEventListener("pointermove",mv);removeEventListener("pointerup",up);touch()};addEventListener("pointermove",mv);addEventListener("pointerup",up);return}
 if(t.dataset.ovr){e.preventDefault();snap();const o=S.over.find(o=>o.id===t.dataset.ovr),x0=tlX(e),d0=o.dur;const mv=ev=>{o.dur=+Math.max(.3,d0+(tlX(ev)-x0)/pps).toFixed(2);touch(false,false);drawTL()};const up=()=>{removeEventListener("pointermove",mv);removeEventListener("pointerup",up);touch()};addEventListener("pointermove",mv);addEventListener("pointerup",up);return}
 if(t.dataset.tr){SEL={t:"clip",id:t.dataset.tr};RTAB="el";renderRight();drawTL();return}
 const b=t.closest(".bl");if(!b)return;
 if(b.dataset.clip){SEL={t:"clip",id:b.dataset.clip};const i=S.seq.findIndex(c=>c.id===b.dataset.clip),x0=tlX(e);let moved=false;
  const up=ev=>{removeEventListener("pointerup",up);if(Math.abs(tlX(ev)-x0)>12&&PLAN){const t=tlX(ev)/pps;let j=PLAN.clips.findIndex(c=>t<(c.t0+c.t1)/2);if(j<0)j=PLAN.clips.length-1;const to=PLAN.clips[j].idx;if(to!==i){snap();const[x]=S.seq.splice(i,1);S.seq.splice(to,0,x);touch()}}};addEventListener("pointerup",up);RTAB="el";renderRight();drawTL()}
 else if(b.dataset.ov){SEL={t:"ov",id:b.dataset.ov};const o=S.over.find(o=>o.id===SEL.id),x0=tlX(e),t00=o.t0;let first=true;
  const mv=ev=>{if(first){snap();first=false}let t=Math.max(0,t00+(tlX(ev)-x0)/pps);const snaps=[TL,...PLAN.clips.flatMap(c=>[c.t0,c.t1])];for(const s of snaps)if(Math.abs(s-t)*pps<7)t=s;o.t0=+t.toFixed(2);drawTL()};const up=()=>{removeEventListener("pointermove",mv);removeEventListener("pointerup",up);touch()};addEventListener("pointermove",mv);addEventListener("pointerup",up);RTAB="el";renderRight();drawTL()}
 else if(b.dataset.mu!=null){SEL={t:"mu",id:+b.dataset.mu};RTAB="el";renderRight();drawTL()}
});
$("#tl").addEventListener("dblclick",e=>{if(!e.target.closest(".bl"))seek(tlX(e)/pps)});

/* ---------- operacje na osi ---------- */
function selClip(){return SEL&&SEL.t==="clip"?S.seq.find(c=>c.id===SEL.id):null}
function addClip(mid,at){const m=S.media[mid],c=m.kind==="image"?{id:uid(),media:mid,dur:3,tr:{type:"cut",dur:.4}}:{id:uid(),media:mid,trim:[0,m.dur],speed:1,tr:{type:"cut",dur:.4}};snap();const i=at==null?S.seq.length:at;S.seq.splice(i,0,c);SEL={t:"clip",id:c.id};touch();renderRight();renderPanelSoft();return c}
function addGfxClip(tpl,at){const T=INFO.templates.find(t=>t.id===tpl),c={id:uid(),kind:"gfx",tpl,dur:T.dur,p:defaults(T),tr:{type:"cut",dur:.4}};snap();S.seq.splice(at==null?S.seq.length:at,0,c);SEL={t:"clip",id:c.id};touch();RTAB="el";renderRight()}
function addOverlay(o){snap();o.id=uid();S.over.push(o);SEL={t:"ov",id:o.id};touch();RTAB="el";renderRight();drawTL()}
function defaults(T){const p={};T.params.forEach(q=>p[q.k]=q.default);return p}
function splitAt(){const c=PLAN&&clipAt(TL);if(!c||c.kind!=="video")return toast("Ustaw kursor na klipie wideo.");const seg=segAt(c,TL);if(!seg||seg.kind!=="vid")return;
 const cl=S.seq[c.idx],ts=seg.s0+(TL-seg.t0)*c.sp,tr=cl.trim||[0,S.media[cl.media].dur];if(ts-tr[0]<.2||tr[1]-ts<.2)return;snap();
 const b={...JSON.parse(JSON.stringify(cl)),id:uid(),trim:[+ts.toFixed(3),tr[1]],tr:{type:"cut",dur:.4},freezes:[]};cl.trim=[tr[0],+ts.toFixed(3)];S.seq.splice(c.idx+1,0,b);SEL={t:"clip",id:b.id};touch()}
function delSel(){if(!SEL)return;snap();if(SEL.t==="clip")S.seq=S.seq.filter(c=>c.id!==SEL.id);else if(SEL.t==="ov")S.over=S.over.filter(o=>o.id!==SEL.id);else if(SEL.t==="mu")S.music.splice(SEL.id,1);SEL=null;touch();renderRight();drawTL()}
function dupSel(){const c=selClip();if(c){snap();const d=JSON.parse(JSON.stringify(c));d.id=uid();S.seq.splice(S.seq.indexOf(c)+1,0,d);SEL={t:"clip",id:d.id};touch();renderRight()}else if(SEL&&SEL.t==="ov"){const o=S.over.find(o=>o.id===SEL.id);snap();const d=JSON.parse(JSON.stringify(o));d.id=uid();d.t0+=.3;S.over.push(d);SEL={t:"ov",id:d.id};touch();renderRight()}}
addEventListener("keydown",e=>{if(!S||e.target.isContentEditable||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||$("#pvmodal").classList.contains("on"))return;
 const k=e.key.toLowerCase();
 if((e.ctrlKey||e.metaKey)&&k==="z"){e.preventDefault();e.shiftKey?redo():undo();return}if((e.ctrlKey||e.metaKey)&&k==="y"){e.preventDefault();redo();return}
 if(e.code==="Space"){e.preventDefault();playing?stop():play()}
 else if(k==="s"&&!e.ctrlKey)splitAt();else if(k==="d"&&!e.ctrlKey)dupSel();
 else if(e.key==="Delete"||e.key==="Backspace"){if(RTAB==="tx"&&wsel.size)wordAct("del");else delSel()}
 else if(k==="k")wordAct("key");else if(k==="x")wordAct("cut");else if(k==="e")openWordEdit();
 else if(e.key==="ArrowLeft")seek(TL-(e.shiftKey?1:1/30));else if(e.key==="ArrowRight")seek(TL+(e.shiftKey?1:1/30))});
/* ---------- pola formularzy (delegacja) ---------- */
function applyField(el,final){
 if(!S)return;const p=el.dataset.path;if(!p)return;let val;
 if(el.type==="checkbox")val=el.checked;else if(el.type==="range"||el.type==="number"||el.dataset.t==="n"){val=parseFloat(el.value);if(isNaN(val))val=el.dataset.null?null:0}
 else val=el.value;if(el.dataset.null&&val==="")val=null;
 if(snapOnce){snap();snapOnce=false}setPath(S,p,val);
 const rr=el.dataset.rr;touch(el.dataset.plan!=="0",true);
 if(final&&rr==="panel")renderPanel();if(final&&rr==="right")renderRight();if(el.dataset.rrb){renderPanel();renderRight()}
 if(el.dataset.reproxy&&final)reproxy();if(final||el.type==="range")drawTL()}
document.addEventListener("pointerdown",()=>snapOnce=true,true);document.addEventListener("keydown",()=>snapOnce=true,true);
document.addEventListener("input",e=>{if(e.target.dataset?.path)applyField(e.target,false)});
document.addEventListener("change",e=>{const el=e.target;if(el.classList?.contains("bsel")){const p=el.dataset.for;snapOnce=true;snap();setPath(S,p,el.value?("brand:"+el.value):(document.querySelector(`input[data-path="${p}"]`)?.value||"#ffffff"));touch();renderPanel();renderRight();return}if(el.dataset?.path)applyField(el,true)});
init();
