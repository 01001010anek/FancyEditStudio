/* FancyEdit 3.1 - panele, inspektor, transkrypt, okna dialogowe */
const ROW=(l,h)=>`<div class="row"><span>${l}</span>${h}</div>`;
const optH=(opts,val)=>opts.map(o=>{const[a,b]=Array.isArray(o)?o:[o,o];return `<option value="${esc(a)}" ${String(a)===String(val)?"selected":""}>${esc(b)}</option>`}).join("");
const SELH=(p,opts,val,x="")=>`<select data-path="${p}" ${x}>${optH(opts,val)}</select>`;
const RNG=(p,a,b,st,val,x="")=>`<input type="range" data-path="${p}" min="${a}" max="${b}" step="${st}" value="${val??a}" ${x}>`;
const CHK=(p,val,x="")=>`<input type="checkbox" data-path="${p}" ${val?"checked":""} ${x}>`;
const TXT=(p,val,x="")=>`<input type="text" data-path="${p}" value="${esc(val)}" ${x}>`;
const NUM=(p,val,x="")=>`<input type="number" step="any" data-path="${p}" value="${val??""}" ${x}>`;
function COL(p,val,def){val=val||def||"#ffffff";const tok=String(val).startsWith("brand:")?val.slice(6):"",hex=tok?(BRAND.colors[tok]||"#ffffff"):val;
 return `<span class="sw"><select class="bsel" data-for="${p}" title="Kolor marki"><option value="">własny</option>${Object.keys(BRAND.colors).map(k=>`<option value="${k}" ${k===tok?"selected":""}>${esc(k)}</option>`).join("")}</select><input type="color" data-path="${p}" value="${hex}" ${tok?"disabled":""}></span>`}
const ACTB=(a,arg,l,cls="")=>`<button class="btn sm ${cls}" data-act="${a}" data-arg="${esc(arg??"")}">${l}</button>`;
const ST_=()=>INFO.styles.find(s=>s.id===S.style);
document.addEventListener("click",e=>{const b=e.target.closest("[data-act]");if(b&&ACT[b.dataset.act])ACT[b.dataset.act](b.dataset.arg,e)});
$$("[data-m]").forEach(b=>b.onclick=()=>openModal(b.dataset.m));$("#mx").onclick=()=>closeModal();$("#mod").onclick=e=>{if(e.target.id==="mod")closeModal()};
$("#bu").onclick=undo;$("#br").onclick=redo;$("#bimp").onclick=()=>$("#ffile").click();
$$("#rtabs button").forEach(b=>b.onclick=()=>{RTAB=b.dataset.r;renderRight()});
$("#pn").onclick=()=>{const n=prompt("Nazwa projektu",S.name);if(n){snap();S.name=n;$("#pn").textContent=n;touch(false,false)}};

/* ---------- zakladki lewe ---------- */
const TABS=[["media","Media"],["osoba","Osoba"],["look","Look"],["napisy","Napisy"],["grafiki","Grafiki"],["dzwiek","Dźwięk"]];
function renderTabs(){$("#tabs").innerHTML=TABS.map(([k,l])=>`<button data-tab="${k}" class="${TAB===k?"on":""}">${l}</button>`).join("");$$("#tabs button").forEach(b=>b.onclick=()=>{TAB=b.dataset.tab;renderTabs();renderPanel()})}
function renderPanelSoft(){const a=document.activeElement;if(a&&$("#panel").contains(a)&&/INPUT|SELECT|TEXTAREA/.test(a.tagName))return;renderPanel()}
function renderPanel(){if(!S)return;const p=$("#panel"),st=p.scrollTop;p.innerHTML=({media:pMedia,osoba:pOsoba,look:pLook,napisy:pNapisy,grafiki:pGrafiki,dzwiek:pDzwiek}[TAB])();p.scrollTop=st;if((TAB==="osoba"||TAB==="look"))loadMasks()}

const ADVO={g_Napisy:true,g_Plansze:true};
const ADV=(id,t,h)=>`<details class="adv" data-adv="${id}" ${ADVO[id]?"open":""}><summary>${t}</summary><div>${h}</div></details>`;
document.addEventListener("toggle",e=>{const d=e.target;if(d.dataset&&d.dataset.adv)ADVO[d.dataset.adv]=d.open},true);
function pMedia(){
 const items=Object.entries(S.media).map(([k,m])=>`<div class="card"><div class="t"><b title="${esc(m.name)}">${esc(m.name)}</b><span class="mu mono">${m.kind} ${m.dur?m.dur.toFixed(1)+"s":""}</span></div><div class="tb" style="margin:8px 0 0">${m.kind!=="audio"?ACTB("addclip",k,"Na oś")+ACTB("addbroll",k,"B-roll"):ACTB("addmusic",k,"Jako muzyka")}${m.kind!=="audio"?ACTB("usebg",k,"Jako tło"):""}${ACTB("delmedia",k,"Usuń")}</div></div>`).join("");
 return `<div id="drop">Upuść pliki (wideo, zdjęcia, muzyka) albo kliknij</div>${items||'<p class="mu">Brak mediów. Zaimportuj nagranie, żeby zacząć.</p>'}${ADV("fmt","Format projektu",ROW("Proporcje",SELH("canvas",INFO.canvas,S.canvas,'data-reproxy="1" data-rr="panel"'))+'<p class="mu">Zmiana formatu odświeża podglądy.</p>')}`}

let MASKS={};
async function loadMasks(){for(const[k]of vmedia())MASKS[k]=await J(`/api/mask/${S.id}/${k}`);if((TAB==="osoba"||TAB==="look")){const e=$("#mst");if(e)e.innerHTML=maskCards()}}
function maskCards(){return vmedia().map(([k,m])=>{const mt=MASKS[k]||{},ok=mt.done&&mt.done>=mt.n,j=JOBS.find(j=>j.kind==="mask"&&j.title.endsWith(m.name)&&(j.state==="run"||j.state==="queued"));
 return `<div class="card"><div class="t"><b title="${esc(m.name)}">${esc(m.name)}</b><span class="mu mono">${j?Math.round(j.p*100)+"%":ok?"gotowa":"brak"}</span></div>${j?`<div class="pbar"><i style="width:${j.p*100}%"></i></div><div class="mu">${esc(j.msg)}</div>`:""}
  <div class="mu">${ok?`${mt.engine} · ${mt.fps} kl./s`:"Maska liczy się w locie (wolno). Policz raz, a wszystko użyje cache."}</div><div class="tb" style="margin:8px 0 0">${ACTB("mask",k,ok?"Policz ponownie":"Wytnij osobę na całym klipie","pri")}${ok?ACTB("maskdel",k,"Usuń maskę"):""}</div></div>`}).join("")||'<p class="mu">Najpierw dodaj klip wideo.</p>'}
const BR={on:false,mode:"add",r:.03,range:"frame"};
function pOsoba(){const mk=S.mask;
 return `<p class="mu">Wytnij osobę raz na całym klipie. Wynik jest zapamiętany i używany przez tło, napisy za głową i efekty.</p><h4>Wycinanie na całym klipie</h4><div id="mst">${maskCards()}</div>${ACTB("maskall","","Wytnij we wszystkich klipach")}
 ${ROW("Jakość maski",SELH("mask.q",[["fast","Szybka (8 kl./s)"],["good","Dobra (12 kl./s)"],["best","Najlepsza (24 kl./s)"]],mk.q))}<div class="tb">${ACTB("showmask","","Pokaż maskę")}</div>
 ${ADV("mkadv","Zaawansowane: silnik, krawędź, przyspieszenie",`${ROW("Model",SELH("mask.engine",[["auto","Auto (najlepszy pobrany)"],["u2net_human_seg","U²-Net człowiek"],["isnet-general-use","IS-Net"],["rvm","Robust Video Matting"],["grabcut","GrabCut (bez modelu)"]],mk.engine))}${ROW("Przyspieszenie",SELH("export.accel",[["auto","Auto (GPU jeśli jest)"],["cpu","Tylko CPU"]],S.export?.accel||"auto"))}${ROW("Krawędź",RNG("mask.edge",-1,1,.05,mk.edge||0))}${ROW("Miękkość",RNG("mask.soft",0,4,.25,mk.soft??1))}<p class="mu">Modele pobierzesz w menu ☰ → Modele. ${ACTB("openmodels","","Otwórz Modele")}</p>`)}
 ${ADV("mkbr","Poprawki pędzlem",`${ROW("Pędzel",CHK("_br",BR.on,'data-local="1"'))}${ROW("Tryb",`<select id="brm"><option value="add" ${BR.mode==="add"?"selected":""}>Dodaj osobę</option><option value="sub" ${BR.mode==="sub"?"selected":""}>Usuń z osoby</option></select>`)}${ROW("Rozmiar",`<input type="range" id="brr" min="0.01" max="0.12" step="0.005" value="${BR.r}">`)}${ROW("Zakres",`<select id="brg"><option value="frame" ${BR.range==="frame"?"selected":""}>Ta klatka ±0,5 s</option><option value="clip" ${BR.range==="clip"?"selected":""}>Cały klip</option></select>`)}<p class="mu">Maluj po podglądzie (włącz pędzel i „Odśwież podgląd”). Poprawki są względem widoku bez zoomu.</p>${(mk.fixes||[]).map((f,i)=>`<div class="row"><span>${f.mode==="add"?"+":"–"} ${f.t0.toFixed(1)}–${f.t1.toFixed(1)} s</span>${ACTB("fixdel",i,"Usuń")}</div>`).join("")}`)}`}
function pLook(){const L=S.look||(S.look={}),bg=L.bg||(L.bg={mode:"none"}),pf=L.person||(L.person={}),g=(LK.g==="b"&&L.gb)?"gb":"gp",gv=L[g]||{};
 const mm=Object.entries(S.media).filter(([k,m])=>m.kind!=="audio");
 const person=`${ROW("Cień",RNG("look.person.shadow",0,.8,.05,pf.shadow||0))}${ROW("Kontur",RNG("look.person.outline",0,.02,.001,pf.outline||0))}${ROW("Kolor konturu",COL("look.person.outline_color",pf.outline_color,"#ffffff"))}${ROW("Światło krawędziowe",RNG("look.person.rim",0,1,.05,pf.rim||0))}${ROW("Kolor światła",COL("look.person.rim_color",pf.rim_color,"#ffffff"))}${ROW("Skala",RNG("look.person.scale",.5,1.5,.01,pf.scale||1))}${ROW("Przesunięcie X",RNG("look.person.dx",-.4,.4,.01,pf.dx||0))}${ROW("Przesunięcie Y",RNG("look.person.dy",-.4,.4,.01,pf.dy||0))}`;
 const grade=`<div class="seg"><button class="${LK.g!=="b"?"on":""}" data-act="gtab" data-arg="p">Osoba</button><button class="${LK.g==="b"?"on":""}" data-act="gtab" data-arg="b">Tło</button></div>
 ${LK.g==="b"&&!L.gb?'<p class="mu">Tło używa korekty osoby.</p>'+ACTB("gbmake","","Osobna korekta tła"):`${gradeRows("look."+g,gv)}${ACTB("greset",g,"Resetuj")}`}
 <h4>Skopy</h4><div class="tb">${ACTB("scope","",SCOPE.on?"Ukryj skopy":"Pokaż skopy (histogram, waveform)")}</div>${SCOPE.on?`<img id="scopeimg" style="width:100%;border:1px solid var(--ln);background:#000" src="${SCOPE.url||""}"><p class="mu">Klatka pod kursorem, bez grafik. Odświeża się po zmianach.</p>`:""}
 <h4>LUT (.cube)</h4>${ROW(L.lut?"Wczytany":"Brak",ACTB("lut","","Importuj")+(L.lut?ACTB("lutdel","","Usuń"):""))}<input type="file" id="lutf" accept=".cube" hidden>`;
 return `<h4>Presety looku</h4><div class="grid">${INFO.looks.map(l=>`<button class="tile" data-act="look" data-arg="${l.id}"><b>${esc(l.name)}</b></button>`).join("")}</div>
 <h4>Tło</h4><div class="seg">${[["none","Zostaw"],["blur","Rozmyte"],["color","Kolor"],["image","Obraz"],["video","Wideo"]].map(([a,b])=>`<button class="${bg.mode===a?"on":""}" data-act="bgmode" data-arg="${a}">${b}</button>`).join("")}</div>
 ${bg.mode==="none"?'<p class="mu">Tło bez zmian. Wycięcie osoby działa tylko pod słowa-klucze „za osobą”.</p>':""}
 ${bg.mode==="color"?ROW("Kolor",COL("look.bg.color",bg.color,"#efeeea"))+ROW("Gradient w dół",CHK("_g",!!bg.color2,'data-local="grad"')+COL("look.bg.color2",bg.color2||"#000000")):""}
 ${bg.mode==="image"||bg.mode==="video"?ROW("Plik",SELH("look.bg.media",[["","—"],...mm.filter(([k,m])=>m.kind===bg.mode).map(([k,m])=>[k,m.name])],bg.media||""))+'<p class="mu">Zaimportuj plik w zakładce Media.</p>':""}
 ${bg.mode!=="none"?'<p class="mu">Osoba jest wycinana na całym filmie. Policz maskę raz w sekcji Kolor → Wycinanie osoby.</p>':""}
 ${ADV("lkp","Osoba: cień, kontur, światło, pozycja",person)}${ADV("lkg","Korekta kolorów i LUT",grade)}`}
