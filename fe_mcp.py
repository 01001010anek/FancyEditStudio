"""Serwer MCP (Model Context Protocol) wbudowany w FancyEdit Studio.

Transport: Streamable HTTP (odpowiedzi JSON) pod adresem http://127.0.0.1:<port>/mcp.
Podlaczenie w terminalu:  claude mcp add --transport http fancyedit http://127.0.0.1:8765/mcp
Kazda zmiana zapisuje projekt z origin="claude"; otwarte okno edytora wczytuje ja na zywo (Ctrl+Z cofa)."""
import os, json, time, uuid, shutil, re
from flask import request, jsonify, Response
import fe_render as R, fe_tpl, fe_core, fe_models, fe_seg

PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
H = None   # pomocnicy z app.py (SimpleNamespace), ustawiani w register()
TOOLS = {}
INSTRUCTIONS = """FancyEdit Studio: lokalny edytor pionowych filmow (Reels/TikTok/Shorts). Steruj nim tymi narzedziami.
Model projektu: seq = klipy na osi V1 (wideo, obraz albo plansza 'gfx'), over = nakladki na sciezkach V2-V6 (pole track; wyzsza przykrywa nizsza; grafiki z szablonow albo b-roll), music, napisy z transkrypcji (cap), slowa-klucze (key), look (tlo, osoba, kolory), audio.
Animacje: set_keyframes (transformacja, kolor i glosnosc klipu, polozenie/krycie b-rollu, glosnosc muzyki). Ciecia J/L: update_clip audio_lead / audio_tail. Pion z poziomego: auto_reframe. Rytm muzyki: beat_sync.
Czasy podawaj w sekundach osi czasu (timeline). Transkrypt slow jest w czasie pliku zrodlowego; get_transcript podaje tez czas na osi (tl).
Zasady: 1) zacznij od get_status i get_project; 2) zanim cos zmienisz w napisach, przeczytaj get_transcript; 3) po wiekszych zmianach sprawdz efekt render_frame;
4) uzytkownik widzi zmiany na zywo w oknie i moze je cofnac Ctrl+Z; 5) dlugie operacje (transkrypcja, maska, eksport, import) zwracaja job_id - sprawdzaj get_job;
6) nie eksportuj bez prosby uzytkownika; 7) odpowiadaj uzytkownikowi po polsku, krotko, opisujac co zmieniles."""

def tool(name, desc, props=None, req=()):
    def deco(fn):
        TOOLS[name] = dict(name=name, description=desc, inputSchema=dict(type="object", properties=props or {}, required=list(req)), fn=fn); return fn
    return deco

S = lambda d, **k: dict(type="string", description=d, **k)
N = lambda d, **k: dict(type="number", description=d, **k)
I = lambda d, **k: dict(type="integer", description=d, **k)
B = lambda d: dict(type="boolean", description=d)
O = lambda d, **k: dict(type="object", description=d, **k)
A = lambda d, items=None: dict(type="array", description=d, items=items or {})
PID = S("ID projektu; domyslnie projekt otwarty w oknie")
MID = S("ID medium (np. m1a2b3c); domyslnie pierwszy klip wideo na osi")
CLIP = dict(description="Klip: indeks na osi (0, 1, ...) albo jego id", anyOf=[dict(type="integer"), dict(type="string")])

class ToolError(Exception): pass
def uid(): return uuid.uuid4().hex[:6]
def r3(x): return round(float(x), 3)

# ------------------------------------------------------------------ pomocnicy
def _pid(a):
    pid = a.get("project_id") or H.ACTIVE.get("pid")
    if not pid:
        ps = H.list_projects()
        if not ps: raise ToolError("Brak projektow. Uzyj create_project.")
        pid = ps[0]["id"]
    return os.path.basename(str(pid))
def _load(pid):
    try: return H.jload(pid)
    except Exception: raise ToolError(f"Nie ma projektu '{pid}'. Uzyj list_projects.")
class edit:
    """with edit(a) as (pid, P): ... -> zapis z origin=claude."""
    def __init__(self, a): self.a = a
    def __enter__(self): H.LOCK.acquire(); self.pid = _pid(self.a); self.P = _load(self.pid); return self.pid, self.P
    def __exit__(self, et, ev, tb):
        try:
            if et is None: H.jsave(self.pid, self.P, "claude")
        finally: H.LOCK.release()
def _mid(P, mid=None, kinds=("video",)):
    med = P.get("media", {})
    if mid:
        if mid not in med: raise ToolError(f"Nie ma medium '{mid}'. Dostepne: {', '.join(med) or 'brak'}")
        return mid
    for c in P.get("seq", []):
        if c.get("media") in med and med[c["media"]]["kind"] in kinds: return c["media"]
    for k, m in med.items():
        if m["kind"] in kinds: return k
    raise ToolError("Projekt nie ma klipu wideo. Zaimportuj nagranie (import_media).")
def _clip(P, ref):
    seq = P.get("seq", [])
    if isinstance(ref, int) or (isinstance(ref, str) and ref.isdigit()):
        i = int(ref)
        if 0 <= i < len(seq): return i, seq[i]
    for i, c in enumerate(seq):
        if c.get("id") == ref: return i, c
    raise ToolError(f"Nie ma klipu '{ref}'. Na osi jest {len(seq)} klipow (indeksy 0..{len(seq)-1}).")
def _ov(P, oid):
    for i, o in enumerate(P.get("over", [])):
        if o.get("id") == oid: return i, o
    raise ToolError(f"Nie ma nakladki '{oid}'. Zobacz get_project -> overlays.")
def _tpl(tid):
    if tid not in fe_tpl.TEMPLATES: raise ToolError(f"Nieznany szablon '{tid}'. Dostepne: {', '.join(fe_tpl.TEMPLATES)}")
    return fe_tpl.TEMPLATES[tid]
def _params(tid, p):
    ok = {q["k"] for q in _tpl(tid)["params"]} | {"font"}; bad = [k for k in (p or {}) if k not in ok]
    if bad: raise ToolError(f"Szablon '{tid}' nie ma parametrow: {', '.join(bad)}. Ma: {', '.join(sorted(ok))}")
    return dict(p or {})
def _merge(dst, src, allowed, name):
    bad = [k for k in (src or {}) if k not in allowed]
    if bad: raise ToolError(f"{name}: nieznane pola {', '.join(bad)}. Dozwolone: {', '.join(allowed)}")
    for k, v in (src or {}).items():
        if v is None: dst.pop(k, None)
        else: dst[k] = v
    return dst