const LK={g:"p"};
const GR_BASE=[["b","Ekspozycja",-60,60,1],["c","Kontrast",.5,1.6,.01],["s","Nasycenie",0,2,.01],["temp","Temperatura",-1,1,.02],["tint","Odcień (zielony↔magenta)",-1,1,.02],["sh","Cienie (podnieś)",-1,1,.02],["hl","Światła (odzyskaj)",-1,1,.02]];
const GR_WHEEL=[["lift","Lift (czernie)",-1,1,.02],["gamma","Gamma (półtony)",.5,2,.01],["gain","Gain (biele)",.5,1.6,.01],["hue","Obrót barw (°)",-180,180,1]];
const GR_FX=[["vig","Winieta",0,1,.02],["grain","Ziarno",0,1,.02],["sharp","Ostrość",0,1,.02]];
const GDEF={c:1,s:1,gamma:1,gain:1};
function gradeRows(base,gv){const r=a=>a.map(([k,l,x,y,st])=>ROW(l,RNG(`${base}.${k}`,x,y,st,gv[k]??(GDEF[k]??0)))).join("");
 return r(GR_BASE)+ADV("whl_"+base,"Koła barw: lift / gamma / gain",r(GR_WHEEL)+ROW("Kolor cieni",COL(base+".lc",gv.lc,"#808080"))+ROW("Siła koloru cieni",RNG(base+".la",0,1,.02,gv.la||0))+ROW("Kolor świateł",COL(base+".gc",gv.gc,"#808080"))+ROW("Siła koloru świateł",RNG(base+".ga",0,1,.02,gv.ga||0)))+ADV("gfx_"+base,"Winieta, ziarno, ostrość",r(GR_FX))}
const SCOPE={on:false,url:"",busy:false};
async function scopeRefresh(){if(!SCOPE.on||SCOPE.busy||!S)return;SCOPE.busy=true;try{const r=await fetch("/api/scope/"+S.id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({project:S,t:TL})});if(r.ok){if(SCOPE.url)URL.revokeObjectURL(SCOPE.url);SCOPE.url=URL.createObjectURL(await r.blob());const im=$("#scopeimg");if(im)im.src=SCOPE.url}}finally{SCOPE.busy=false}}
let scT=null;function scopeSoon(){if(SCOPE.on){clearTimeout(scT);scT=setTimeout(scopeRefresh,500)}}
function fontSel(p,val){return SELH(p,INFO.fonts.map(f=>[f==="Poppins"?"":f,f]),val||"")}
function pNapisy(){const c=S.cap||(S.cap={}),k=S.key||(S.key={}),st=ST_(),mid=curMedia();
 return `<h4>Transkrypcja</h4>${mid?`<p class="mu">Klip: ${esc(S.media[mid].name)}</p>`:'<p class="mu">Dodaj klip wideo na oś.</p>'}${ROW("Model",`<select id="tmodel">${["tiny","base","small","medium"].map(x=>`<option ${x==="small"?"selected":""}>${x}</option>`).join("")}</select>`)}${ROW("Język",`<select id="tlang"><option value="pl">polski</option><option value="en">English</option><option value="auto">auto</option></select>`)}
 <div class="tb">${ACTB("transcribe","","Transkrybuj","pri")}${ACTB("pastetext","","Wklej tekst")}</div><p class="mu">Po transkrypcji: kliknij słowo w transkrypcie (prawy panel) i naciśnij E, żeby je poprawić, K = słowo-klucz.</p>
 <h4>Styl</h4><div class="grid">${INFO.styles.map(s=>`<button class="tile ${s.id===S.style?"on":""}" data-act="style" data-arg="${s.id}"><b>${esc(s.name)}</b><small>${esc(s.desc)}</small></button>`).join("")}</div>
 <h4>Napisy</h4>${ROW("Włączone",CHK("cap.on",c.on!==false))}${ROW("Słów w linii",RNG("cap.words",1,6,1,c.words||3))}${ROW("Wysokość (od góry)",RNG("cap.y",.08,.92,.01,c.y??.74))}
 ${ADV("capv","Wygląd napisów",`${ROW("Rozmiar",RNG("cap.size",.04,.12,.002,c.size||.072))}${ROW("Animacja",SELH("cap.anim",[["pop","Pop"],["rise","Wjazd"],["fade","Zanik"],["none","Brak"]],c.anim||"pop"))}${ROW("Font",fontSel("cap.font",c.font))}${ROW("Kolor",COL("cap.color",c.color,st.color))}${ROW("Podświetlenie",COL("cap.hl",c.hl,st.hl))}${ROW("Obrys",COL("cap.stroke",c.stroke,st.stroke))}${ROW("Wersaliki",CHK("cap.upper",c.upper??st.upper))}${ROW("Tło pod aktywnym słowem",CHK("cap.box",!!c.box))}${ROW("Cień",RNG("cap.shadow",0,8,1,c.shadow??3))}${ROW("Strefy bezpieczne",CHK("cap.safe",c.safe!==false))}${ROW("Omijaj twarz",CHK("cap.avoid",!!c.avoid))}${ROW("Limit znaków/s",RNG("cap.cps",8,30,1,c.cps||17))}<p class="mu">„Omijaj twarz” używa maski osoby (policz ją w sekcji Kolor → Wycinanie osoby).</p>`)}
 ${ADV("keyv","Słowa-klucze",`${ROW("Położenie",SELH("key.place",[["","Wg stylu"],["behind","Za osobą"],["front","Przed osobą"]],k.place||""))}${ROW("Wysokość",RNG("key.ky",.1,.7,.01,k.ky??st.ky))}${ROW("Rozmiar",RNG("key.size",.05,.4,.01,k.size||st.ksize||.2))}${ROW("Kolor",COL("key.color",k.color,st.kcolor))}${ROW("Akcent",COL("key.accent",k.accent,st.accent))}${ROW("Font",fontSel("key.font",k.font))}`)}
 ${ADV("tools","Narzędzia i słownik",`<div class="tb">${ACTB("autokeys","","Auto słowa-klucze")}${ACTB("fillers","","Zaznacz „yyy/eee”")}${ACTB("takes","","Wykryj powtórki")}${ACTB("applydict","","Zastosuj słownik")}</div><h4>Słownik poprawek</h4><textarea id="dict" placeholder="błędnie => poprawnie">${esc(DICT.map(p=>p.join(" => ")).join("\n"))}</textarea><p class="mu">Jedna para na linię. Stosowany automatycznie po transkrypcji.</p>`)}`}
function pGrafiki(){const cats=[...new Set(INFO.templates.map(t=>t.cat))];
 return `<h4>Szablony filmów</h4><div class="tb">${ACTB("film","matura","Reel matura")}${ACTB("film","prosty","Prosty reel")}</div><p class="mu">Dodaj grafikę, zaznacz ją na osi i przeciągaj po podglądzie (uchwyty, linie pomocnicze). Film renderuje się dopiero po „Odśwież podgląd”.</p>
 ${cats.map(c=>ADV("g_"+c,esc(c),`<div class="grid">${INFO.templates.filter(t=>t.cat===c).map(t=>`<div class="tile" style="cursor:default"><b>${esc(t.name)}</b><div class="tb" style="margin:6px 0 0">${t.full?ACTB("tpl",t.id+"|start","Początek")+ACTB("tpl",t.id+"|end","Koniec"):""}${ACTB("tpl",t.id+"|ov",t.full?"Nakładka":"Dodaj")}</div></div>`).join("")}</div>`)).join("")}`}
function pDzwiek(){const a=S.audio||(S.audio={});
 return `<h4>Głos</h4>${ROW("Odszumianie",SELH("audio.denoise",[["off","Wyłączone"],["light","Lekkie (domyślne)"],["strong","Mocne"]],a.denoise||"light"))}${ROW("Korektor (EQ)",SELH("audio.eq",[["none","Brak"],["clear","Klarowny głos"],["warm","Ciepły głos"],["deess","Mniej syczenia (de-esser)"]],a.eq||"none"))}
 <h4>Muzyka</h4>${(S.music||[]).map((m,i)=>`<div class="card"><div class="t"><b>${esc(S.media[m.media]?.name||"")}</b>${ACTB("mudel",i,"Usuń")}</div>${ROW("Głośność",RNG(`music.${i}.vol`,0,1,.01,m.vol??.18))}${ROW("Start (s)",NUM(`music.${i}.t0`,m.t0||0))}${ROW("Od (s) w pliku",NUM(`music.${i}.src_in`,m.src_in||0))}${ROW("Długość (s, puste = do końca)",NUM(`music.${i}.dur`,m.dur??"",'data-null="1"'))}${ROW("Wejście (s)",RNG(`music.${i}.fi`,0,5,.1,m.fi??.4))}${ROW("Wyjście (s)",RNG(`music.${i}.fo`,0,8,.1,m.fo??1.5))}</div>`).join("")||'<p class="mu">Dodaj plik audio w zakładce Media i kliknij „Jako muzyka”.</p>'}
 ${ADV("audv","Zaawansowane: normalizacja, cisza, efekty, ducking",`${ROW("Normalizacja −14 LUFS",CHK("audio.norm",a.norm!==false))}${ROW("Wytnij ciszę > (s, 0=wył.)",RNG("audio.gap",0,1.5,.1,a.gap||0))}${ROW("Whoosh/pop przy przejściach",CHK("audio.sfx",a.sfx!==false))}${ROW("Głośność SFX",RNG("audio.sfx_vol",0,1,.05,a.sfx_vol??.5))}${ROW("Ducking (ściszaj pod głos)",CHK("audio.duck",a.duck!==false))}`)}`}
const tnum=(p,val,a,b,s)=>RNG(p,a,b,s,val);
document.addEventListener("change",e=>{const el=e.target;
 if(el.dataset?.local==="grad"){snap();S.look.bg.color2=el.checked?"#000000":"";touch();renderPanel()}
 if(el.id==="brm")BR.mode=el.value;if(el.id==="brg")BR.range=el.value;if(el.dataset?.path==="_br"){BR.on=el.checked;$("#bc").style.pointerEvents=BR.on?"auto":"none";if(BR.on&&FM!=="fx")showFrame("fx")}
 if(el.id==="lutf"&&el.files[0]){upload(`/api/lut/${S.id}`,el.files[0]).then(()=>{snap();S.look.lut="lut.cube";touch();renderPanel()})}
 if(el.id==="dict"){DICT=el.value.split("\n").map(l=>l.split("=>").map(x=>x.trim())).filter(p=>p.length===2&&p[0]);J("/api/dict",DICT)}});
document.addEventListener("input",e=>{if(e.target.id==="brr")BR.r=+e.target.value});

/* ---------- pedzel maski ---------- */
(()=>{const c=$("#bc");let pts=[],drawing=false;const xy=e=>{const r=c.getBoundingClientRect();return[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height]};
 const paint=()=>{c.width=c.clientWidth;c.height=c.clientHeight;const x=c.getContext("2d");x.clearRect(0,0,c.width,c.height);x.strokeStyle=BR.mode==="add"?"rgba(255,255,255,.8)":"rgba(255,60,60,.8)";x.lineWidth=BR.r*2*c.width;x.lineCap=x.lineJoin="round";x.beginPath();pts.forEach(([a,b],i)=>i?x.lineTo(a*c.width,b*c.height):x.moveTo(a*c.width,b*c.height));if(pts.length===1)x.lineTo(pts[0][0]*c.width+.1,pts[0][1]*c.height);x.stroke()};
 c.onpointerdown=e=>{if(!BR.on)return;drawing=true;pts=[xy(e)];c.setPointerCapture(e.pointerId);paint()};c.onpointermove=e=>{if(drawing){pts.push(xy(e));paint()}};
 c.onpointerup=e=>{if(!drawing)return;drawing=false;const cl=clipAt(TL),seg=cl&&segAt(cl,TL);if(!cl||cl.kind!=="video"||!seg){pts=[];paint();return}
  const k=S.seq[cl.idx],ts=seg.s0+(TL-seg.t0)*cl.sp,m=S.media[k.media];snap();(S.mask.fixes=S.mask.fixes||[]).push({mid:k.media,t0:BR.range==="clip"?0:Math.max(0,ts-.5),t1:BR.range==="clip"?m.dur:ts+.5,mode:BR.mode,pts:pts.map(p=>[+p[0].toFixed(4),+p[1].toFixed(4)]),r:BR.r});pts=[];paint();touch();if((TAB==="osoba"||TAB==="look"))renderPanel();showFrame("fx",true)}})();

/* ---------- akcje ---------- */
function upload(url,file,fields={}){return new Promise((ok,no)=>{const fd=new FormData();fd.append("file",file);for(const k in fields)fd.append(k,fields[k]);const x=new XMLHttpRequest();x.open("POST",url);x.upload.onprogress=e=>bar(e.loaded/e.total*.9);x.onload=()=>{bar(0);try{ok(JSON.parse(x.responseText))}catch(e){ok({})}};x.onerror=()=>{bar(0);no(new Error("błąd wysyłania"))};x.send(fd)})}
async function waitJob(jid,fn){for(;;){const j=await J("/api/job/"+jid);fn&&fn(j);if(j.state==="done")return j;if(j.state==="error"||j.state==="canceled")throw new Error(j.msg||j.state);await new Promise(r=>setTimeout(r,700))}}
async function importFiles(files){for(const f of files){toast("Wysyłam: "+f.name,0);try{const r=await upload(`/api/media/${S.id}`,f);const j=await waitJob(r.job,j=>toast(`${f.name}: ${j.msg||"…"}`,0));S.media[j.res.mid]=j.res.media;const first=!S.seq.length&&j.res.media.kind==="video";
  if(first){S.seq.push({id:uid(),media:j.res.mid,trim:[0,j.res.media.dur],speed:1,tr:{type:"cut",dur:.4}})}touch();renderAll();refreshPlan(true);toast("Zaimportowano: "+f.name)}catch(e){toast("Błąd importu: "+e.message,12000)}}}
$("#ffile").onchange=e=>{importFiles([...e.target.files]);e.target.value=""};
document.addEventListener("dragover",e=>{if(e.target.closest("#drop")){e.preventDefault();$("#drop").classList.add("h")}});document.addEventListener("dragleave",e=>{$("#drop")?.classList.remove("h")});
document.addEventListener("drop",e=>{if(e.target.closest("#drop")){e.preventDefault();importFiles([...e.dataTransfer.files])}});
document.addEventListener("click",e=>{if(e.target.closest("#drop"))$("#ffile").click()});
const ACT={
 addclip:k=>addClip(k),addbroll:k=>addOverlay({kind:"media",media:k,t0:+TL.toFixed(2),dur:Math.min(S.media[k].dur||3,4)||3,fit:"pip",x:.72,y:.28,w:.44,h:.3,loop:true}),
 addmusic:k=>{snap();(S.music=S.music||[]).push({media:k,t0:0,vol:.18});touch(true,false);renderPanel();drawTL()},usebg:k=>{snap();S.look.bg={...S.look.bg,mode:S.media[k].kind,media:k};touch();renderPanel()},
 delmedia:k=>{if(!confirm("Usunąć medium i klipy, które go używają?"))return;snap();delete S.media[k];S.seq=S.seq.filter(c=>c.media!==k);S.over=S.over.filter(o=>o.media!==k);S.music=(S.music||[]).filter(m=>m.media!==k);touch();renderAll()},
 look:id=>{const l=INFO.looks.find(x=>x.id===id).look;snap();S.look={...JSON.parse(JSON.stringify(l)),lut:S.look.lut};touch();renderPanel()},
 bgmode:m=>{snap();S.look.bg={...(S.look.bg||{}),mode:m};touch();renderPanel()},gtab:g=>{LK.g=g;renderPanel()},gbmake:()=>{snap();S.look.gb={...(S.look.gp||{})};LK.g="b";touch();renderPanel()},
 greset:g=>{snap();S.look[g]={};touch();renderPanel()},lut:()=>$("#lutf").click(),lutdel:()=>{snap();S.look.lut=null;touch();renderPanel()},
 style:id=>{snap();S.style=id;touch();renderPanel()},openmodels:()=>openModal("models"),showmask:()=>showFrame("mask"),
 fixdel:i=>{snap();S.mask.fixes.splice(+i,1);touch();renderPanel()},mudel:i=>{snap();S.music.splice(+i,1);touch();renderPanel();drawTL()},
 mask:async k=>{const jid=(await J(`/api/mask/${S.id}/${k}`,{engine:S.mask.engine,q:S.mask.q,pref:S.export?.accel||"auto"})).job;toast("Maska w kolejce (zakładka Zadania).");openModal("jobs");waitJob(jid).then(async j=>{MASKS[k]=await J(`/api/mask/${S.id}/${k}`);if((TAB==="osoba"||TAB==="look"))renderPanel();toast(j.note||"Maska gotowa.",j.note?12000:3000);autoFx()}).catch(e=>toast("Maska: "+e.message,12000))},
 maskall:()=>vmedia().forEach(([k])=>ACT.mask(k)),maskdel:async k=>{await J(`/api/mask/${S.id}/${k}`,undefined,"DELETE").catch(()=>fetch(`/api/mask/${S.id}/${k}`,{method:"DELETE"}));MASKS[k]={};renderPanel()},
 transcribe:async()=>{const mid=curMedia();if(!mid)return toast("Dodaj klip wideo na oś.");const m=S.media[mid];if(m.words.length&&!confirm("Nadpisać obecny transkrypt?"))return;
  toast("Transkrypcja w kolejce…",0);try{const r=await J(`/api/transcribe/${S.id}/${mid}`,{size:$("#tmodel")?.value||"small",lang:$("#tlang")?.value||"pl"});const j=await waitJob(r.job,j=>toast(j.msg||"Transkrypcja…",0));snap();m.words=j.res;wsel.clear();touch();RTAB="tx";renderRight();toast("Gotowe: "+m.words.length+" słów")}catch(e){toast("Błąd transkrypcji: "+e.message,15000)}},
 pastetext:()=>{const mid=curMedia();if(!mid)return;const t=prompt("Wklej tekst filmu (czasy rozłożone proporcjonalnie – przybliżenie).");if(!t)return;snap();const m=S.media[mid],ws=t.trim().split(/\s+/),tot=ws.reduce((a,w)=>a+w.length+2,0);let c=0;
  m.words=ws.map(w=>{const d=(w.length+2)/tot*m.dur,o={w,s:+c.toFixed(3),e:+(c+d*.9).toFixed(3),key:false,cut:false};c+=d;return o});touch();renderRight()},
 autokeys:()=>{const m=S.media[curMedia()];if(!m||!m.words.length)return;snap();let last=-9;const STOP=new Set("oraz które który która jestem jesteś będzie można właśnie jeszcze bardzo dlatego ponieważ także również tylko wszystko kiedy gdzie przez przed między about there their which would could should because really actually".split(" "));
  m.words.forEach(w=>w.key=false);m.words.forEach(w=>{const c=w.w.toLowerCase().replace(/[^\p{L}\d]/gu,"");if(!w.cut&&c.length>=6&&!STOP.has(c)&&w.s-last>=2.2){w.key=true;last=w.e}});touch();renderRight();toast("Zaznaczono słowa-klucze (heurystyka). Popraw je klawiszem K.",5000)},
 fillers:()=>{const m=S.media[curMedia()];if(!m)return;snap();let n=0;m.words.forEach(w=>{if(/^(e+|y+|eh+|em+|hm+|mm+|um+|uh+|yhm)[.,!?…]*$/i.test(w.w.trim())){w.cut=true;n++}});if(!n){U.pop();return toast("Nie znalazłem „yyy/eee”.")}touch();renderRight();toast("Wycięto "+n+" wypełniaczy.")},
 takes:()=>{const m=S.media[curMedia()];if(!m)return;const ws=m.words,sn=[];let cur=[];ws.forEach((w,i)=>{cur.push(i);if(/[.!?…]$/.test(w.w)||(ws[i+1]&&ws[i+1].s-w.e>.8)){sn.push(cur);cur=[]}});if(cur.length)sn.push(cur);
  const set=a=>new Set(a.map(i=>ws[i].w.toLowerCase().replace(/[^\p{L}\d]/gu,"")));const dice=(a,b)=>{let n=0;a.forEach(x=>b.has(x)&&n++);return 2*n/(a.size+b.size||1)};snap();let n=0;
  for(let i=0;i<sn.length;i++)for(let j=i+1;j<=Math.min(sn.length-1,i+3);j++)if(sn[i].length>=3&&dice(set(sn[i]),set(sn[j]))>=.7){sn[i].forEach(k=>ws[k].cut=true);n++;break}
  if(!n){U.pop();return toast("Nie wykryłem powtórzonych podejść.")}touch();renderRight();toast("Wycięto "+n+" wcześniejszych podejść (heurystyka). Cofnij Ctrl+Z, jeśli to pomyłka.",6000)},
 applydict:async()=>{const m=S.media[curMedia()];if(!m)return;snap();m.words=await J("/api/dict/apply",m.words);touch();renderRight()},
 tpl:a=>{const[id,where]=a.split("|"),T=INFO.templates.find(t=>t.id===id);if(where==="start")addGfxClip(id,0);else if(where==="end")addGfxClip(id);else addOverlay({kind:"graphic",tpl:id,t0:+TL.toFixed(2),dur:T.dur,p:defaults(T)})},
 film:kind=>{snap();const L=INFO.looks.find(l=>l.id==="studio").look;if(kind==="matura"){S.look={...JSON.parse(JSON.stringify(L)),lut:null};S.style="studio";S.key={...(S.key||{}),place:"behind"};S.cap={...(S.cap||{}),y:.17,on:true};
   const lg=BRAND.logos[0]?.id||"";S.seq.unshift({id:uid(),kind:"gfx",tpl:"title",dur:2.5,p:{...defaults(INFO.templates.find(t=>t.id==="title")),title:"Tytuł filmu",logo:lg},tr:{type:"cut",dur:.4}});
   if(S.seq[1])S.seq[1].tr={type:"fade",dur:.4};S.seq.push({id:uid(),kind:"gfx",tpl:"outro",dur:3,p:{...defaults(INFO.templates.find(t=>t.id==="outro")),url:"powe.edu.pl",logo:lg},tr:{type:"whip",dur:.4}});toast("Reel matura: ustawiono look, napisy (17% od góry), plansze. Policz maskę w sekcji Kolor → Wycinanie osoby.",7000)}
  else{S.look=JSON.parse(JSON.stringify(INFO.looks.find(l=>l.id==="original").look));S.style="clean";toast("Prosty reel.")}touch();renderAll()},
 tr:()=>{}
};

/* ---------- prawy panel ---------- */
let TRM=null;
function curMedia(){if(TRM&&S.media[TRM])return TRM;const sc=selClip();if(sc&&sc.media&&S.media[sc.media]?.kind==="video")return sc.media;const pc=PLAN&&clipAt(TL);if(pc&&pc.kind==="video")return S.seq[pc.idx].media;const f=S.seq.find(c=>c.media&&S.media[c.media]?.kind==="video");return f?f.media:(vmedia()[0]||[])[0]}
function src2tl(mid,ts){if(!PLAN)return null;for(const c of PLAN.clips){if(c.kind!=="video"||S.seq[c.idx].media!==mid)continue;for(const s of c.segs)if(s.kind==="vid"&&ts>=s.s0&&ts<s.s1)return s.t0+(ts-s.s0)/c.sp}return null}
function renderRight(){$$("#rtabs button").forEach(b=>b.classList.toggle("on",b.dataset.r===RTAB));if(RTAB==="ai"){if(!$("#aipanel"))$("#rbody").innerHTML=rAI();aiUpdate();feSync();return}$("#rbody").innerHTML=RTAB==="tx"?rTx():rEl();feSync()}
function rTx(){const mid=curMedia();if(!mid)return '<p class="mu">Brak klipu wideo. Zaimportuj nagranie.</p>';const m=S.media[mid],vm=vmedia();
 return `${vm.length>1?`<div class="tb"><select id="trm">${vm.map(([k,x])=>`<option value="${k}" ${k===mid?"selected":""}>${esc(x.name)}</option>`).join("")}</select></div>`:""}
 <div class="tb">${ACTB("transcribe","","Transkrybuj","pri")}${ACTB("pastetext","","Wklej tekst")}${ACTB("autokeys","","Auto ★")}${ACTB("fillers","","yyy/eee")}${ACTB("takes","","Powtórki")}</div>
 <div class="tb"><button class="btn sm" data-wa="edit">Edytuj (E)</button><button class="btn sm" data-wa="key">Klucz</button><button class="btn sm" data-wa="cut">Wytnij</button><button class="btn sm" data-wa="merge">Scal</button><button class="btn sm" data-wa="del">Usuń</button></div>
 <div id="words">${m.words.length?m.words.map((w,i)=>`<span class="w${w.key?" key":""}${w.cut?" cut":""}${wsel.has(i)?" sel":""}${src2tl(mid,(w.s+w.e)/2)==null&&!w.cut?" out":""}" data-i="${i}" data-m="${mid}">${esc(w.w)}</span> `).join(""):'<span class="mu">Brak transkryptu. Kliknij „Transkrybuj” (najpierw pobierz model w menu Modele) albo „Wklej tekst”.</span>'}</div>
 <div class="mu" style="margin-top:8px">klik = skocz · <b>E</b> lub dwuklik = edytuj w okienku · shift = zakres · K klucz · X wytnij · Del usuń</div>`}
document.addEventListener("change",e=>{if(e.target.id==="trm"){TRM=e.target.value;renderRight()}});
document.addEventListener("click",e=>{const b=e.target.closest("[data-wa]");if(b)return wordAct(b.dataset.wa);const w=e.target.closest(".w");if(!w)return;
 const i=+w.dataset.i,mid=w.dataset.m,m=S.media[mid];if(e.shiftKey&&anchor!=null){wsel=new Set();for(let k=Math.min(anchor,i);k<=Math.max(anchor,i);k++)wsel.add(k)}else if(e.ctrlKey||e.metaKey){wsel.has(i)?wsel.delete(i):wsel.add(i);anchor=i}else{wsel=new Set([i]);anchor=i}
 const t=src2tl(mid,(m.words[i].s+m.words[i].e)/2);if(t!=null&&!e.shiftKey)seek(t);renderRight()});
document.addEventListener("dblclick",e=>{const el=e.target.closest(".w");if(!el)return;wsel=new Set([+el.dataset.i]);anchor=+el.dataset.i;openWordEdit()});
let WE=null;
function openWordEdit(){const mid=curMedia();if(!mid||!wsel.size)return toast("Najpierw kliknij słowo w transkrypcie, potem naciśnij E.");const W=S.media[mid].words,ix=[...wsel].sort((x,y)=>x-y);WE={mid,ix};
 $("#wtext").value=ix.map(i=>W[i].w).join(" ");$("#wkey").checked=ix.every(i=>W[i].key);$("#wcut").checked=ix.every(i=>W[i].cut);
 $("#winfo").textContent=ix.length>1?`Zaznaczono ${ix.length} słowa – zapis scali je w jedno.`:`Czas: ${W[ix[0]].s.toFixed(2)}–${W[ix[0]].e.toFixed(2)} s`;
 $("#wmod").classList.add("on");setTimeout(()=>{$("#wtext").focus();$("#wtext").select()},30)}