def _tr(tr):
    if not tr: return None
    ids = [t[0] for t in fe_core.TRANSITIONS]
    if tr.get("type", "cut") not in ids: raise ToolError(f"Nieznane przejscie '{tr.get('type')}'. Dostepne: {', '.join(ids)}")
    return dict(type=tr.get("type", "cut"), dur=float(tr.get("dur", .4)))

def summary(pid, P):
    pl = R.plan_json(P); med = P.get("media", {}); d = H.pdir(pid)
    clips = []
    for c in pl["clips"]:
        cl = P["seq"][c["idx"]]; m = med.get(cl.get("media")) or {}
        e = dict(index=c["idx"], id=cl.get("id"), kind="gfx" if c["kind"] == "gfx" else m.get("kind"), t0=r3(c["t0"]), t1=r3(c["t1"]))
        if c["kind"] == "gfx": e.update(template=cl.get("tpl"), params=cl.get("p"))
        else: e.update(media=cl.get("media"), name=m.get("name"))
        for k in ("trim", "speed", "vol", "mute", "punch", "reframe", "zoom", "freezes", "kb", "lead", "tail", "anim"):
            if cl.get(k) not in (None, [], {}): e[k] = cl[k]
        if c["idx"] > 0: e["transition_in"] = cl.get("tr") or dict(type="cut")
        clips.append(e)
    ovs = []
    for o in P.get("over", []):
        e = dict(id=o["id"], kind=o["kind"], start=o["t0"], duration=o["dur"])
        if o["kind"] == "graphic": e.update(template=o.get("tpl"), params=o.get("p"), transform=o.get("tf"), opacity=o.get("op"))
        else: e.update(media=o.get("media"), layout=o.get("fit", "pip"))
        for k in ("track", "anim", "kf"):
            if o.get(k): e[k] = o[k]
        ovs.append(e)
    media = []
    for k, m in med.items():
        mm = fe_seg.mask_meta(d, k) or {}
        media.append(dict(id=k, name=m.get("name"), kind=m["kind"], dur=m.get("dur"), size=f"{m.get('w')}x{m.get('h')}", audio=m.get("audio"),
                          words=len(m.get("words") or []), mask_ready=bool(mm.get("done") and mm["done"] >= mm.get("n", 1e9))))
    return dict(project_id=pid, name=P.get("name"), canvas=P.get("canvas"), duration=r3(pl["total"]), clips=clips, overlays=ovs, media=media,
                music=P.get("music", []), style=P.get("style"), captions=P.get("cap"), keywords=P.get("key"), look=P.get("look"), audio=P.get("audio"),
                caption_chunks=len(pl["chunks"]), keyword_groups=[dict(text=k["text"], t0=r3(k["t0"]), t1=r3(k["t1"])) for k in pl["keys"]])

# ------------------------------------------------------------------ narzedzia: stan i projekty
@tool("get_status", "Stan aplikacji: wersja, otwarty projekt, gotowe modele, zadania w toku, folder eksportu.")
def t_status(a):
    ms = fe_models.status(); run = [dict(id=j["id"], kind=j["kind"], title=j["title"], progress=round(j["p"], 2), state=j["state"]) for j in H.JOBS.values() if j["state"] in ("queued", "run") and j["kind"] not in ("preview", "claude")]
    pid = H.ACTIVE.get("pid"); name = None
    if pid:
        try: name = H.jload(pid).get("name")
        except Exception: pid = None
    return dict(version=H.VERSION, active_project=pid, active_name=name, ffmpeg=bool(shutil.which("ffmpeg")), export_dir=H.EXPORT,
                models={m["id"]: m["state"] for m in ms}, jobs=run, styles=list(fe_core.STYLES), looks=list(R.LOOKS), export_presets=list(R.EXPORTS),
                transitions=[t[0] for t in fe_core.TRANSITIONS], canvases=list(R.CANVAS))

@tool("list_projects", "Lista projektow (najnowsze pierwsze).")
def t_projects(a): return H.list_projects()

@tool("open_project", "Otwiera projekt w oknie edytora i ustawia go jako domyslny dla kolejnych narzedzi.", dict(project_id=S("ID projektu")), ["project_id"])
def t_open(a):
    pid = os.path.basename(a["project_id"]); P = _load(pid); H.ACTIVE.update(pid=pid, by="claude"); return dict(ok=True, project_id=pid, name=P.get("name"))

@tool("create_project", "Tworzy nowy pusty projekt i otwiera go w oknie.", dict(name=S("Nazwa"), canvas=S("Proporcje", enum=list(R.CANVAS))), ["name"])
def t_create(a):
    P = H.new_project(a["name"], a.get("canvas", "9:16")); H.ACTIVE.update(pid=P["id"], by="claude"); return dict(ok=True, project_id=P["id"])

@tool("get_project", "Podsumowanie projektu: klipy z czasami na osi, nakladki, media (czy maja transkrypt i maske), styl napisow, look, audio.", dict(project_id=PID))
def t_project(a): pid = _pid(a); return summary(pid, _load(pid))

@tool("get_field", "Czyta dowolne pole JSON projektu po sciezce z kropkami (np. 'cap', 'seq.0.trim', 'look.bg').", dict(path=S("Sciezka, pusta = caly projekt"), project_id=PID))
def t_getf(a):
    v = _load(_pid(a))
    for k in [k for k in (a.get("path") or "").split(".") if k]:
        v = v[int(k)] if isinstance(v, list) else v.get(k) if isinstance(v, dict) else None
    return v

@tool("set_field", "Ustawia dowolne pole JSON projektu (furtka dla rzeczy bez dedykowanego narzedzia). value moze byc dowolnym JSON; null usuwa pole.",
      dict(path=S("Sciezka z kropkami, np. 'cap.y' albo 'seq.1.tr'"), value=dict(description="Nowa wartosc (dowolny JSON)"), project_id=PID), ["path"])
def t_setf(a):
    ks = [k for k in a["path"].split(".") if k]
    if not ks or ks[0] in ("id", "rev"): raise ToolError("Tej sciezki nie mozna zmieniac.")
    with edit(a) as (pid, P):
        o = P
        for i, k in enumerate(ks[:-1]):
            nxt = ks[i+1]
            if isinstance(o, list): o = o[int(k)]
            else:
                if o.get(k) is None: o[k] = [] if nxt.isdigit() else {}
                o = o[k]
        k = ks[-1]
        if isinstance(o, list): o[int(k)] = a.get("value")
        elif a.get("value") is None: o.pop(k, None)
        else: o[k] = a["value"]
    return dict(ok=True)