function closeWordEdit(){WE=null;$("#wmod").classList.remove("on")}
function saveWord(){if(!WE)return;const{mid,ix}=WE,m=S.media[mid],W=m.words,t=$("#wtext").value.trim();snap();
 if(!t){m.words=W.filter((_,i)=>!ix.includes(i));wsel.clear()}
 else{const f=W[ix[0]];f.w=t;f.e=W[ix.at(-1)].e;f.key=$("#wkey").checked;f.cut=$("#wcut").checked;if(ix.length>1){m.words=W.filter((_,i)=>!ix.slice(1).includes(i));wsel=new Set([ix[0]])}}
 closeWordEdit();touch();renderRight()}
$("#wsave").onclick=saveWord;$("#wcancel").onclick=closeWordEdit;$("#wx").onclick=closeWordEdit;$("#wmod").onclick=e=>{if(e.target.id==="wmod")closeWordEdit()};
$("#wtext").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();saveWord()}if(e.key==="Escape")closeWordEdit();e.stopPropagation()});
function wordAct(a){if(a==="edit")return openWordEdit();const mid=curMedia();if(!mid||!wsel.size)return;const W=S.media[mid].words,ix=[...wsel].sort((x,y)=>x-y);snap();
 if(a==="key"||a==="cut"){const on=!ix.every(i=>W[i][a]);ix.forEach(i=>W[i][a]=on)}
 else if(a==="del"){S.media[mid].words=W.filter((_,i)=>!wsel.has(i));wsel.clear()}
 else if(a==="merge"&&ix.length>1){const f=W[ix[0]];f.w=ix.map(i=>W[i].w).join(" ");f.e=W[ix.at(-1)].e;f.key=ix.some(i=>W[i].key);f.cut=false;S.media[mid].words=W.filter((_,i)=>!ix.slice(1).includes(i));wsel=new Set([ix[0]])}
 touch();renderRight()}

function paramForm(T,base){return T.params.map(q=>{const p=base+q.k,val=getPath(S,p)??q.default;
 if(q.type==="area")return `<div class="mu" style="margin-top:6px">${esc(q.label)}</div><textarea data-path="${p}" data-plan="0">${esc(val)}</textarea>`;
 let h="";if(q.type==="text")h=TXT(p,val);else if(q.type==="color")h=COL(p,val,q.default);else if(q.type==="num")h=RNG(p,q.min??0,q.max??100,q.step??1,val);else if(q.type==="sel")h=SELH(p,q.opts,val);else if(q.type==="bool")h=CHK(p,val);else if(q.type==="font")h=SELH(p,INFO.fonts.map(f=>[f==="Poppins"?"":f,f]),val||"");
 else if(q.type==="logo")h=SELH(p,[["","—"],...BRAND.logos.map(l=>[l.id,l.label])],val);
 return ROW(q.label,h)}).join("")}
function rEl(){
 if(!SEL)return `<p class="mu">Zaznacz klip, nakładkę albo muzykę na osi czasu.</p><h4>Markery (M)</h4>${(S.markers||[]).map((m,k)=>`<div class="row"><span class="sw"><input type="color" data-path="markers.${k}.c" value="${m.c||"#ffd600"}" style="width:26px"><input type="text" data-path="markers.${k}.label" value="${esc(m.label||"")}" style="width:120px"></span><span class="sw"><span class="mono mu">${m.t.toFixed(1)}s</span>${ACTB("mkgo",m.t,"Idź")}${ACTB("mkdel",k,"×")}</span></div>`).join("")||'<p class="mu">Naciśnij M, żeby dodać marker w miejscu kursora.</p>'}<h4>Zakres In/Out</h4><p class="mu">I = początek, O = koniec zakresu eksportu${EXS.a!==""||EXS.b!==""?` (teraz ${EXS.a||0}–${EXS.b||(PLAN?PLAN.total.toFixed(1):"koniec")} s) ${ACTB("ioclr","","Wyczyść")}`:""}.</p>`;
 const acts=`<div class="tb" style="margin-top:12px">${ACTB("split","","Podziel (S)")}${ACTB("dup","","Duplikuj (D)")}${ACTB("del","","Usuń","")}</div>`;
 if(SEL.t==="clip"){const i=S.seq.findIndex(c=>c.id===SEL.id);if(i<0)return"";const c=S.seq[i],b=`seq.${i}.`,pc=PLAN?.clips.find(x=>x.idx===i);
  const tr=i>0?`<h4>Przejście z poprzedniego</h4>${ROW("Typ",SELH(b+"tr.type",INFO.transitions,c.tr?.type||"cut"))}${ROW("Czas (s)",RNG(b+"tr.dur",.1,1.2,.05,c.tr?.dur||.4))}`:"";
  const mv=`<div class="tb">${ACTB("mvl",i,"← Wcześniej")}${ACTB("mvr",i,"Później →")}</div>`;
  const fd=`<h4>Wejście i wyjście</h4>${ROW("Pojawianie z czerni (s)",RNG(b+"fin",0,3,.05,c.fin||0))}${ROW("Znikanie do czerni (s)",RNG(b+"fout",0,3,.05,c.fout||0))}`;
  const cg=c.grade||{},cgr=ADV("cgrade","Korekta kolorów tego klipu",`<p class="mu">Nakłada się na look projektu (jak grading per klip).</p>${gradeRows(b+"grade",cg)}<div class="tb">${ACTB("gcopy",i,"Kopiuj korektę")}${ACTB("gpaste",i,"Wklej korektę")}${ACTB("gclr",i,"Wyczyść")}</div>`);
  const ctf=c.tf||{},ctfr=ADV("ctf","Transformacja (pozycja, skala, obrót, odbicie)",`${ROW("Pozycja X",RNG(b+"tf.x",-.5,.5,.005,ctf.x||0))}${ROW("Pozycja Y",RNG(b+"tf.y",-.5,.5,.005,ctf.y||0))}${ROW("Skala",RNG(b+"tf.s",.25,3,.01,ctf.s??1))}${ROW("Obrót (°)",RNG(b+"tf.r",-180,180,.5,ctf.r||0))}${ROW("Odbij w poziomie",CHK(b+"tf.fh",ctf.fh))}${ROW("Odbij w pionie",CHK(b+"tf.fv",ctf.fv))}${ACTB("ctfreset",i,"Reset")}`);
  if(c.kind==="gfx"){const T=INFO.templates.find(t=>t.id===c.tpl);return `<h4>Plansza: ${esc(T.name)}</h4>${ROW("Czas (s)",RNG(b+"dur",.5,15,.1,c.dur))}${paramForm(T,b+"p.")}${fd}${tr}${mv}${acts}`}
  const m=S.media[c.media];const kb=ROW("Powolny zoom (Ken Burns)",RNG(b+"kb",0,.4,.01,c.kb||0));
  if(m.kind==="image")return `<h4>Obraz: ${esc(m.name)}</h4>${ROW("Czas (s)",RNG(b+"dur",.5,15,.1,c.dur||3))}${kb}${fd}${cgr}${ctfr}${tr}${mv}${acts}`;
  const rf=c.reframe||{};
  return `<h4>${esc(m.name)}</h4>${ROW("Prędkość",NUM(b+"speed",c.speed||1,'min="0.25" max="4" step="0.05"'))}${ROW("Głośność",RNG(b+"vol",0,2,.05,c.vol??1))}${ROW("Wycisz",CHK(b+"mute",c.mute))}
  ${ROW("Początek (s)",NUM(b+"trim.0",(c.trim||[0,m.dur])[0]))}${ROW("Koniec (s)",NUM(b+"trim.1",(c.trim||[0,m.dur])[1]))}
  <h4>Ruch i kadr</h4>${ROW("Punch-in (nadpisz)",RNG(b+"punch",1,1.3,.01,c.punch||S.motion?.punch||1.06))}${ROW("Reframe",SELH(b+"reframe.mode",[["center","Środek"],["offset","Ręczny"],["track","Śledzenie osoby"]],rf.mode||"center"))}${ROW("Pozycja X",RNG(b+"reframe.x",0,1,.01,rf.x??.5))}${kb}
  <p class="mu">Śledzenie osoby wymaga policzonej maski i jest wolniejsze. Dla wideo pionowego reframe nic nie zmienia.</p>${ROW("Stabilizacja",RNG(b+"stab",0,1,.05,c.stab||0))}<p class="mu">Stabilizacja (ffmpeg deshake) wydłuża render. 0 = wyłączona.</p>
  <div class="tb">${ACTB("zoomkf","","+ Zoom w kursorze")}${ACTB("freeze","","Zatrzymaj klatkę (1 s)")}</div>${(c.zoom||[]).map((z,k)=>ROW(`Zoom @ ${z.t.toFixed(1)} s`,RNG(b+`zoom.${k}.z`,1,2,.02,z.z)+ACTB("zoomdel",i+"|"+k,"×"))).join("")}${(c.freezes||[]).map((z,k)=>ROW(`Klatka @ ${z.t.toFixed(1)} s`,NUM(b+`freezes.${k}.dur`,z.dur)+ACTB("frzdel",i+"|"+k,"×"))).join("")}${fd}${cgr}${ctfr}${tr}${mv}${acts}`}
 if(SEL.t==="ov"){const i=S.over.findIndex(o=>o.id===SEL.id);if(i<0)return"";const o=S.over[i],b=`over.${i}.`;
  const head=`${ROW("Start (s)",NUM(b+"t0",o.t0,'min="0" step="0.1"'))}${ROW("Czas (s)",NUM(b+"dur",o.dur,'min="0.3" step="0.1"'))}`;
  if(o.kind==="graphic"){const T=INFO.templates.find(t=>t.id===o.tpl),AN=[["auto","Wg szablonu"],["fade","Zanik"],["pop","Pop"],["slide_up","Wjazd z dołu"],["slide_left","Wjazd z lewej"],["slide_right","Wjazd z prawej"]];
  return `<h4>${esc(T.name)}</h4>${head}${paramForm(T,b+"p.")}<h4>Położenie (przeciągaj na podglądzie)</h4>${ROW("Skala",RNG(b+"tf.s",.2,3,.01,o.tf?.s??1,'data-plan="0"'))}${ROW("Obrót (°)",RNG(b+"tf.r",-180,180,1,o.tf?.r??0,'data-plan="0"'))}${ROW("Przezroczystość",RNG(b+"op",0,1,.01,o.op??1,'data-plan="0"'))}
  <div class="tb">${ACTB("align","l","Do lewej")}${ACTB("align","c","Środek ↔")}${ACTB("align","r","Do prawej")}${ACTB("align","t","Do góry")}${ACTB("align","m","Środek ↕")}${ACTB("align","b","Do dołu")}${ACTB("tfreset","","Reset")}</div>
  ${ADV("kfadv","Klatki kluczowe (ruch w czasie)",`<p class="mu">Ustaw kursor, przesuń grafikę na podglądzie i dodaj klatkę. Między klatkami ruch jest płynny. Gdy są klatki, przeciąganie zmienia klatkę pod kursorem.</p><div class="tb">${ACTB("kfadd","","+ Klatka w kursorze")}</div>${(o.kf||[]).slice().sort((x,y)=>x.t-y.t).map(k=>`<div class="row"><span class="mono">${k.t.toFixed(2)} s · x ${(+k.x||0).toFixed(2)} y ${(+k.y||0).toFixed(2)} ×${(+k.s||1).toFixed(2)}</span><span class="sw">${ACTB("kfgo",k.t,"Idź")}${ACTB("kfdel",k.t,"×")}</span></div>`).join("")}`)}${ADV("tfadv","Animacja i dokładne wartości",`${ROW("Wejście",SELH(b+"ain",AN,o.ain||"auto",'data-plan="0"'))}${ROW("Wyjście",SELH(b+"aout",AN,o.aout||"auto",'data-plan="0"'))}${ROW("Czas animacji (s)",RNG(b+"ad",.1,1.5,.05,o.ad??.4,'data-plan="0"'))}${ROW("Offset X",RNG(b+"tf.x",-.6,.6,.005,o.tf?.x??0,'data-plan="0"'))}${ROW("Offset Y",RNG(b+"tf.y",-.6,.6,.005,o.tf?.y??0,'data-plan="0"'))}<p class="mu">Alt+strzałki = przesuwanie o piksel (Shift = większy krok).</p>`)}${acts}`}
  const mm=Object.entries(S.media).filter(([k,m])=>m.kind!=="audio");
  return `<h4>B-roll / obraz</h4>${head}${ROW("Plik",SELH(b+"media",mm.map(([k,m])=>[k,m.name]),o.media))}${ROW("Układ",SELH(b+"fit",[["pip","Okienko"],["cover","Pełny ekran"]],o.fit||"pip"))}${o.fit==="cover"?"":ROW("X",RNG(b+"x",0,1,.01,o.x??.5))+ROW("Y",RNG(b+"y",0,1,.01,o.y??.3))+ROW("Szerokość",RNG(b+"w",.1,1,.01,o.w??.5))+ROW("Wysokość",RNG(b+"h",.1,1,.01,o.h??.3))}${ROW("Krycie",RNG(b+"op",0,1,.01,o.op??1))}${ROW("Zapętlaj",CHK(b+"loop",o.loop!==false))}${ROW("Od (s) w pliku",NUM(b+"src_in",o.src_in||0))}${acts}`}
 if(SEL.t==="mu"){const i=SEL.id,m=S.music[i];if(!m)return"";return `<h4>Muzyka: ${esc(S.media[m.media]?.name||"")}</h4>${ROW("Start (s)",NUM(`music.${i}.t0`,m.t0||0))}${ROW("Głośność",RNG(`music.${i}.vol`,0,1,.01,m.vol??.18))}${acts}`}
 return""}
Object.assign(ACT,{split:()=>splitAt(),dup:()=>dupSel(),del:()=>delSel(),
 mvl:i=>{i=+i;if(i>0){snap();[S.seq[i-1],S.seq[i]]=[S.seq[i],S.seq[i-1]];touch();renderRight()}},mvr:i=>{i=+i;if(i<S.seq.length-1){snap();[S.seq[i+1],S.seq[i]]=[S.seq[i],S.seq[i+1]];touch();renderRight()}},
 zoomkf:()=>{const c=selClip(),pc=PLAN.clips.find(x=>S.seq[x.idx]===c);if(!c||!pc)return;snap();(c.zoom=c.zoom||[]).push({t:+Math.max(0,TL-pc.t0).toFixed(2),z:1.2});touch();renderRight()},
 zoomdel:a=>{const[i,k]=a.split("|");snap();S.seq[+i].zoom.splice(+k,1);touch();renderRight()},
 freeze:()=>{const c=selClip(),pc=PLAN.clips.find(x=>S.seq[x.idx]===c);if(!c||!pc)return;const sg=segAt(pc,TL);if(!sg||sg.kind!=="vid")return toast("Ustaw kursor na klipie.");snap();(c.freezes=c.freezes||[]).push({t:+(sg.s0+(TL-sg.t0)*pc.sp).toFixed(3),dur:1});touch();renderRight()},
 frzdel:a=>{const[i,k]=a.split("|");snap();S.seq[+i].freezes.splice(+k,1);touch();renderRight()}});
const reproxy=async()=>{setCanvas();toast("Odświeżam podglądy…",0);try{const r=await J("/api/reproxy/"+S.id,S);await waitJob(r.job);v.dataset.u="";place(TL);toast("Gotowe")}catch(e){toast("Błąd: "+e.message,9000)}};

/* ---------- okna dialogowe ---------- */
let MOD=null,modT=null;
function openModal(n){MOD=n;$("#mb").dataset.built="";$("#mod").classList.add("on");$("#mb").innerHTML='<p class="mu">Ładuję…</p>';$("#mt").textContent={proj:"Projekty",jobs:"Zadania",models:"Modele",brand:"Marka",exp:"Eksport",help:"Instrukcja obsługi"}[n];renderModal();clearInterval(modT);if(n==="models"||n==="jobs")modT=setInterval(renderModal,900)}
function closeModal(){MOD=null;$("#mod").classList.remove("on");clearInterval(modT)}
async function renderModal(){const b=$("#mb");
 if(MOD==="models"){const ms=await J("/api/models");if(MOD!=="models")return;const mb=x=>(x/1048576).toFixed(x>1e8?0:1);
  const btns=m=>`${m.state==="none"||m.state==="error"?ACTB("mdl",m.id+"|download",m.done?"Wznów":"Pobierz","pri"):""}${m.state==="paused"?ACTB("mdl",m.id+"|download","Wznów","pri"):""}${m.state==="downloading"?ACTB("mdl",m.id+"|pause","Pauza"):""}${m.state==="downloading"||m.state==="paused"?ACTB("mdl",m.id+"|cancel","Anuluj"):""}${m.state==="ready"?ACTB("mdl",m.id+"|delete","Usuń"):""}`;
  if(b.dataset.built!=="models"){b.dataset.built="models";const groups=[...new Set(ms.map(m=>m.group))];
   b.innerHTML=`<p class="mu">Folder modeli: ${esc(INFO.models_dir)}. Modele pobierane są z internetu (GitHub, Hugging Face). Można wstrzymać i wznowić.</p>`+groups.map(gr=>`<h4>${gr}</h4>`+ms.filter(m=>m.group===gr).map(m=>`<div class="card" id="mc_${m.id}"><div class="t"><b>${esc(m.name)}</b><span class="mu mono mt"></span></div><div class="mu">${esc(m.note)}<span class="me"></span></div><div class="pbar"><i></i></div><div class="tb mbt" style="margin:8px 0 0"></div></div>`).join("")).join("")}
  for(const m of ms){const c=document.getElementById("mc_"+m.id);if(!c)continue;const total=m.total||m.approx*1048576,pr=m.state==="ready"?1:m.done/total;
   c.querySelector(".mt").textContent=m.state==="ready"?"gotowy":m.state==="downloading"?`${mb(m.done)} / ${mb(total)} MB · ${(m.speed/1048576).toFixed(1)} MB/s · ETA ${m.speed>0?Math.round((total-m.done)/m.speed):"…"} s`:m.state==="paused"?`wstrzymany ${mb(m.done)} MB`:m.state==="error"?"błąd":"~"+m.approx+" MB";
   c.querySelector(".me").textContent=m.err?" · "+m.err:"";const pb=c.querySelector(".pbar");pb.style.display=(m.state!=="none"||m.done)?"block":"none";pb.firstChild.style.width=Math.min(100,pr*100)+"%";
   const key=m.state+(m.done?"1":"0");const bt=c.querySelector(".mbt");if(bt.dataset.k!==key){bt.dataset.k=key;bt.innerHTML=btns(m)}}}
 else if(MOD==="jobs"){JOBS=await J("/api/jobs");if(MOD!=="jobs")return;const key=JOBS.map(j=>j.id+j.state).join();
  const L={queued:"w kolejce",run:"",done:"gotowe",error:"błąd",canceled:"anulowane"};
  if(b.dataset.built!=="jobs"||b.dataset.k!==key){b.dataset.built="jobs";b.dataset.k=key;b.innerHTML=JOBS.length?JOBS.map(j=>`<div class="card" id="jc_${j.id}"><div class="t"><b>${esc(j.title)}</b><span class="mu mono jt"></span></div><div class="pbar" style="display:${j.state==="run"||j.state==="queued"?"block":"none"}"><i></i></div><div class="mu jm"></div>
   <div class="tb" style="margin:8px 0 0">${j.state==="run"||j.state==="queued"?ACTB("jcancel",j.id,"Anuluj"):""}${j.state==="done"&&j.res&&j.res.path?`<div class="mu mono" style="width:100%;word-break:break-all">${esc(j.res.path)}</div>${ACTB("reveal",j.res.path,"Pokaż w folderze","pri")}<a class="btn sm" href="/api/export_file/${encodeURIComponent(j.res.name)}">Pobierz kopię</a>`:""}</div></div>`).join(""):'<p class="mu">Brak zadań.</p>'}
  for(const j of JOBS){const c=document.getElementById("jc_"+j.id);if(!c)continue;c.querySelector(".jt").textContent=j.state==="run"?Math.round(j.p*100)+"%":L[j.state];c.querySelector(".jm").textContent=(j.msg||"")+(j.note?" · "+j.note:"");const pb=c.querySelector(".pbar");if(pb)pb.firstChild.style.width=(j.p*100)+"%"}}
 else if(MOD==="proj"){const[ps,bks]=await Promise.all([J("/api/projects"),J("/api/backups/"+S.id)]);b.dataset.built="";b.innerHTML=`<div class="row"><span>Nowy projekt</span><span class="sw">${`<input type="text" id="npn" placeholder="Nazwa">`}<select id="npc">${INFO.canvas.map(c=>`<option>${c}</option>`).join("")}</select>${ACTB("newp","","Utwórz","pri")}</span></div><h4>Kopie zapasowe bieżącego projektu</h4><p class="mu">Zapisywane automatycznie co ok. 1,5 min pracy (12 ostatnich).</p>${bks.slice(0,6).map(n=>`<div class="row"><span class="mono">${esc(n.replace(/^project_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)\.json$/,"$3.$2.$1 $4:$5:$6"))}</span>${ACTB("bkres",n,"Przywróć")}</div>`).join("")||'<p class="mu">Jeszcze brak.</p>'}<h4>Twoje projekty</h4>${ps.map(p=>`<div class="card"><div class="t"><b>${esc(p.name)}</b><span class="mu">${p.clips} klipów</span></div><div class="tb" style="margin:8px 0 0">${ACTB("openp",p.id,"Otwórz","pri")}${ACTB("dupp",p.id,"Duplikuj")}${ACTB("delp",p.id,"Usuń")}</div></div>`).join("")||'<p class="mu">Brak projektów.</p>'}`}
 else if(MOD==="brand"){b.dataset.built="";renderBrand()}else if(MOD==="exp"){b.dataset.built="";renderExport()}else if(MOD==="help"){b.dataset.built="";b.innerHTML=MANUAL}}
Object.assign(ACT,{mdl:a=>{const[id,ac]=a.split("|");J(`/api/models/${id}/${ac}`,{}).then(renderModal)},jcancel:id=>J(`/api/job/${id}/cancel`,{}),
 newp:async()=>{await newProject($("#npn").value,$("#npc").value);closeModal()},openp:async id=>{await saveNow();await load(id);closeModal()},dupp:async id=>{await saveNow();const r=await J(`/api/project/${id}/duplicate`,{});await load(r.id);closeModal();toast("Utworzono kopię projektu.")},
 bkres:async n=>{if(!confirm("Przywrócić tę wersję? Obecny stan zostanie zapisany jako kolejna kopia (możesz też cofnąć Ctrl+Z)."))return;await saveNow();await J(`/api/backups/${S.id}/${n}`,{});await syncExternal();closeModal()},delp:async id=>{if(!confirm("Usunąć projekt?"))return;await fetch("/api/project/"+id,{method:"DELETE"});if(id===S.id)await newProject();renderModal()}});
const NOTI=new Set();
async function pollJobs(){try{await syncExternal().catch(()=>{});JOBS=await J("/api/jobs");for(const jb of JOBS){if(jb.kind==="render"&&!NOTI.has(jb.id)&&(jb.state==="done"||jb.state==="error")){NOTI.add(jb.id);if(jb.state==="done")toast("Eksport gotowy: "+jb.res.path,15000);else toast("Eksport nie powiódł się: "+jb.msg,20000)}}const n=JOBS.filter(j=>j.state==="run"||j.state==="queued").length;$("#jb").textContent=n;if((TAB==="osoba"||TAB==="look")&&n&&!document.activeElement?.closest("#panel"))$("#mst")&&($("#mst").innerHTML=maskCards())}catch(e){}setTimeout(pollJobs,1200)}