# ------------------------------------------------------------------ media, modele, zadania
@tool("import_media", "Importuje plik z dysku (wideo, zdjecie, audio) do projektu. Zwraca job_id; po zakonczeniu medium jest w projekcie.",
      dict(path=S("Pelna sciezka pliku"), add_to_timeline=B("Dodaj na koniec osi (audio: jako muzyka). Domyslnie true."), project_id=PID), ["path"])
def t_import(a):
    path = os.path.abspath(os.path.expanduser(a["path"]))
    if not os.path.isfile(path): raise ToolError(f"Nie ma pliku: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext not in R.VIDEO_EXT | R.IMG_EXT | R.AUD_EXT: raise ToolError(f"Nieobslugiwany typ pliku {ext}.")
    pid = _pid(a); mid, jid = H.start_import(pid, lambda dst: shutil.copy2(path, dst), os.path.basename(path), apply=True, to_timeline=a.get("add_to_timeline", True))
    return dict(job_id=jid, media_id=mid)

@tool("models", "Stan modeli AI (Whisper do transkrypcji, U2Net/IS-Net/RVM do wycinania osoby).")
def t_models(a): return [dict(id=m["id"], name=m["name"], state=m["state"], approx_mb=m["approx"], note=m["note"]) for m in fe_models.status()]

@tool("download_model", "Rozpoczyna pobieranie modelu (np. whisper-small, rvm, u2net_human_seg). Postep: models.", dict(model_id=S("ID modelu")), ["model_id"])
def t_dl(a):
    if a["model_id"] not in fe_models.ST: raise ToolError("Nieznany model. Zobacz narzedzie models.")
    fe_models.start(a["model_id"]); return dict(ok=True)

@tool("transcribe", "Transkrypcja Whisper wybranego wideo (slowa z czasami). Zastepuje obecny transkrypt. Zwraca job_id.",
      dict(media_id=MID, model=S("tiny/base/small/medium; domyslnie najlepszy pobrany", enum=["tiny", "base", "small", "medium"]), language=S("np. pl, en, auto"), project_id=PID))
def t_transcribe(a):
    pid = _pid(a); P = _load(pid); mid = _mid(P, a.get("media_id")); size = a.get("model") or fe_models.best_whisper()
    if not size or not fe_models.is_ready(fe_models.entry("whisper-"+size)): raise ToolError("Brak pobranego modelu Whisper. Uzyj download_model (np. whisper-small) albo popros uzytkownika o pobranie w Wiecej -> Modele.")
    return dict(job_id=H.start_transcribe(pid, mid, size, a.get("language", "pl"), apply=True), media_id=mid)

@tool("compute_mask", "Liczy maske osoby (wyciecie z tla) na calym klipie i zapisuje ja w cache. Potrzebne do zmiany tla, slow za glowa, omijania twarzy.",
      dict(media_id=MID, all=B("Wszystkie klipy wideo"), quality=S("fast/good/best", enum=["fast", "good", "best"]), project_id=PID))
def t_mask(a):
    pid = _pid(a); P = _load(pid); mk = P.get("mask") or {}
    mids = [k for k, m in P.get("media", {}).items() if m["kind"] == "video"] if a.get("all") else [_mid(P, a.get("media_id"))]
    return dict(jobs=[H.start_mask(pid, m, mk.get("engine", "auto"), a.get("quality") or mk.get("q", "good"), (P.get("export") or {}).get("accel", "auto")) for m in mids])

@tool("get_job", "Stan zadania (postep 0-1, komunikat, wynik). wait_seconds czeka na zakonczenie (max 55 s).", dict(job_id=S("ID zadania"), wait_seconds=N("Ile czekac")), ["job_id"])
def t_job(a):
    end = time.time()+min(55, float(a.get("wait_seconds") or 0))
    while True:
        j = H.JOBS.get(a["job_id"])
        if not j: raise ToolError("Nie ma takiego zadania.")
        if j["state"] not in ("queued", "run") or time.time() >= end: break
        time.sleep(.5)
    res = j["res"]
    if isinstance(res, list): res = f"{len(res)} elementow"
    elif isinstance(res, dict): res = {k: v for k, v in res.items() if k != "media"}
    return dict(state=j["state"], progress=round(j["p"], 3), message=j["msg"], note=j["note"], result=res)

@tool("list_jobs", "Ostatnie zadania (import, transkrypcja, maska, eksport).")
def t_jobs(a): return [dict(id=j["id"], kind=j["kind"], title=j["title"], state=j["state"], progress=round(j["p"], 2)) for j in sorted(H.JOBS.values(), key=lambda j: -j["t"]) if j["kind"] != "preview"][:20]

# ------------------------------------------------------------------ transkrypt
@tool("get_transcript", "Transkrypt slow wideo. Linia: indeks | czas w pliku | tl=czas na osi (brak = slowo poza osia) | slowo | flagi (K=slowo-klucz, X=wyciete).",
      dict(media_id=MID, start=I("Od indeksu"), count=I("Ile slow (domyslnie 600)"), project_id=PID))
def t_transcript(a):
    pid = _pid(a); P = _load(pid); mid = _mid(P, a.get("media_id")); W = P["media"][mid].get("words") or []
    if not W: return dict(media_id=mid, words=0, text="(brak transkryptu - uzyj transcribe)")
    tl = {w["i"]: w["s"] for w in R.plan_json(P)["words"] if w["mid"] == mid}
    s0 = max(0, int(a.get("start") or 0)); n = int(a.get("count") or 600)
    lines = [f"{i} | {w['s']:.2f}-{w['e']:.2f} | " + (f"tl={tl[i]:.2f}" if i in tl else "tl=-") + f" | {w['w']}" + (" | " + ("K" if w.get("key") else "") + ("X" if w.get("cut") else "") if w.get("key") or w.get("cut") else "")
             for i, w in enumerate(W[s0:s0+n], s0)]
    return dict(media_id=mid, words=len(W), shown=f"{s0}-{s0+len(lines)-1}", text="\n".join(lines), plain=" ".join(w["w"] for w in W if not w.get("cut"))[:4000])

@tool("edit_words", "Zmienia slowa transkryptu: tekst, slowo-klucz (key: wielki napis za osoba), wyciecie z filmu (cut). delete usuwa slowa z transkryptu (bez wycinania obrazu).",
      dict(media_id=MID, edits=A("Lista zmian", dict(type="object", properties=dict(i=I("indeks slowa"), text=S("nowy tekst"), key=B("slowo-klucz"), cut=B("wytnij z filmu")), required=["i"])),
           delete=A("Indeksy do usuniecia", dict(type="integer")), project_id=PID))
def t_words(a):
    with edit(a) as (pid, P):
        mid = _mid(P, a.get("media_id")); W = P["media"][mid].get("words") or []; n = 0
        for e in a.get("edits") or []:
            i = int(e["i"])
            if not 0 <= i < len(W): raise ToolError(f"Indeks {i} poza zakresem 0..{len(W)-1}")
            if e.get("text") is not None: W[i]["w"] = str(e["text"])
            for k in ("key", "cut"):
                if e.get(k) is not None: W[i][k] = bool(e[k])
            n += 1
        dl = sorted({int(i) for i in a.get("delete") or [] if 0 <= int(i) < len(W)}, reverse=True)
        for i in dl: del W[i]
        P["media"][mid]["words"] = W
    return dict(ok=True, edited=n, deleted=len(dl), note="Indeksy po usunieciu sie przesunely." if dl else "")

@tool("cut_range", "Wycina z filmu wszystkie slowa w zakresie czasu pliku zrodlowego (np. nieudane podejscie). Odwracalne: edit_words cut=false.",
      dict(media_id=MID, start=N("Poczatek (s, czas pliku)"), end=N("Koniec (s)"), cut=B("true = wytnij (domyslnie), false = przywroc"), project_id=PID), ["start", "end"])
def t_cutr(a):
    with edit(a) as (pid, P):
        mid = _mid(P, a.get("media_id")); n = 0
        for w in P["media"][mid].get("words") or []:
            if w["s"] >= float(a["start"])-.01 and w["e"] <= float(a["end"])+.01: w["cut"] = a.get("cut", True); n += 1
    return dict(ok=True, words=n)

@tool("mark_fillers", "Zaznacza do wyciecia wypelniacze typu yyy, eee, hmm, um.", dict(media_id=MID, project_id=PID))
def t_fill(a):
    with edit(a) as (pid, P):
        mid = _mid(P, a.get("media_id")); ix = []
        for i, w in enumerate(P["media"][mid].get("words") or []):
            if re.match(r"^(e+|y+|eh+|em+|hm+|mm+|um+|uh+|yhm)[.,!?…]*$", w["w"].strip(), re.I): w["cut"] = True; ix.append(i)
    return dict(ok=True, cut=ix)

# ------------------------------------------------------------------ napisy, look, audio
GRADE_KEYS = ["b", "c", "s", "temp", "tint", "sh", "hl", "lift", "gamma", "gain", "hue", "lc", "la", "gc", "ga", "vig", "grain", "sharp"]
GRADE_DOC = "b(-60..60), c(.5-1.6), s(0-2), temp(-1..1), tint(-1..1), sh(cienie -1..1), hl(swiatla -1..1), lift(-1..1), gamma(.5-2), gain(.5-1.6), hue(-180..180), lc/gc(kolor cieni/swiatel #hex), la/ga(sila 0-1), vig, grain, sharp(0-1)"
CAP_KEYS = ["on", "words", "y", "size", "anim", "font", "color", "hl", "stroke", "upper", "shadow", "safe", "avoid", "cps", "box"]
KEY_KEYS = ["place", "ky", "size", "color", "accent", "font"]
@tool("set_captions", "Styl i ustawienia napisow oraz slow-kluczy. Kolory jako #hex albo 'brand:primary' itd.\n"
      "captions: on, words(1-6 slow w linii), y(0-1 od gory), size(.04-.12), anim(pop/rise/fade/none), font, color, hl(kolor aktywnego slowa), stroke, upper, shadow(0-8), safe, avoid(omijaj twarz), cps, box(tlo pod aktywnym slowem).\n"
      "keywords: place(behind/front), ky(0-1), size, color, accent, font.",
      dict(style=S("Styl bazowy", enum=list(fe_core.STYLES)), captions=O("Pola napisow (null usuwa = wartosc stylu)"), keywords=O("Pola slow-kluczy"), project_id=PID))
def t_caps(a):
    with edit(a) as (pid, P):
        if a.get("style"):
            if a["style"] not in fe_core.STYLES: raise ToolError(f"Style: {', '.join(fe_core.STYLES)}")
            P["style"] = a["style"]
        _merge(P.setdefault("cap", {}), a.get("captions"), CAP_KEYS, "captions"); _merge(P.setdefault("key", {}), a.get("keywords"), KEY_KEYS, "keywords")
    return dict(ok=True, style=P.get("style"), captions=P["cap"], keywords=P["key"])

@tool("set_look", "Tlo, efekty osoby i korekta kolorow. preset nadpisuje calosc (zostawia LUT), potem stosowane sa pozostale pola.\n"
      "background: mode(none/blur/color/image/video), color, color2(gradient), media(id obrazu/wideo).\n"
      "person: shadow(0-.8), outline(0-.02), outline_color, rim(0-1), rim_color, scale(.5-1.5), dx, dy.\n"
      "grade_person / grade_background: " + GRADE_DOC + ". grade_background=null = jak osoba.\n"
      "Zmiana tla wymaga maski osoby (compute_mask).",
      dict(preset=S("Gotowy look", enum=list(R.LOOKS)), background=O("Tlo"), person=O("Osoba"), grade_person=O("Korekta osoby"), grade_background=dict(description="Korekta tla albo null", type=["object", "null"]), project_id=PID))
def t_look(a):
    with edit(a) as (pid, P):
        L = P.setdefault("look", {})
        if a.get("preset"):
            if a["preset"] not in R.LOOKS: raise ToolError(f"Presety: {', '.join(R.LOOKS)}")
            L = P["look"] = {**json.loads(json.dumps(R.LOOKS[a["preset"]]["look"])), "lut": L.get("lut")}
        bg = _merge(L.setdefault("bg", {"mode": "none"}), a.get("background"), ["mode", "color", "color2", "media"], "background")
        if bg.get("mode") not in ("none", "blur", "color", "image", "video"): raise ToolError("background.mode: none/blur/color/image/video")
        if bg.get("mode") in ("image", "video") and bg.get("media") not in P.get("media", {}): raise ToolError("Podaj background.media (id zaimportowanego obrazu/wideo).")
        _merge(L.setdefault("person", {}), a.get("person"), ["shadow", "outline", "outline_color", "rim", "rim_color", "scale", "dx", "dy"], "person")
        G = GRADE_KEYS
        _merge(L.setdefault("gp", {}), a.get("grade_person"), G, "grade_person")
        if "grade_background" in a:
            if a["grade_background"] is None: L["gb"] = None
            else: L["gb"] = _merge(dict(L.get("gb") or {}), a["grade_background"], G, "grade_background")
    return dict(ok=True, look=P["look"])

@tool("set_audio", "Dzwiek: denoise(off/light/strong), eq(none/clear/warm/deess), norm(-14 LUFS), duck(sciszanie muzyki pod glos), sfx(whoosh/pop), sfx_vol(0-1), gap(wycinanie ciszy dluzszej niz N s, 0=wyl.).",
      dict(settings=O("Pola audio"), project_id=PID), ["settings"])
def t_audio(a):
    with edit(a) as (pid, P): _merge(P.setdefault("audio", {}), a["settings"], ["denoise", "eq", "norm", "duck", "sfx", "sfx_vol", "gap"], "audio")
    return dict(ok=True, audio=P["audio"])

@tool("add_music", "Dodaje zaimportowany plik audio jako muzyke w tle (z duckingiem pod glos).", dict(media_id=S("ID medium audio"), volume=N("0-1, domyslnie .18"), start=N("Start na osi (s)"),
      source_start=N("Od ktorej sekundy pliku"), duration=N("Dlugosc (s), brak = do konca filmu"), fade_in=N("s"), fade_out=N("s"), project_id=PID), ["media_id"])
def t_music(a):
    with edit(a) as (pid, P):
        if (P.get("media", {}).get(a["media_id"]) or {}).get("kind") != "audio": raise ToolError("To nie jest medium audio.")
        mu = dict(media=a["media_id"], t0=float(a.get("start", 0)), vol=float(a.get("volume", .18)))
        for k, f in (("source_start", "src_in"), ("duration", "dur"), ("fade_in", "fi"), ("fade_out", "fo")):
            if a.get(k) is not None: mu[f] = float(a[k])
        P.setdefault("music", []).append(mu)
    return dict(ok=True, index=len(P["music"])-1)

# ------------------------------------------------------------------ grafiki i nakladki
@tool("list_templates", "Szablony grafik (motion graphics) z parametrami. full=true to plansze pelnoekranowe (do add_clip jako 'gfx').")
def t_tpls(a):
    return [dict(id=t["id"], name=t["name"], category=t["cat"], default_duration=t["dur"], full=t["full"], params={q["k"]: dict(type=q["type"], default=q["default"], **({"options": q["opts"]} if q.get("opts") else {}), **({"min": q["min"], "max": q["max"]} if "min" in q else {})) for q in t["params"]})
            for t in fe_tpl.public_templates()]

@tool("get_brand", "Kolory marki (uzywaj jako 'brand:nazwa') i logo (id do parametru 'logo' w szablonach).")
def t_brand(a): b = R.load_brand(); return dict(colors=b["colors"], logos=[dict(id=l["id"], label=l["label"]) for l in b["logos"]])

AN = ["auto", "fade", "pop", "slide_up", "slide_left", "slide_right"]
OVP = dict(start=N("Start na osi (s)"), duration=N("Czas trwania (s)"), params=O("Parametry szablonu (zobacz list_templates)"),
           transform=O("Przesuniecie/skala/obrot calej grafiki: x, y (ulamki ekranu, -0.6..0.6), s (skala), r (stopnie)"), opacity=N("0-1"),
           anim_in=S("Animacja wejscia", enum=AN), anim_out=S("Animacja wyjscia", enum=AN), anim_dur=N("Czas animacji (s)"),
           keyframes=A("Klatki kluczowe ruchu: [{t (s od startu nakladki), x, y, s, r, op}]; pusta lista usuwa", dict(type="object")),
           track=I("Sciezka 2-6 (V2 domyslnie; wyzsza przykrywa nizsza)"))
def _apply_ov(o, a):
    if a.get("start") is not None: o["t0"] = round(max(0, float(a["start"])), 2)
    if a.get("duration") is not None: o["dur"] = round(max(.3, float(a["duration"])), 2)
    if a.get("track") is not None: o["track"] = max(2, min(6, int(a["track"])))
    if a.get("params"): o["p"] = {**(o.get("p") or {}), **_params(o["tpl"], a["params"])}
    if a.get("transform") is not None: o["tf"] = _merge(dict(o.get("tf") or {}), a["transform"], ["x", "y", "s", "r"], "transform")
    for k, f in (("opacity", "op"), ("anim_in", "ain"), ("anim_out", "aout"), ("anim_dur", "ad")):
        if a.get(k) is not None: o[f] = a[k]
    if a.get("keyframes") is not None:
        kf = sorted([dict(t=float(k["t"]), **{f: float(k[f]) for f in ("x", "y", "s", "r", "op") if k.get(f) is not None}) for k in a["keyframes"]], key=lambda k: k["t"])
        if kf: o["kf"] = kf
        else: o.pop("kf", None)

@tool("add_graphic", "Dodaje grafike z szablonu jako nakladke na osi (np. popup, cta, lower3, stat, tier, checklist). Zwraca id nakladki.",
      dict(template=S("ID szablonu"), project_id=PID, **OVP), ["template", "start"])
def t_addg(a):
    T = _tpl(a["template"])
    with edit(a) as (pid, P):
        o = dict(id=uid(), kind="graphic", tpl=a["template"], t0=0, dur=T["dur"], p=fe_tpl.default_params(a["template"])); _apply_ov(o, a); P.setdefault("over", []).append(o)
    return dict(ok=True, overlay_id=o["id"], start=o["t0"], duration=o["dur"])

@tool("update_overlay", "Zmienia nakladke (grafike albo b-roll): czas, parametry, polozenie, animacje. Dla b-rollu: params moze miec fit(pip/cover), x, y, w, h, loop, src_in.",
      dict(overlay_id=S("ID nakladki"), project_id=PID, **OVP), ["overlay_id"])
def t_updo(a):
    with edit(a) as (pid, P):
        i, o = _ov(P, a["overlay_id"])
        if o["kind"] == "media":
            _merge(o, a.get("params"), ["fit", "x", "y", "w", "h", "loop", "src_in", "media", "op", "track"], "b-roll"); a = {k: v for k, v in a.items() if k != "params"}
            for k, f in (("start", "t0"), ("duration", "dur")):
                if a.get(k) is not None: o[f] = round(float(a[k]), 2)
            if a.get("track") is not None: o["track"] = max(2, min(6, int(a["track"])))
        else: _apply_ov(o, a)
    return dict(ok=True, overlay=o)

@tool("remove_overlay", "Usuwa nakladke.", dict(overlay_id=S("ID nakladki"), project_id=PID), ["overlay_id"])
def t_remo(a):
    with edit(a) as (pid, P): i, o = _ov(P, a["overlay_id"]); P["over"].pop(i)
    return dict(ok=True)

@tool("add_broll", "Dodaje b-roll (wideo/zdjecie z mediow) jako nakladke: okienko (pip) albo pelny ekran (cover).",
      dict(media_id=S("ID medium"), start=N("Start (s)"), duration=N("Czas (s)"), layout=S("pip/cover", enum=["pip", "cover"]), x=N("Srodek X 0-1"), y=N("Srodek Y 0-1"), w=N("Szerokosc 0-1"), h=N("Wysokosc 0-1"), track=I("Sciezka 2-6"), project_id=PID), ["media_id", "start"])
def t_broll(a):
    with edit(a) as (pid, P):
        m = P.get("media", {}).get(a["media_id"])
        if not m or m["kind"] == "audio": raise ToolError("Podaj id zaimportowanego wideo lub obrazu.")
        o = dict(id=uid(), kind="media", media=a["media_id"], t0=round(float(a["start"]), 2), dur=round(float(a.get("duration") or min(m.get("dur") or 3, 4) or 3), 2), fit=a.get("layout", "pip"),
                 x=float(a.get("x", .72)), y=float(a.get("y", .28)), w=float(a.get("w", .44)), h=float(a.get("h", .3)), loop=True, track=max(2, min(6, int(a.get("track") or 2))))
        P.setdefault("over", []).append(o)
    return dict(ok=True, overlay_id=o["id"])

# ------------------------------------------------------------------ os czasu
@tool("add_clip", "Dodaje klip na os: medium (wideo/obraz) albo plansze z szablonu (template, np. title/outro). position = indeks (domyslnie koniec).",
      dict(media_id=S("ID medium"), template=S("ID szablonu planszy"), params=O("Parametry planszy"), duration=N("Czas (obraz/plansza)"), trim=A("[od, do] w s pliku", dict(type="number")),
           position=I("Indeks wstawienia"), transition=O("Przejscie z poprzedniego: {type, dur}"), project_id=PID))
def t_addc(a):
    with edit(a) as (pid, P):
        tr = _tr(a.get("transition")) or dict(type="cut", dur=.4)
        if a.get("template"):
            T = _tpl(a["template"]); c = dict(id=uid(), kind="gfx", tpl=a["template"], dur=float(a.get("duration") or T["dur"]), p={**fe_tpl.default_params(a["template"]), **_params(a["template"], a.get("params"))}, tr=tr)
        else:
            m = P.get("media", {}).get(a.get("media_id"))
            if not m or m["kind"] == "audio": raise ToolError("Podaj media_id wideo/obrazu albo template.")
            c = dict(id=uid(), media=a["media_id"], dur=float(a.get("duration") or 3), tr=tr) if m["kind"] == "image" else dict(id=uid(), media=a["media_id"], trim=[float(x) for x in (a.get("trim") or [0, m["dur"]])], speed=1, tr=tr)
        seq = P.setdefault("seq", []); pos = a.get("position"); pos = len(seq) if pos is None else max(0, min(len(seq), int(pos))); seq.insert(pos, c)
    return dict(ok=True, index=pos, clip_id=c["id"])

@tool("update_clip", "Zmienia klip: trim [od,do], speed (.25-4), volume (0-2), mute, transition {type,dur} (z poprzedniego), punch (zoom co drugi segment), reframe {mode: center/offset/face/track, x},\n"
      "zoom [{t (s od poczatku klipu), z}], freezes [{t (s pliku), dur}], kenburns (powolny zoom, liczba np. .1 albo false), duration (obraz/plansza), params (plansza),\n"
      "grade (korekta tylko tego klipu: " + GRADE_DOC + "; null usuwa), transform {x, y, s, r, fh, fv} (null usuwa), fade_in / fade_out (s, z czerni / do czerni, takze dzwiek), stabilize (0-1),\n"
      "audio_lead (s: ciecie J, dzwiek klipu zaczyna sie przed obrazem), audio_tail (s: ciecie L, dzwiek trwa pod nastepnym klipem).",
      dict(clip=CLIP, trim=A("[od, do]", dict(type="number")), speed=N("Predkosc"), volume=N("Glosnosc"), mute=B("Wycisz"), transition=O("{type, dur}"), punch=N("1-1.3"),
           reframe=O("{mode, x}"), zoom=A("Klatki kluczowe zoomu", dict(type="object")), freezes=A("Stop-klatki", dict(type="object")), kenburns=dict(description="Sila powolnego zoomu albo false", type=["number", "boolean"]),
           duration=N("Czas (s)"), params=O("Parametry planszy"), grade=dict(description="Korekta klipu albo null", type=["object", "null"]), transform=dict(description="{x,y,s,r,fh,fv} albo null", type=["object", "null"]),
           fade_in=N("s"), fade_out=N("s"), stabilize=N("0-1"), audio_lead=N("s, ciecie J"), audio_tail=N("s, ciecie L"), project_id=PID), ["clip"])
def t_updc(a):
    with edit(a) as (pid, P):
        i, c = _clip(P, a["clip"])
        if a.get("trim") is not None:
            m = P["media"].get(c.get("media")) or {}; t0, t1 = float(a["trim"][0]), float(a["trim"][1])
            if not (0 <= t0 < t1 <= (m.get("dur") or 1e9)+.01): raise ToolError(f"Zly trim; plik ma {m.get('dur')} s.")
            c["trim"] = [round(t0, 3), round(t1, 3)]
        for k, f in (("speed", "speed"), ("volume", "vol"), ("mute", "mute"), ("punch", "punch"), ("duration", "dur"), ("zoom", "zoom"), ("freezes", "freezes")):
            if a.get(k) is not None: c[f] = a[k]
        if a.get("speed") is not None: c["speed"] = max(.25, min(4, float(a["speed"])))
        if a.get("transition") is not None: c["tr"] = _tr(a["transition"])
        if a.get("reframe") is not None: c["reframe"] = _merge(dict(c.get("reframe") or {}), a["reframe"], ["mode", "x"], "reframe")
        if "kenburns" in a: c["kb"] = (.1 if a["kenburns"] is True else float(a["kenburns"] or 0)) or None
        if "grade" in a:
            if a["grade"] is None: c.pop("grade", None)
            else: c["grade"] = _merge(dict(c.get("grade") or {}), a["grade"], GRADE_KEYS, "grade")
        if "transform" in a:
            if a["transform"] is None: c.pop("tf", None)
            else: c["tf"] = _merge(dict(c.get("tf") or {}), a["transform"], ["x", "y", "s", "r", "fh", "fv"], "transform")
        for k, f in (("fade_in", "fin"), ("fade_out", "fout"), ("stabilize", "stab"), ("audio_lead", "lead"), ("audio_tail", "tail")):
            if a.get(k) is not None: c[f] = max(0.0, float(a[k]))
        if a.get("params"):
            if c.get("kind") != "gfx": raise ToolError("params tylko dla planszy (gfx).")
            c["p"] = {**(c.get("p") or {}), **_params(c["tpl"], a["params"])}
    return dict(ok=True, index=i, clip=c)

@tool("remove_clip", "Usuwa klip z osi.", dict(clip=CLIP, project_id=PID), ["clip"])
def t_remc(a):
    with edit(a) as (pid, P): i, c = _clip(P, a["clip"]); P["seq"].pop(i)
    return dict(ok=True)

@tool("move_clip", "Przenosi klip na inna pozycje.", dict(clip=CLIP, to=I("Nowy indeks"), project_id=PID), ["clip", "to"])
def t_movc(a):
    with edit(a) as (pid, P): i, c = _clip(P, a["clip"]); P["seq"].pop(i); P["seq"].insert(max(0, min(len(P["seq"]), int(a["to"]))), c)
    return dict(ok=True)

@tool("split_clip", "Dzieli klip wideo w danym czasie osi.", dict(time=N("Czas na osi (s)"), project_id=PID), ["time"])
def t_split(a):
    with edit(a) as (pid, P):
        t = float(a["time"]); pl = R.plan_json(P); c = next((c for c in reversed(pl["clips"]) if c["t0"] <= t < c["t1"]), None)
        if not c or c["kind"] != "video": raise ToolError("W tym miejscu nie ma klipu wideo.")
        sg = next((s for s in c["segs"] if s["t0"] <= t < s["t1"] and s["kind"] == "vid"), None)
        if not sg: raise ToolError("W tym miejscu jest stop-klatka albo wyciety fragment.")
        cl = P["seq"][c["idx"]]; m = P["media"][cl["media"]]
        if m["kind"] != "video": raise ToolError("Dzielic mozna tylko wideo.")
        ts = sg["s0"]+(t-sg["t0"])*c["sp"]; tr = cl.get("trim") or [0, m["dur"]]
        if ts-tr[0] < .2 or tr[1]-ts < .2: raise ToolError("Za blisko brzegu klipu.")
        b = {**json.loads(json.dumps(cl)), "id": uid(), "trim": [round(ts, 3), tr[1]], "tr": dict(type="cut", dur=.4), "freezes": []}; cl["trim"] = [tr[0], round(ts, 3)]
        P["seq"].insert(c["idx"]+1, b)
    return dict(ok=True, new_clip_index=c["idx"]+1, source_time=round(ts, 3))

ANIM_DOC = ("Klucze parametrow: dla klipu tf.x tf.y tf.s tf.r, grade.<pole> (np. grade.b, grade.temp), vol (glosnosc 0-2); dla b-rollu x y w h op; "
            "dla muzyki (target='music') vol. Czas t w sekundach od poczatku klipu/nakladki/utworu.")
@tool("set_keyframes", "Klatki kluczowe dowolnego parametru (animacja jak w Resolve). points=[[t, wartosc], ...]; pusta lista usuwa animacje parametru. " + ANIM_DOC,
      dict(target=S("clip / overlay / music", enum=["clip", "overlay", "music"]), clip=CLIP, overlay_id=S("ID nakladki (target=overlay)"), music_index=N("Indeks muzyki (target=music)"), param=S("np. tf.s, grade.b, vol, op"),
           points=A("[[t, v], ...]", dict(type="array")), project_id=PID), ["target", "param", "points"])
def t_kf(a):
    with edit(a) as (pid, P):
        if a["target"] == "clip":
            if a.get("clip") is None: raise ToolError("Podaj clip.")
            obj = _clip(P, a["clip"])[1]; ok = a["param"] == "vol" or a["param"].startswith(("tf.", "grade."))
        elif a["target"] == "overlay":
            obj = _ov(P, a.get("overlay_id") or "")[1]; ok = obj["kind"] == "media" and a["param"] in ("x", "y", "w", "h", "op")
            if obj["kind"] != "media": raise ToolError("Grafiki maja wlasne klatki kluczowe (update_overlay keyframes); tu tylko b-roll.")
        else:
            mus = P.get("music") or []; k = int(a.get("music_index") or 0)
            if not 0 <= k < len(mus): raise ToolError("Projekt nie ma takiej muzyki (music_index od 0).")
            obj = mus[k]; ok = a["param"] == "vol"
        if not ok: raise ToolError("Nieobslugiwany parametr. " + ANIM_DOC)
        try: pts = sorted([[round(float(t), 3), float(v)] for t, v in a["points"]])
        except Exception: raise ToolError("points musi byc lista par [t, wartosc].")
        an = obj.setdefault("anim", {})
        if pts: an[a["param"]] = pts
        else: an.pop(a["param"], None)
        if not an: obj.pop("anim", None)
    return dict(ok=True, param=a["param"], points=pts)

@tool("auto_reframe", "Auto-reframe po twarzy: wykrywa twarz w klipach wideo, ustawia kadr sledzacy twarz i zmienia format (np. 16:9 -> 9:16). Zwraca job_id (sprawdz get_job).",
      dict(canvas=S("Docelowy format", enum=["9:16", "1:1", "4:5", "16:9"]), project_id=PID), [])
def t_reframe(a):
    pid = _pid(a)
    try: return dict(job_id=H.start_reframe(pid, a.get("canvas", "9:16")))
    except ValueError as e: raise ToolError(str(e))

@tool("beat_sync", "Wykrywa beat muzyki (indeks music). snap=true przesuwa ciecia klipow na najblizszy beat (max 0.3 s), markers=true dodaje markery co takt.",
      dict(music_index=N("Indeks muzyki, domyslnie 0"), snap=B("Przesun ciecia"), markers=B("Dodaj markery"), project_id=PID), [])
def t_beat(a):
    pid = _pid(a)
    try: d = H.do_beats(pid, int(a.get("music_index") or 0), bool(a.get("snap")), bool(a.get("markers")), "claude")
    except ValueError as e: raise ToolError(str(e))
    return dict(bpm=d["bpm"], beats_count=len(d["beats"]), first_beats=d["beats"][:16], cuts_moved=d.get("changed"))

@tool("add_marker", "Dodaje marker na osi czasu (notatka dla uzytkownika, np. 'tu dodac b-roll').", dict(time=N("Czas na osi (s)"), label=S("Opis"), color=S("#hex"), project_id=PID), ["time"])
def t_marker(a):
    with edit(a) as (pid, P):
        P.setdefault("markers", []).append(dict(t=round(float(a["time"]), 2), label=a.get("label") or "Marker", c=a.get("color") or "#ffd600")); P["markers"].sort(key=lambda m: m["t"])
    return dict(ok=True, markers=P["markers"])

@tool("scopes", "Skopy klatki (histogram RGB + waveform luminancji) jako obraz - do oceny ekspozycji i balansu bieli.", dict(time=N("Czas na osi (s)"), project_id=PID), ["time"])
def t_scopes(a):
    pid = _pid(a); return dict(_image=R.scope_png(_load(pid), H.pdir(pid), float(a["time"])), _mime="image/png", text="Gora: histogram RGB, dol: waveform (jasnosc 0-100% od dolu).")

# ------------------------------------------------------------------ podglad i eksport
@tool("render_frame", "Renderuje jedna klatke z efektami (look, napisy, grafiki) i zwraca obraz. Uzywaj do sprawdzenia efektu zmian.",
      dict(time=N("Czas na osi (s)"), mode=S("fx = z efektami, mask = maska osoby, before = bez looku", enum=["fx", "mask", "before"]), width=I("Szerokosc (domyslnie 432)"), project_id=PID), ["time"])
def t_frame(a):
    pid = _pid(a); P = _load(pid); mode = a.get("mode", "fx")
    jpg, note = R.preview_frame(P, H.pdir(pid), float(a["time"]), mode == "mask", mode == "before", int(max(240, min(1080, a.get("width") or 432))))
    return dict(_image=jpg, text=f"Klatka t={float(a['time']):.2f}s" + (f" · {note}" if note else ""))

@tool("export_video", "Eksportuje film (MP4/MOV albo sam dzwiek MP3/WAV) do folderu Wideo/FancyEdit. Tylko na wyrazna prosbe uzytkownika. Zwraca job_id(s).",
      dict(presets=A("Formaty: " + ", ".join(R.EXPORTS), dict(type="string", enum=list(R.EXPORTS))), start=N("Zakres od (s)"), end=N("Zakres do (s)"),
           custom=O("Dla presetu 'custom': w, h, fps, crf, codec (h264/h265/prores)"), project_id=PID))
def t_export(a):
    pid = _pid(a)
    if a.get("custom"):
        with edit(a) as (pid, P): _merge(P.setdefault("export", {}).setdefault("custom", {}), a["custom"], ["w", "h", "fps", "crf", "codec"], "custom")
    P = _load(pid); bad = [p for p in a.get("presets") or [] if p not in R.EXPORTS]
    if bad: raise ToolError(f"Nieznane formaty: {bad}")
    rng = [float(a.get("start") or 0), float(a.get("end") or R.plan_json(P)["total"])] if a.get("start") is not None or a.get("end") is not None else None
    return dict(jobs=H.start_render(pid, P, a.get("presets") or ["reels"], False, rng), folder=H.EXPORT)

@tool("export_subtitles", "Zapisuje napisy do pliku SRT albo VTT w folderze eksportu.", dict(format=S("srt/vtt", enum=["srt", "vtt"]), project_id=PID))
def t_srt(a):
    pid = _pid(a); P = _load(pid); fmt = a.get("format", "srt"); path = os.path.join(H.EXPORT, f"{H.safe(os.path.splitext(P.get('name', 'film'))[0])}.{fmt}")
    with open(path, "w", encoding="utf-8") as f: f.write(R.srt(P, 30, fmt == "vtt"))
    return dict(ok=True, path=path)

# ------------------------------------------------------------------ JSON-RPC
def _content(res):
    if isinstance(res, dict) and "_image" in res:
        import base64
        return [dict(type="image", data=base64.b64encode(res["_image"]).decode(), mimeType=res.get("_mime", "image/jpeg")), dict(type="text", text=res.get("text", ""))]
    return [dict(type="text", text=res if isinstance(res, str) else json.dumps(res, ensure_ascii=False, default=str))]

def call(name, args):
    t = TOOLS.get(name)
    if not t: return dict(content=[dict(type="text", text=f"Nieznane narzedzie {name}")], isError=True)
    try: return dict(content=_content(t["fn"](args or {})))
    except ToolError as e: return dict(content=[dict(type="text", text=str(e))], isError=True)
    except Exception as e:
        import traceback; traceback.print_exc(); return dict(content=[dict(type="text", text=f"{type(e).__name__}: {e}")], isError=True)

def handle(msg):
    if not isinstance(msg, dict): return dict(jsonrpc="2.0", id=None, error=dict(code=-32600, message="Invalid Request"))
    mid, m, p = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None: return None   # notyfikacja (np. notifications/initialized)
    if m == "initialize":
        v = p.get("protocolVersion")
        res = dict(protocolVersion=v if v in PROTOCOLS else PROTOCOLS[0], capabilities=dict(tools=dict(listChanged=False)),
                   serverInfo=dict(name="fancyedit", title="FancyEdit Studio", version=H.VERSION if H else "3"), instructions=INSTRUCTIONS)
    elif m == "ping": res = {}
    elif m == "tools/list": res = dict(tools=[{k: t[k] for k in ("name", "description", "inputSchema")} for t in TOOLS.values()])
    elif m == "tools/call": res = call(p.get("name"), p.get("arguments"))
    else: return dict(jsonrpc="2.0", id=mid, error=dict(code=-32601, message=f"Method not found: {m}"))
    return dict(jsonrpc="2.0", id=mid, result=res)

def register(app, host):
    global H; H = host
    @app.route("/mcp", methods=["GET", "POST", "DELETE"])
    def mcp_endpoint():
        if request.method != "POST": return Response(status=405, headers={"Allow": "POST"})
        body = request.get_json(force=True, silent=True)
        if body is None: return jsonify(jsonrpc="2.0", id=None, error=dict(code=-32700, message="Parse error")), 400
        out = [r for r in map(handle, body) if r] if isinstance(body, list) else handle(body)
        if not out: return Response(status=202)
        return jsonify(out)