/* ---------- marka ---------- */
let brT=null;function saveBrand(){clearTimeout(brT);brT=setTimeout(()=>J("/api/brand",BRAND),400)}
function svgColors(s){return [...new Set((s.match(/#[0-9a-fA-F]{6}\b/g)||[]).map(x=>x.toLowerCase()))].slice(0,12)}
async function rasterSvg(svg){return new Promise((ok,no)=>{const vb=svg.match(/viewBox="([\d.\s-]+)"/),dim=vb?vb[1].trim().split(/\s+/).map(Number):[0,0,300,150],w=1024,h=Math.round(w*dim[3]/dim[2])||512;
 const im=new Image();im.onload=()=>{const c=document.createElement("canvas");c.width=w;c.height=h;c.getContext("2d").drawImage(im,0,0,w,h);c.toBlob(b=>ok(b),"image/png")};im.onerror=()=>no(new Error("nie udało się wczytać SVG"));
 im.src="data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg.replace(/<svg([^>]*?)>/,(m,a)=>/ width=/.test(a)?m:`<svg${a} width="${w}" height="${h}">`))})}
function renderBrand(){const c=BRAND.colors;$("#mb").innerHTML=`<h4>Paleta marki</h4><p class="mu">Szablony i napisy mogą używać tych kolorów. Zmiana tutaj przekoloruje wszystko, co ich używa.</p>
 ${Object.keys(c).map(k=>`<div class="row"><span>${esc(k)}</span><span class="sw"><input type="color" data-bc="${k}" value="${c[k]}">${["primary","secondary","accent","text","bg"].includes(k)?"":ACTB("bcdel",k,"×")}</span></div>`).join("")}<div class="tb">${ACTB("bcadd","","+ Dodaj kolor")}</div>
 <h4>Logo</h4><p class="mu">Wgraj dowolną liczbę projektów logo (SVG, PNG, JPG, WebP). Dla SVG możesz zmieniać kolory, dla pozostałych ustawić jednolity kolor.</p><div class="tb"><button class="btn sm pri" id="lgadd">Dodaj logo…</button></div><input type="file" id="lgf" accept=".svg,.png,.jpg,.jpeg,.webp" multiple hidden>
 ${BRAND.logos.map((l,i)=>`<div class="card"><div class="t"><span class="sw"><img class="logo" src="/api/brand/file/${l.file}?t=${l._t||0}"><input type="text" data-lb="${i}" value="${esc(l.label)}"></span>${ACTB("lgdel",i,"Usuń")}</div>
  ${ROW("Jednolity kolor",`<span class="sw"><input type="checkbox" data-lt="${i}" ${l.tint?"checked":""}><input type="color" data-ltc="${i}" value="${l.tint||"#ffffff"}"></span>`)}
  ${l.svg?`<div class="mu">Kolory SVG:</div><div class="sw" style="flex-wrap:wrap;margin-top:6px">${svgColors(l.svg).map(cc=>`<input type="color" data-sc="${i}|${cc}" value="${cc}">`).join("")}</div>`:""}</div>`).join("")}
 <h4>Fonty</h4><p class="mu">${INFO.fonts.map(esc).join(", ")}</p><div class="tb"><button class="btn sm" id="fnadd">Dodaj font (.ttf/.otf)…</button></div><input type="file" id="fnf" accept=".ttf,.otf" hidden>`}
Object.assign(ACT,{bcdel:k=>{delete BRAND.colors[k];saveBrand();renderBrand()},bcadd:()=>{const n=prompt("Nazwa koloru (np. niebieski)");if(n){BRAND.colors[n.trim()]="#ffffff";saveBrand();renderBrand()}},lgdel:async i=>{BRAND.logos.splice(+i,1);saveBrand();renderBrand()}});
document.addEventListener("click",e=>{if(e.target.id==="lgadd")$("#lgf").click();if(e.target.id==="fnadd")$("#fnf").click()});
document.addEventListener("change",async e=>{const el=e.target;
 if(el.dataset?.bc){BRAND.colors[el.dataset.bc]=el.value;saveBrand();touch(false,true);renderPanel()}
 if(el.dataset?.lb!=null){BRAND.logos[+el.dataset.lb].label=el.value;saveBrand()}
 if(el.dataset?.lt!=null||el.dataset?.ltc!=null){const i=+(el.dataset.lt??el.dataset.ltc),l=BRAND.logos[i],on=document.querySelector(`[data-lt="${i}"]`).checked;l.tint=on?document.querySelector(`[data-ltc="${i}"]`).value:"";saveBrand();touch(false,true)}
 if(el.dataset?.sc){const[i,from]=el.dataset.sc.split("|"),l=BRAND.logos[+i];l.svg=l.svg.split(from).join(el.value);try{const b=await rasterSvg(l.svg);await upload("/api/brand/logo/"+l.id,b);BRAND=await J("/api/brand");BRAND.logos[+i]._t=Date.now();saveBrand();renderBrand();touch(false,true)}catch(err){toast("SVG: "+err.message,8000)}}
 if(el.id==="lgf"){for(const f of el.files){try{if(/svg/i.test(f.type)||/\.svg$/i.test(f.name)){const svg=await f.text(),b=await rasterSvg(svg);BRAND=await upload("/api/brand/logo",b,{svg,label:f.name.replace(/\.svg$/i,"")})}else BRAND=await upload("/api/brand/logo",f,{label:f.name.replace(/\.[^.]+$/,"")})}catch(err){toast("Logo: "+err.message,8000)}}el.value="";renderBrand()}
 if(el.id==="fnf"&&el.files[0]){await upload("/api/brand/font",el.files[0]);INFO=await J("/api/info");el.value="";renderBrand()}});

/* ---------- eksport ---------- */
const EXS={sel:new Set(["reels"]),a:"",b:""};
function renderExport(){$("#mb").innerHTML=`<h4>Formaty eksportu</h4>${INFO.exports.map(x=>ROW(esc(x.name),`<input type="checkbox" data-ex="${x.id}" ${EXS.sel.has(x.id)?"checked":""}>`)).join("")}
 ${EXS.sel.has("custom")?(()=>{const cu=(S.export||{}).custom||{};return `<h4>Własny format</h4>${ROW("Szerokość",NUM("export.custom.w",cu.w||1080))}${ROW("Wysokość",NUM("export.custom.h",cu.h||1920))}${ROW("Klatki/s",SELH("export.custom.fps",[24,25,30,50,60],cu.fps||30,'data-t="n"'))}${ROW("Jakość CRF (niżej = lepiej)",RNG("export.custom.crf",12,32,1,cu.crf||18))}${ROW("Kodek",SELH("export.custom.codec",[["h264","H.264"],["h265","H.265"],["prores","ProRes 422 (.mov)"]],cu.codec||"h264"))}`})():""}
 <h4>Zakres (opcjonalnie)</h4>${ROW("Od (s)",`<input type="number" step="0.1" id="exa" value="${EXS.a}" placeholder="0">`)}${ROW("Do (s)",`<input type="number" step="0.1" id="exb" value="${EXS.b}" placeholder="${PLAN.total.toFixed(1)}">`)}<div class="tb">${ACTB("exin","","Ustaw „od” z kursora")}${ACTB("exout","","Ustaw „do” z kursora")}</div>
 <div class="tb" style="margin-top:12px">${ACTB("exgo","","Eksportuj MP4","pri")}${ACTB("exprev","","Podgląd 540p")}</div>
 <h4>Dodatki</h4><div class="tb">${ACTB("exsrt","srt","Napisy SRT")}${ACTB("exsrt","vtt","Napisy VTT")}${ACTB("excover","","Okładka PNG z kursora")}</div><p class="mu">Pliki zapisują się w folderze: <span class="mono">${esc(INFO.export_dir)}</span> (po zakończeniu pokażę je w Zadaniach).</p><p class="mu">Czas eksportu zależy od długości, rozdzielczości i policzonej maski. Postęp zobaczysz w Zadaniach.</p>`}
document.addEventListener("change",e=>{const el=e.target;if(el.dataset?.ex){el.checked?EXS.sel.add(el.dataset.ex):EXS.sel.delete(el.dataset.ex);if(el.dataset.ex==="custom")renderExport()}if(el.id==="exa")EXS.a=el.value;if(el.id==="exb")EXS.b=el.value});
const exRange=()=>EXS.a!==""||EXS.b!==""?[+(EXS.a||0),+(EXS.b||PLAN.total)]:null;
Object.assign(ACT,{exin:()=>{EXS.a=TL.toFixed(1);renderExport()},exout:()=>{EXS.b=TL.toFixed(1);renderExport()},
 exgo:async()=>{if(!EXS.sel.size)return toast("Wybierz format.");await saveNow();const r=await J("/api/render/"+S.id,{project:S,presets:[...EXS.sel],range:exRange()});toast("Eksport w kolejce. Gotowe pliki zapiszą się w: "+INFO.export_dir,9000);openModal("jobs")},
 exprev:async()=>{await saveNow();await J("/api/render/"+S.id,{project:S,preview:true,presets:["reels"],range:exRange()});openModal("jobs")},
 exsrt:async f=>{const r=await J(`/api/save_text/${S.id}?fmt=${f}`,S);toast("Zapisano: "+r.path,9000)},reveal:p=>J("/api/reveal",{path:p}),
 excover:async()=>{const r=await J(`/api/cover/${S.id}?save=1`,{project:S,t:TL});toast("Zapisano okładkę: "+r.path,9000)}});

/* ---------- instrukcja ---------- */
const MANUAL=`<div class="man"><div class="tb"><button class="btn pri" data-act="tour">Uruchom przewodnik krok po kroku</button></div>
<h5>Szybki start</h5><ol><li><b>Modele</b> (góra): pobierz Whisper „small” (transkrypcja) i U²-Net albo Robust Video Matting (wycinanie osoby). Są paski postępu, pauza i wznawianie.</li>
<li><b>Importuj</b> nagranie (lub upuść plik w zakładce Media). Pierwszy klip trafia na oś sam.</li><li><b>Kolor</b> → wybierz preset looku. Jeśli zmieniasz tło, rozwiń „Wycinanie osoby” i policz maskę (raz).</li><li><b>Napisy</b> → „Transkrybuj”, popraw słowa, zaznacz słowa-klucze.</li><li><b>Grafiki</b> → dodaj pop-upy, CTA, tierlistę, plansze.</li><li><b>Eksport</b> → wybierz format(y) i zakres.</li></ol>
<h5>Podgląd</h5><p>Tryb <b>Na żywo</b> (domyślny) odtwarza lekkie proxy i od razu rysuje napisy, słowa-klucze, grafiki, plansze, b-roll, transformację, klatki kluczowe, przejścia z czerni i przybliżoną korektę kolorów. Nie trzeba na nic czekać. Tło i efekty wymagające maski osoby widać dopiero w trybie <b>Render</b>: to dokładny render całego filmu w 360p/540p. Działa w tle, więc możesz dalej edytować; po zmianie podgląd wraca do trybu na żywo. Pod ⚙ są: jakość renderu, renderowanie po każdej zmianie, maska osoby, linie i przyciąganie edytora grafik.</p>
<h5>Edycja grafik na klatce</h5><p>Zaznacz nakładkę graficzną na osi: podgląd pokaże pojedynczą klatkę z uchwytami. Przeciągnij, aby przesunąć; rogi skalują, kółko u góry obraca. „linie” pokazuje środek, trzecie i marginesy, „przyciągaj” dociąga do nich. Przyciski „Do lewej / Środek / Do prawej…” wyrównują do marginesów. Zmiany widać od razu na klatce. Każdy szablon ma skalę, obrót, przezroczystość, animację wejścia/wyjścia i font.</p><h5>Menu i motyw</h5><p>Na górze są tylko Importuj i Eksport. Projekty, Zadania, Modele, Marka, Pomoc i motyw są w menu <b>☰</b>. Gdy coś liczy się w tle, obok pojawia się licznik zadań ⟳. Rzadziej używane ustawienia w panelach są w zwijanych sekcjach.</p><h5>Transkrypt</h5><ul><li><b>Klik</b> w słowo = skok do niego. <b>E</b> (albo dwuklik) = okienko do poprawienia słowa (Enter zapisuje, Esc anuluje).</li><li><b>K</b> = słowo-klucz (wielki napis, domyślnie za głową). <b>X</b> = wytnij słowo z filmu. <b>Del</b> = usuń słowo z transkryptu. <b>Shift+klik</b> = zakres; „Scal” łączy słowa.</li>
<li>„yyy/eee” zaznacza wypełniacze do wycięcia, „Powtórki” wykrywa wcześniejsze podejścia do tego samego zdania (heurystyka), „Auto ★” proponuje słowa-klucze. Wszystko cofniesz Ctrl+Z.</li><li>Słownik poprawek (Napisy) zamienia stałe pomyłki Whispera, np. „na stuwe” → „na 100”.</li></ul>
<h5>Osoba i tło</h5><p>Silniki: U²-Net (dokładny, wolniejszy), Robust Video Matting (stabilny i szybki), GrabCut (bez modelu, słaby). „Krawędź” zwęża lub poszerza maskę, „Miękkość” rozmywa brzeg. Pędzel poprawek: włącz, maluj po podglądzie (dodaj/usuń osobę). Tło „Zostaw” wycina osobę tylko pod napisy za głową.</p>
<h5>Napisy i słowa-klucze</h5><p>Styl, kolory, font, animacja, wysokość, strefy bezpieczne (omijają interfejs Reels/TikTok), „Omijaj twarz” (wymaga maski), limit znaków na sekundę. Słowa-klucze mogą być za osobą, przed osobą albo na szklanej karcie.</p>
<h5>Oś czasu</h5><ul><li>Kliknij klip, aby go zaznaczyć; uchwyty na brzegach przycinają. Przeciągnij klip, aby zmienić kolejność. <b>S</b> dzieli klip w miejscu kursora, <b>D</b> duplikuje, <b>Del</b> usuwa.</li><li>Znaczek między klipami = przejście (kliknij, aby zmienić typ i czas). Nakładki (V2) przeciągasz i rozciągasz; przyciągają się do kursora i krawędzi klipów.</li><li>Ctrl+kółko albo −/+ = zoom osi. Klik na linijce = przewijanie. Strzałki ←/→ = klatka (Shift = 1 s), ↑/↓ = poprzednie/następne cięcie.</li>
<li><b>Ścieżki</b>: V1 to główne wideo, nad nim V2, V3… z nakładkami (grafiki, b-roll). Wyższa ścieżka przykrywa niższą; przeciągnij nakładkę w górę lub w dół, aby zmienić ścieżkę. Na górze zawsze jest pusta ścieżka. A1 to głos, A2 muzyka.</li>
<li><b>Cięcia J/L</b>: we Właściwościach klipu („Przycięcie i cięcia J/L”) dźwięk może zacząć się przed obrazem (J) albo trwać pod następnym klipem (L). Niebieski pasek na A1 pokazuje przesunięcie.</li>
<li><b>Klatki kluczowe</b>: przycisk ◆ obok suwaka dodaje klatkę w miejscu kursora (transformacja, kolor i głośność klipu, położenie i krycie b-rollu, głośność muzyki). Gdy parametr ma klatki, suwak zmienia klatkę pod kursorem. Żółte romby na osi pokazują klatki zaznaczonego elementu.</li></ul>
<h5>Grafiki i marka</h5><p>Szablony: pop-up, lower third, CTA z logo, statystyka, wykresy, tierlista (z zamianą elementu na tekst, np. powe.edu.pl), kroki, plansze tytułowa i końcowa, licznik, wskaźniki, naklejka. Menu <b>Marka</b>: paleta kolorów (zmiana przekolorowuje szablony używające „kolorów marki”), logo SVG/PNG/JPG (SVG z edycją kolorów), własne fonty.</p>
<h5>Dźwięk i eksport</h5><p>Odszumianie lekkie jest domyślne (bez metalicznego brzmienia). Normalizacja −14 LUFS, ducking muzyki pod głos, whoosh/pop przy przejściach i grafikach. Eksport: kilka formatów naraz, zakres od–do, napisy SRT/VTT, okładka PNG z klatki pod kursorem. Postęp zadań w oknie <b>Zadania</b>.</p>
<h5>Claude Code (opcjonalnie)</h5><p>Zakładka <b>Claude</b> (prawy panel) wysyła polecenie do Claude Code zainstalowanego na komputerze. Claude widzi projekt, transkrypt i klatki podglądu, a zmiany pojawiają się od razu w oknie (każdą cofniesz <kbd>Ctrl+Z</kbd>). Możesz też podłączyć FancyEdit do własnego terminala poleceniem z tej zakładki (serwer MCP działa, dopóki program jest otwarty). Zużycie liczy się w Twoim planie Claude.</p><h5>Kopie zapasowe</h5><p>Projekt zapisuje się atomowo, a co ok. 1,5 minuty powstaje kopia. Przywrócisz ją w <b>☰ → Projekty</b>. Tam też duplikujesz projekt.</p>
<h5>Skróty</h5><p><kbd>Spacja</kbd> odtwarzanie · <kbd>S</kbd> podziel · <kbd>D</kbd> duplikuj · <kbd>Del</kbd> usuń · <kbd>K</kbd> klucz · <kbd>X</kbd> wytnij · <kbd>E</kbd> edytuj słowo · <kbd>Ctrl+Z</kbd> / <kbd>Ctrl+Shift+Z</kbd> cofnij/ponów · <kbd>←</kbd><kbd>→</kbd> klatka · <kbd>↑</kbd><kbd>↓</kbd> poprzednie/następne cięcie · <kbd>M</kbd> marker · <kbd>I</kbd> / <kbd>O</kbd> początek/koniec zakresu eksportu</p><h5>Funkcje „jak w Resolve”</h5><p>Korekta kolorów ma koła barw (lift/gamma/gain z kolorem cieni i świateł), cienie/światła, obrót barw i <b>skopy</b> (histogram RGB, waveform) w zakładce Kolor. Każdy klip ma własną korektę (kopiuj/wklej), transformację (pozycja, skala, obrót, odbicie), pojawianie się z czerni i znikanie, stabilizację. Grafiki mają klatki kluczowe, b-roll krycie, muzyka przycięcie i własne wejście/wyjście, głos korektor. Eksport: ProRes 422, własny format (rozdzielczość, kl./s, jakość, kodek) i sam dźwięk MP3/WAV.</p>
<h5>Auto-reframe i rytm</h5><p><b>Media → Zrób pion 9:16</b> wykrywa twarz w klipach i ustawia kadr, który płynnie za nią podąża (jak operator, bez drgań), a potem zmienia format projektu. W klipie możesz wybrać „Śledzenie twarzy” ręcznie. <b>Dźwięk → Rytm muzyki</b> wykrywa tempo, dodaje markery co takt albo przesuwa cięcia na najbliższy beat (maks. 0,3 s).</p>
<h5>Szybszy eksport</h5><p>Dłuższe filmy renderują się równolegle w kilku procesach (fragmenty sklejane bez utraty jakości), a wideo koduje karta graficzna (NVIDIA NVENC, Intel QSV, AMD AMF), jeśli jest. Gdy koder GPU zawiedzie, program sam przełącza się na CPU. Wyłączysz to w oknie Eksport.</p>
<h5>Problemy</h5><ul><li>Log: <code>%USERPROFILE%\FancyEditStudio\log.txt</code>. Brak ffmpeg → użyj wersji .exe (ma go w środku). Brak okna → zainstaluj Microsoft Edge WebView2 (aplikacja otworzy się też w przeglądarce).</li><li>Transkrypcja nie startuje → pobierz model w menu Modele. Wycinanie wolne → policz maskę raz, wybierz RVM albo niższą jakość maski.</li></ul></div>`;

/* ---------- przewodnik przy pierwszym uruchomieniu ---------- */
const TOUR=[
 {t:"Witaj w FancyEdit 3.1",p:"Krótki przewodnik pokaże, od czego zacząć. Zajmie około minuty. Możesz go pominąć i wrócić do niego przyciskiem Pomoc."},
 {s:"#bmore",t:"1. Modele (menu ☰)",p:"Zacznij tutaj: ☰ → Modele. Pobierz Whisper (transkrypcja) i model wycinania osoby. Pobieranie ma pasek postępu, pauzę i wznawianie. W tym menu są też Marka, Projekty, Pomoc i przełącznik jasny/ciemny motyw."},
 {s:"#bimp",t:"2. Importuj",p:"Dodaj nagranie, zdjęcia albo muzykę. Pierwszy film trafia od razu na oś czasu."},
 {s:"#tabs",t:"3. Zakładki pracy",p:"Media, Napisy, Grafiki (szablony), Kolor (look, tło, wycinanie osoby) i Dźwięk. Idź po kolei od lewej do prawej."},
 {tab:"look",s:"#panel",t:"Kolor",p:"Presety looku, tło (kolor, gradient, obraz, wideo, rozmycie), korekta kolorów, skopy i LUT. Na dole „Wycinanie osoby”: maskę liczysz raz, potem tło i napisy za głową są szybkie."},
 {tab:"napisy",s:"#panel",t:"Napisy",p:"Styl i kolory napisów, słowa-klucze za głową, transkrypcja, słownik poprawek."},
 {tab:"grafiki",s:"#panel",t:"Grafiki",p:"Pop-upy, CTA z logo, tierlista, wykresy i plansze. „Reel matura” składa gotowy układ jednym kliknięciem."},
 {s:"#vw",t:"Edycja grafik na klatce",p:"Zaznacz grafikę na osi: na podglądzie pojawią się uchwyty. Przeciągaj, skaluj, obracaj. Linie pomocnicze przyciągają do środka, trzecich i marginesów."},
 {s:".ctl",t:"Podgląd",p:"„Na żywo” pokazuje zmiany od razu (grafiki, napisy, ruch, kolor w przybliżeniu). „Render” liczy w tle dokładną wersję z maską i tłem. Ustawienia są pod ⚙."},
 {s:"#rbody",t:"Transkrypt",p:"Kliknij słowo, potem naciśnij E, żeby je poprawić w okienku. K = słowo-klucz, X = wytnij, Del = usuń."},
 {s:"#rtabs",t:"Claude (opcjonalnie)",p:"Zakładka Claude pozwala montować poleceniami, np. „wytnij yyy i dodaj CTA na końcu”. Wymaga zainstalowanego Claude Code. Bez niego edytor działa normalnie."},
 {s:"#tl",t:"Oś czasu",p:"V1 to wideo, wyżej ścieżki nakładek (przeciągnij nakładkę w górę/dół). S dzieli klip, D duplikuje, uchwyty przycinają. Znaczek między klipami zmienia przejście. Ctrl+kółko = zoom."},
 {s:"[data-m=exp]",t:"Eksport",p:"Wybierz kilka formatów naraz, zakres, SRT/VTT i okładkę. Postęp zobaczysz w oknie Zadania."},
 {s:"#bmore",t:"Gotowe",p:"Pełna instrukcja i ten przewodnik są w menu ☰ → Pomoc i instrukcja."}];
let TI=0;
function tourShow(i){TI=clamp(i,0,TOUR.length-1);const st=TOUR[TI];if(st.tab&&TAB!==st.tab){TAB=st.tab;renderTabs();renderPanel()}
 const el=st.s?document.querySelector(st.s):null,sh=$("#tshade"),card=$("#tcard");$("#tt").textContent=st.t;$("#tp").textContent=st.p;$("#tn").textContent=(TI+1)+"/"+TOUR.length;
 $("#tprev").style.visibility=TI?"visible":"hidden";$("#tnext").textContent=TI===TOUR.length-1?"Zakończ":"Dalej";$("#tnoshow").style.display=TI===TOUR.length-1?"flex":"none";
 if(el){const r=el.getBoundingClientRect();Object.assign(sh.style,{left:r.left-4+"px",top:r.top-4+"px",width:r.width+8+"px",height:r.height+8+"px",display:"block"});
  let x=r.right+16,y=r.top;if(x+350>innerWidth)x=Math.max(12,r.left-356);if(x<0||x+350>innerWidth){x=clamp(r.left,12,innerWidth-352);y=r.bottom+16}if(y+230>innerHeight)y=Math.max(12,innerHeight-250);card.style.left=x+"px";card.style.top=y+"px"}
 else{Object.assign(sh.style,{left:"50%",top:"50%",width:"0px",height:"0px"});card.style.left=(innerWidth/2-170)+"px";card.style.top=(innerHeight/2-120)+"px"}}
function startTour(){closeModal();$("#tour").hidden=false;$("#tnc").checked=true;tourShow(0)}
function endTour(){$("#tour").hidden=true;if($("#tnc").checked)localStorage.setItem("fe_tour_v3","1")}
function startTourIfFirst(){if(!localStorage.getItem("fe_tour_v3")&&$("#tour").hidden)setTimeout(startTour,700)}
$("#tnext").onclick=()=>TI===TOUR.length-1?endTour():tourShow(TI+1);$("#tprev").onclick=()=>tourShow(TI-1);$("#tskip").onclick=endTour;
addEventListener("keydown",e=>{if(!$("#tour").hidden){if(e.key==="Escape")endTour();else if(e.key==="ArrowRight"||e.key==="Enter")$("#tnext").click();else if(e.key==="ArrowLeft")tourShow(TI-1);e.stopPropagation()}},true);
Object.assign(ACT,{tour:()=>startTour()});

/* ---------- motyw i menu ---------- */
Object.assign(ACT,{theme:()=>{const t=document.documentElement.dataset.theme==="light"?"dark":"light";document.documentElement.dataset.theme=t;localStorage.setItem("fe_theme",t);drawTL()}});
$("#bmore").onclick=e=>{e.stopPropagation();$("#mmenu").hidden=!$("#mmenu").hidden};
document.addEventListener("click",e=>{if(e.target.closest("#mmenu button"))setTimeout(()=>$("#mmenu").hidden=true,0);else if(e.target.id!=="bmore")$("#mmenu").hidden=true});

/* ---------- edytor klatki dla grafik: uchwyty, linie pomocnicze, przyciaganie ---------- */
const FE={on:false,bbox:null,busy:false,dirty:false,drag:null};
const GX=[.5,1/3,2/3,.06,.94],GY=[.5,1/3,2/3,.06,.94];
$("#gd").innerHTML=GX.map(g=>`<i class="v" data-g="v${g}" style="left:${g*100}%"></i>`).join("")+GY.map(g=>`<i class="hz" data-g="h${g}" style="top:${g*100}%"></i>`).join("");
const curOv=()=>SEL&&SEL.t==="ov"&&S?S.over.find(o=>o.id===SEL.id):null;
function feActive(){const o=curOv();return !!(o&&o.kind==="graphic"&&!playing)}
function feHide(){FE.on=false;$("#gz").hidden=true;$("#gd").hidden=true}
function feSync(){if(!S||!PLAN)return;if(!feActive()){if(FE.on){feHide();if(FM==="te")clearFx()}return}
 const o=curOv(),lo=o.t0+Math.min(.5,o.dur*.4);if(TL<lo||TL>=o.t0+o.dur-.05){seek(o.t0+Math.min(o.dur*.6,Math.max(.5,o.dur-.15)));return}FE.on=true;feRender()}
function feTouch(){if(FE.on)feRender()}
function gzPlace(){const gz=$("#gz"),bb=FE.bbox;$("#gd").hidden=!(FE.on&&$("#gzg").checked);if(!FE.on||!bb){gz.hidden=true;return}gz.hidden=false;const vw=$("#vw"),W=vw.clientWidth,H=vw.clientHeight,b=gz.querySelector(".gb");
 Object.assign(b.style,{left:bb[0]*W+"px",top:bb[1]*H+"px",width:(bb[2]-bb[0])*W+"px",height:(bb[3]-bb[1])*H+"px"});
 const pos={tl:[bb[0],bb[1]],tr:[bb[2],bb[1]],bl:[bb[0],bb[3]],br:[bb[2],bb[3]],rot:[(bb[0]+bb[2])/2,Math.max(.02,bb[1]-.035)]};for(const k in pos){const hd=gz.querySelector(".h."+k);hd.style.left=pos[k][0]*W+"px";hd.style.top=pos[k][1]*H+"px"}}
$("#gzg").onchange=gzPlace;
async function feRender(){if(FE.busy){FE.dirty=true;return}FE.busy=true;
 try{do{FE.dirty=false;const o=curOv();if(!o||!FE.on)break;const r=await fetch("/api/tplframe/"+S.id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({project:S,t:TL,ov:o.id,w:640})});if(!r.ok)break;
   const bb=r.headers.get("X-Bbox"),fi=$("#fi");FE.bbox=bb?JSON.parse(bb):null;fi.src=URL.createObjectURL(await r.blob());fi.hidden=false;FM="te";btns();if(!FE.drag)gzPlace()}while(FE.dirty)}finally{FE.busy=false}}
function snapMove(bb,dx,dy){$$("#gd i").forEach(i=>i.classList.remove("on"));if(!$("#gzs").checked)return[dx,dy];const vw=$("#vw"),tx=7/vw.clientWidth,ty=7/vw.clientHeight;
 const xs=[bb[0]+dx,(bb[0]+bb[2])/2+dx,bb[2]+dx],ys=[bb[1]+dy,(bb[1]+bb[3])/2+dy,bb[3]+dy];let bx=null,by=null;
 for(const x of xs)for(const g of GX){const d=g-x;if(Math.abs(d)<tx&&(!bx||Math.abs(d)<Math.abs(bx.d)))bx={d,g}}
 for(const y of ys)for(const g of GY){const d=g-y;if(Math.abs(d)<ty&&(!by||Math.abs(d)<Math.abs(by.d)))by={d,g}}
 if(bx){dx+=bx.d;document.querySelector(`#gd i[data-g="v${bx.g}"]`)?.classList.add("on")}if(by){dy+=by.d;document.querySelector(`#gd i[data-g="h${by.g}"]`)?.classList.add("on")}return[dx,dy]}
$("#gz").addEventListener("pointerdown",e=>{const o=curOv();if(!o||!FE.bbox)return;const hd=e.target.dataset.h||(e.target.classList.contains("gb")?"move":null);if(!hd)return;e.preventDefault();snap();
 o.tf=o.tf||{x:0,y:0,s:1,r:0};FE.drag={hd,x0:e.clientX,y0:e.clientY,tf:{x:o.tf.x||0,y:o.tf.y||0,s:o.tf.s??1,r:o.tf.r||0},bb:[...FE.bbox],vw:$("#vw").getBoundingClientRect()};try{e.target.setPointerCapture(e.pointerId)}catch(_){}});
addEventListener("pointermove",e=>{const d=FE.drag;if(!d)return;const o=curOv();if(!o)return;const W=d.vw.width,H=d.vw.height,dxn=(e.clientX-d.x0)/W,dyn=(e.clientY-d.y0)/H,tf=o.tf,cx=(d.bb[0]+d.bb[2])/2*W,cy=(d.bb[1]+d.bb[3])/2*H;
 if(d.hd==="move"){const[sx,sy]=snapMove(d.bb,dxn,dyn);tf.x=+(d.tf.x+sx).toFixed(4);tf.y=+(d.tf.y+sy).toFixed(4);FE.bbox=[d.bb[0]+sx,d.bb[1]+sy,d.bb[2]+sx,d.bb[3]+sy]}
 else if(d.hd==="rot"){const a0=Math.atan2(d.y0-d.vw.top-cy,d.x0-d.vw.left-cx),a1=Math.atan2(e.clientY-d.vw.top-cy,e.clientX-d.vw.left-cx);let r=d.tf.r+(a1-a0)*180/Math.PI;if($("#gzs").checked)for(const t of[-180,-135,-90,-45,0,45,90,135,180])if(Math.abs(r-t)<4)r=t;tf.r=+r.toFixed(1)}
 else{const d0=Math.hypot(d.x0-d.vw.left-cx,d.y0-d.vw.top-cy)||1,d1=Math.hypot(e.clientX-d.vw.left-cx,e.clientY-d.vw.top-cy),ns=clamp(d.tf.s*d1/d0,.1,6),k=ns/d.tf.s;tf.s=+ns.toFixed(3);
  const hw=(d.bb[2]-d.bb[0])*k/2,hh=(d.bb[3]-d.bb[1])*k/2,mx=(d.bb[0]+d.bb[2])/2,my=(d.bb[1]+d.bb[3])/2;FE.bbox=[mx-hw,my-hh,mx+hw,my+hh]}
 gzPlace();feRender()});
addEventListener("pointerup",()=>{if(FE.drag){FE.drag=null;$$("#gd i").forEach(i=>i.classList.remove("on"));touch(false,false);renderRight()}});
Object.assign(ACT,{align:async a=>{const o=curOv();if(!o||!FE.bbox)return;snap();o.tf=o.tf||{x:0,y:0,s:1,r:0};const bb=FE.bbox,M=.06;let dx=0,dy=0;
  if(a==="l")dx=M-bb[0];if(a==="r")dx=1-M-bb[2];if(a==="c")dx=.5-(bb[0]+bb[2])/2;if(a==="t")dy=M-bb[1];if(a==="b")dy=1-M-bb[3];if(a==="m")dy=.5-(bb[1]+bb[3])/2;
  o.tf.x=+((o.tf.x||0)+dx).toFixed(4);o.tf.y=+((o.tf.y||0)+dy).toFixed(4);touch(false,false);await feRender();renderRight()},
 tfreset:()=>{const o=curOv();if(!o)return;snap();delete o.tf;delete o.op;delete o.ain;delete o.aout;touch(false,false);feRender();renderRight()}});
addEventListener("keydown",e=>{if(!FE.on||!e.altKey||!/^Arrow/.test(e.key)||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return;const o=curOv();if(!o)return;e.preventDefault();e.stopPropagation();
 const st=(e.shiftKey?.01:.002);o.tf=o.tf||{x:0,y:0,s:1,r:0};if(e.key==="ArrowLeft")o.tf.x=+((o.tf.x||0)-st).toFixed(4);if(e.key==="ArrowRight")o.tf.x=+((o.tf.x||0)+st).toFixed(4);if(e.key==="ArrowUp")o.tf.y=+((o.tf.y||0)-st).toFixed(4);if(e.key==="ArrowDown")o.tf.y=+((o.tf.y||0)+st).toFixed(4);touch(false,false)},true);

/* ---------- Claude Code (opcjonalny asystent) ---------- */
const AI={st:null,log:[],running:false,job:null,model:localStorage.getItem("fe_ai_model")||"",seen:-1,t:null};
const AIQ=[["Wytnij „yyy”, powtórki i przejęzyczenia","Przeczytaj transkrypt. Zaznacz do wycięcia wypełniacze (yyy, eee), nieudane podejścia i przejęzyczenia. Opisz, co wyciąłeś."],
 ["Zaznacz słowa-klucze","Wybierz 4–8 najważniejszych słów-kluczy w transkrypcie (rzadko, max 1 na 2–3 s) i zaznacz je."],
 ["Popraw błędy transkrypcji","Popraw oczywiste błędy rozpoznawania mowy w transkrypcie (nazwy własne, liczby, interpunkcja). Nie zmieniaj sensu."],
 ["Dodaj grafiki do treści","Na podstawie transkryptu dodaj 3–5 pasujących grafik (pop-up, statystyka, lista, porównanie) w odpowiednich momentach. Sprawdź je render_frame."],
 ["Plansza i CTA","Dodaj planszę tytułową z chwytliwym tytułem na początku i CTA „Obserwuj po więcej” w ostatnich 3 sekundach."]];
function rAI(){return `<div id="aipanel" style="display:flex;flex-direction:column;gap:8px;min-height:0;flex:1"><div id="aist" class="mu"></div><div id="chat"></div>
 <div class="tb" style="margin:0">${AIQ.map((q,i)=>`<button class="btn sm" data-act="aiq" data-arg="${i}" title="${esc(q[1])}">${esc(q[0])}</button>`).join("")}</div>
 <textarea id="aiq" placeholder="Napisz, co zmienić… (Ctrl+Enter wysyła)" style="min-height:70px"></textarea>
 <div class="tb" style="margin:0;align-items:center"><button class="btn pri" id="aisend">Wyślij</button><button class="btn sm" id="aistop" hidden>Zatrzymaj</button><span style="flex:1"></span>
  <select id="aimodel" title="Model">${[["","model domyślny"],["opus","Opus"],["sonnet","Sonnet"],["haiku","Haiku"]].map(([a,b])=>`<option value="${a}" ${a===AI.model?"selected":""}>${b}</option>`).join("")}</select><button class="btn sm" id="aireset" title="Zacznij nową rozmowę">Nowa</button></div>
 ${ADV("aimcp","Podłącz własny terminal Claude Code",`<p class="mu">Gdy FancyEdit jest otwarty, działa serwer MCP. W terminalu wpisz raz:</p><div class="mono" id="aicmd" style="word-break:break-all;background:var(--bg);border:1px solid var(--ln);padding:6px;font-size:11px"></div><div class="tb" style="margin-top:6px">${ACTB("aicopy","","Kopiuj polecenie")}</div><p class="mu">Potem w Claude Code: „otwórz w FancyEdit mój ostatni projekt i wytnij yyy”. Okno edytora odświeży się samo.</p>`)}</div>`}
async function aiStatus(){if(!AI.st)AI.st=await J("/api/claude/status").catch(()=>null);const st=AI.st,e=$("#aist");if(!e||!st)return;
 e.innerHTML=st.cli?`Claude Code: <span class="mono">${esc(st.version||"zainstalowany")}</span>. Polecenia wykonuje na tym projekcie, a zmiany widać od razu (Ctrl+Z cofa).`:`<b style="color:var(--tx)">Nie znaleziono Claude Code.</b> Ta zakładka jest opcjonalna, edytor działa bez niej. Aby jej używać, zainstaluj Claude Code (claude.com/claude-code), zaloguj się w terminalu poleceniem <span class="mono">claude</span> i uruchom FancyEdit ponownie.`;
 $("#aicmd")&&($("#aicmd").textContent=st.add_cmd);$("#aisend").disabled=!st.cli}
async function aiLoad(){if(!S)return;const c=await J("/api/claude/chat/"+S.id).catch(()=>null);if(!c)return;AI.log=c.log||[];AI.running=!!c.running&&!!AI.job;aiDraw()}
function aiDraw(){const ch=$("#chat");if(!ch)return;const key=S.id+":"+AI.log.length+(AI.running?"r":"");if(AI.seen===key)return;AI.seen=key;
 const L={user:"Ty",assistant:"Claude",tool:"⚙",error:"!"};
 ch.innerHTML=AI.log.length?AI.log.map(m=>`<div class="msg ${m.role}"><b>${L[m.role]||""}</b><span>${esc(m.text)}</span></div>`).join("")+(AI.running?'<div class="msg tool"><b>…</b><span>Claude pracuje</span></div>':""):'<p class="mu">Opisz zmianę słowami, np. „wytnij wszystkie yyy, zaznacz 5 słów-kluczy i dodaj CTA z logo na końcu”. Claude ma dostęp tylko do tego edytora.</p>';
 ch.scrollTop=ch.scrollHeight;$("#aistop").hidden=!AI.running;$("#aisend").disabled=AI.running||!(AI.st&&AI.st.cli)}
function aiUpdate(){aiStatus();aiLoad()}
async function aiSend(text){text=(text||"").trim();if(!text||AI.running||!S)return;await saveNow();$("#aiq")&&($("#aiq").value="");
 const r=await J("/api/claude/send/"+S.id,{text,model:AI.model});if(r.error)return toast(r.error);AI.job=r.job;AI.running=true;AI.log.push({role:"user",text});AI.seen=-1;aiDraw();
 clearInterval(AI.t);AI.t=setInterval(async()=>{const j=await J("/api/job/"+AI.job);if(RTAB==="ai")await aiLoad();if(j.state!=="queued"&&j.state!=="run"){clearInterval(AI.t);AI.running=false;AI.job=null;AI.seen=-1;await aiLoad();await syncExternal().catch(()=>{});
  if(j.state==="done"){if(RTAB!=="ai")toast("Claude skończył: "+(j.res?.text||"").slice(0,160),8000)}else if(j.state==="error")toast("Claude: "+j.msg,9000)}},1000)}
document.addEventListener("click",e=>{if(e.target.id==="aisend")aiSend($("#aiq").value);if(e.target.id==="aistop"&&AI.job)J("/api/job/"+AI.job+"/cancel",{});
 if(e.target.id==="aireset"&&!AI.running&&confirm("Zacząć nową rozmowę z Claude? (zmiany w projekcie zostają)")){J("/api/claude/reset/"+S.id,{}).then(()=>{AI.seen=-1;aiLoad()})}});
document.addEventListener("keydown",e=>{if(e.target.id==="aiq"){e.stopPropagation();if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){e.preventDefault();aiSend(e.target.value)}}},true);
document.addEventListener("change",e=>{if(e.target.id==="aimodel"){AI.model=e.target.value;localStorage.setItem("fe_ai_model",AI.model)}});
Object.assign(ACT,{aiq:i=>{const q=AIQ[+i];if(q){const t=$("#aiq");if(t&&t.value.trim())t.value+="\n"+q[1];else aiSend(q[1])}},aicopy:()=>{navigator.clipboard?.writeText(AI.st?.add_cmd||"").then(()=>toast("Skopiowano polecenie."),()=>toast(AI.st?.add_cmd||"",12000))}});

/* ---------- funkcje "jak w Resolve": skopy, korekta per klip, klatki kluczowe, markery, In/Out ---------- */
let GCLIP=null;
const kfOv=()=>{const o=curOv();return o&&o.kind==="graphic"?o:null};
function kfUpsert(o){const t=+Math.max(0,TL-o.t0).toFixed(2),tf=o.tf||{},k={t,x:+(tf.x||0),y:+(tf.y||0),s:+(tf.s??1),r:+(tf.r||0),op:+(o.op??1)};o.kf=(o.kf||[]).filter(q=>Math.abs(q.t-t)>.04);o.kf.push(k);o.kf.sort((a,b)=>a.t-b.t)}
Object.assign(ACT,{scope:()=>{SCOPE.on=!SCOPE.on;renderPanel();scopeRefresh()},
 gcopy:i=>{GCLIP=JSON.parse(JSON.stringify(S.seq[+i].grade||{}));toast("Skopiowano korektę klipu.")},
 gpaste:i=>{if(!GCLIP)return toast("Najpierw skopiuj korektę z innego klipu.");snap();S.seq[+i].grade=JSON.parse(JSON.stringify(GCLIP));touch();renderRight()},
 gclr:i=>{snap();delete S.seq[+i].grade;touch();renderRight()},ctfreset:i=>{snap();delete S.seq[+i].tf;touch();renderRight()},
 kfadd:()=>{const o=kfOv();if(!o)return;if(TL<o.t0||TL>o.t0+o.dur)return toast("Ustaw kursor w czasie trwania grafiki.");snap();kfUpsert(o);touch(false,false);feRender();renderRight()},
 kfgo:t=>{const o=kfOv();if(o)seek(o.t0+ +t)},kfdel:t=>{const o=kfOv();if(!o)return;snap();o.kf=(o.kf||[]).filter(k=>Math.abs(k.t- +t)>.001);if(!o.kf.length)delete o.kf;touch(false,false);feRender();renderRight()},
 mkgo:t=>seek(+t),mkdel:k=>{snap();S.markers.splice(+k,1);touch(false,false);drawTL();renderRight()},
 ioclr:()=>{EXS.a="";EXS.b="";drawTL();renderRight()}});
/* przeciaganie grafiki z klatkami kluczowymi aktualizuje klatke pod kursorem */
addEventListener("pointermove",()=>{const o=FE.drag&&kfOv();if(o&&o.kf&&o.kf.length)kfUpsert(o)});
addEventListener("keydown",e=>{if(!S||e.ctrlKey||e.metaKey||e.altKey||e.target.isContentEditable||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||$("#pvmodal").classList.contains("on")||!$("#tour").hidden)return;const k=e.key.toLowerCase();
 if(k==="m"){snap();(S.markers=S.markers||[]).push({t:+TL.toFixed(2),label:"Marker "+(S.markers.length+1),c:"#ffd600"});S.markers.sort((a,b)=>a.t-b.t);touch(false,false);drawTL();if(!SEL&&RTAB==="el")renderRight();toast("Marker dodany (lista: zakładka Element, gdy nic nie jest zaznaczone).",2500)}
 else if(k==="i"){EXS.a=TL.toFixed(1);drawTL();toast("Początek zakresu: "+EXS.a+" s",2000)}else if(k==="o"){EXS.b=TL.toFixed(1);drawTL();toast("Koniec zakresu: "+EXS.b+" s",2000)}});
