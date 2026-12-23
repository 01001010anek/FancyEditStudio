"""FancyEdit Studio 4 - serwer lokalny + okno aplikacji. Obraz i dźwięk składa okno (static/js), tu są pliki, ffmpeg, Whisper i most do Claude Code."""
import os, sys, json, uuid, threading, queue, shutil, socket, traceback, webbrowser, time, re, subprocess, hashlib, mimetypes
for _e, _t in {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".wasm": "application/wasm", ".woff2": "font/woff2", ".json": "application/json"}.items(): mimetypes.add_type(_t, _e)   # rejestr Windows potrafi podać .js jako text/plain i okno zostaje puste
FROZEN = getattr(sys, "frozen", False)
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
EXE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
os.environ["PATH"] = EXE_DIR+os.pathsep+os.path.join(EXE_DIR, "ffmpeg")+os.pathsep+os.environ.get("PATH", "")
HOME = os.environ.get("FANCYEDIT_HOME") or os.path.expanduser("~"); USER = os.path.join(HOME, "FancyEditStudio"); os.makedirs(USER, exist_ok=True)
if FROZEN: sys.stdout = sys.stderr = open(os.path.join(USER, "log.txt"), "a", encoding="utf-8", buffering=1)
def crash(msg):
    try: open(os.path.join(USER, "log.txt"), "a", encoding="utf-8").write("\n[START] "+msg+"\n")
    except Exception: pass
    if os.name == "nt":
        try: import ctypes; ctypes.windll.user32.MessageBoxW(0, "FancyEdit nie wystartował:\n\n"+msg[-900:]+"\n\nPełny log: "+os.path.join(USER, "log.txt"), "FancyEdit Studio", 0x10)
        except Exception: pass
    else: print(msg, file=sys.stderr)
    sys.exit(1)
try:
    from flask import Flask, request, jsonify, send_file, send_from_directory, abort, Response
    import fe_media as M, fe_speech, fe_mcp, fe_claude, fe_v3
except Exception: crash(traceback.format_exc())

VERSION = "4.0"
PROJ = os.path.join(USER, "projects4"); MODELS = os.path.join(USER, "models"); ASSETS = os.path.join(USER, "assets")
for d in (PROJ, MODELS, ASSETS): os.makedirs(d, exist_ok=True)
fe_speech.MODELS = MODELS
_V = os.path.join(HOME, "Videos"); EXPORT_DEF = os.path.join(_V, "FancyEdit") if os.path.isdir(_V) else os.path.join(USER, "exports")
app = Flask(__name__, static_folder=os.path.join(HERE, "static"), static_url_path="/static"); app.json.sort_keys = False; app.json.ensure_ascii = False

def wjson(path, obj):   # zapis atomowy
    tmp = f"{path}.{uuid.uuid4().hex[:6]}.tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False)
    for k in range(6):
        try: os.replace(tmp, path); return
        except PermissionError:   # Windows: plik chwilowo zajęty (antywirus, indeksowanie)
            if k == 5: raise
            time.sleep(.05*(k+1))
def rjson(path, d=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return d
SET = os.path.join(USER, "settings.json"); SET0 = dict(export_dir="", speech="small", lang="pl", accel="auto", keep4k=False, dict=[], colors=["#ffffff", "#0b0b0c", "#f2542d", "#ffd84d", "#2e6f5e", "#31559c"], recent={})
def settings(): return {**SET0, **(rjson(SET, {}) or {})}
def export_dir():
    d = settings()["export_dir"] or EXPORT_DEF
    try: os.makedirs(d, exist_ok=True); return d
    except OSError: os.makedirs(EXPORT_DEF, exist_ok=True); return EXPORT_DEF
def safe(n): return (re.sub(r"[^\w.\- ]", "_", n or "film").strip(" .")[:60]) or "film"
def pdir(pid):
    d = os.path.join(PROJ, re.sub(r"[^a-z0-9]", "", pid.lower())); 
    if not os.path.isfile(os.path.join(d, "project.json")): abort(404)
    return d
def reveal_path(p):
    try:
        if os.name == "nt": subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
        elif sys.platform == "darwin": subprocess.Popen(["open", "-R", p])
        else: subprocess.Popen(["xdg-open", os.path.dirname(p)])
    except Exception: traceback.print_exc()

@app.before_request
def guard():   # DNS rebinding i zapytania z obcych stron
    if (request.host or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"): abort(403)
    o = request.headers.get("Origin")
    if o and o.rstrip("/") != request.host_url.rstrip("/"): abort(403)
@app.after_request
def nocache(r):
    if request.path.startswith("/static/js") or request.path == "/": r.headers["Cache-Control"] = "no-cache"
    return r
@app.errorhandler(Exception)
def oops(e):
    code = getattr(e, "code", 500); code = code if isinstance(code, int) else 500
    if code == 500: traceback.print_exc()
    msg = str(e) if isinstance(e, (RuntimeError, ValueError)) else M.err_text(e) if isinstance(e, subprocess.CalledProcessError) else getattr(e, "description", None) or f"{type(e).__name__}: {e}"
    return jsonify(error=msg), code

# ------------------------------------------------------------------ zdarzenia dla okien (SSE)
CL, CLL = {}, threading.Lock()   # id okna -> kolejka; ostatnie okno wykonuje polecenia Claude
def emit(ev, cid=None):
    with CLL: qs = [CL[cid]] if cid in CL else list(CL.values()) if cid is None else []
    for q in qs: q.put(ev)
@app.get("/api/events")
def events():
    cid = request.args.get("id") or uuid.uuid4().hex[:8]; q = queue.Queue()
    with CLL: CL.pop(cid, None); CL[cid] = q
    def gen():
        try:
            yield "retry: 1000\n\n"
            for j in list(JOBS.values()):
                if j["state"] in ("queued", "run"): yield "data: "+json.dumps(dict(type="job", job=pub(j)), ensure_ascii=False)+"\n\n"
            while True:
                try: ev = q.get(timeout=15); yield "data: "+json.dumps(ev, ensure_ascii=False)+"\n\n"
                except queue.Empty: yield ": ping\n\n"
        finally:
            with CLL:
                if CL.get(cid) is q: CL.pop(cid)
    return Response(gen(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

# ------------------------------------------------------------------ zadania w tle
JOBS, Q, QS = {}, queue.Queue(), queue.Queue()
def pub(j): return {k: v for k, v in j.items() if k not in ("cancel", "last")}
def submit(kind, title, fn, **meta):
    jid = uuid.uuid4().hex[:10]; j = JOBS[jid] = dict(id=jid, kind=kind, title=title, state="queued", p=0.0, msg="", res=None, cancel=False, t=time.time(), last=0, **meta)
    for o in sorted((x for x in JOBS.values() if x["state"] not in ("queued", "run")), key=lambda x: x["t"])[:-60]: JOBS.pop(o["id"], None)
    emit(dict(type="job", job=pub(j)))
    if kind == "claude": threading.Thread(target=run_job, args=(jid, fn), daemon=True).start()
    else: (QS if kind == "speech" else Q).put((jid, fn))
    return jid
def run_job(jid, fn):
    j = JOBS.get(jid)
    if not j: return
    def cb(p, msg=None):
        j["p"] = round(float(p), 4); j["msg"] = msg if msg is not None else j["msg"]
        if time.time()-j["last"] > .2: j["last"] = time.time(); emit(dict(type="job", job=pub(j)))
    try:
        if j["cancel"]: raise RuntimeError("anulowano")
        j["state"] = "run"; j["res"] = fn(cb, lambda: j["cancel"]); j["p"], j["state"] = 1.0, "done"
    except Exception as e:
        j["state"] = "canceled" if j["cancel"] else "error"; j["msg"] = "" if j["cancel"] else M.err_text(e)
        if not j["cancel"]: traceback.print_exc()
    emit(dict(type="job", job=pub(j)))
def worker(q):
    while True: run_job(*q.get())
for q_ in [Q]*max(2, min(3, (os.cpu_count() or 4)//2))+[QS]: threading.Thread(target=worker, args=(q_,), daemon=True).start()
@app.get("/api/jobs")
def jobs(): return jsonify([pub(j) for j in JOBS.values()])
@app.post("/api/jobs/<jid>/cancel")
def job_cancel(jid):
    if jid in JOBS: JOBS[jid]["cancel"] = True
    return jsonify(ok=True)

# ------------------------------------------------------------------ strona, ustawienia, zasoby użytkownika
@app.get("/")
def index(): return send_from_directory(os.path.join(HERE, "static"), "index.html")
@app.get("/assets/<path:n>")
def assets(n): return send_from_directory(os.path.join(HERE, "assets"), n)
def user_assets():
    out = dict(fonts=[], luts=[], logos=[])
    for f in sorted(os.listdir(ASSETS)):
        e = os.path.splitext(f)[1].lower(); k = "fonts" if e in (".ttf", ".otf", ".woff2") else "luts" if e == ".cube" else "logos" if e in M.IMG_EXT else None
        if k: out[k].append(f)
    return out
@app.get("/api/state")
def state(): return jsonify(version=VERSION, ffmpeg=bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), settings=settings(), export_dir=export_dir(), speech=fe_speech.status(), assets=user_assets(), mcp=request.host_url.rstrip("/")+"/mcp", encoders=M._HW or {})
@app.post("/api/settings")
def set_settings():
    s = settings(); s.update({k: v for k, v in (request.get_json() or {}).items() if k in SET0}); wjson(SET, s); return jsonify(settings=s, export_dir=export_dir())
@app.post("/api/assets")
def asset_up():
    f = request.files["file"]; e = os.path.splitext(f.filename)[1].lower()
    if e not in (".ttf", ".otf", ".woff2", ".cube") and e not in M.IMG_EXT: raise ValueError("Obsługiwane: czcionki TTF/OTF/WOFF2, LUT .cube i obrazy (logo).")
    n = safe(os.path.basename(f.filename)); f.save(os.path.join(ASSETS, n)); return jsonify(name=n, assets=user_assets())
@app.get("/api/assets/<name>")
def asset_get(name): return send_from_directory(ASSETS, name)
@app.delete("/api/assets/<name>")
def asset_del(name):
    p = os.path.join(ASSETS, os.path.basename(name)); os.path.isfile(p) and os.remove(p); return jsonify(assets=user_assets())
@app.delete("/api/speech/<mid>")
def speech_del(mid): fe_speech.remove(mid); return jsonify(speech=fe_speech.status())
@app.post("/api/reveal")
def reveal():
    p = os.path.abspath(request.get_json()["path"])
    if not os.path.exists(p): raise ValueError("Tego pliku już nie ma.")
    reveal_path(p); return jsonify(ok=True)

# ------------------------------------------------------------------ projekty
LOCK = threading.RLock()
def new_pid():
    pid = uuid.uuid4().hex[:8]; d = os.path.join(PROJ, pid); os.makedirs(os.path.join(d, "media")); return pid, d
def pload(pid): return rjson(os.path.join(pdir(pid), "project.json")) or abort(404)
def backup(d, every=120, keep=15):
    bd = os.path.join(d, "backups"); os.makedirs(bd, exist_ok=True); fs = sorted(os.listdir(bd))
    if fs and time.time()-os.path.getmtime(os.path.join(bd, fs[-1])) < every: return
    shutil.copyfile(os.path.join(d, "project.json"), os.path.join(bd, time.strftime("%Y%m%d_%H%M%S.json")))
    for f in fs[:-keep]: os.remove(os.path.join(bd, f))
@app.get("/api/projects")
def projects():
    out = []
    for pid in os.listdir(PROJ):
        f = os.path.join(PROJ, pid, "project.json"); P = rjson(f)
        if P: out.append(dict(id=pid, name=P.get("name"), canvas=P.get("canvas"), t=os.path.getmtime(f), dur=round(max([c["t"]+c["dur"] for c in P.get("clips", [])] or [0]), 2), clips=len(P.get("clips", [])), thumb=os.path.exists(os.path.join(PROJ, pid, "thumb.jpg"))))
    return jsonify(projects=sorted(out, key=lambda p: -p["t"]), v3=fe_v3.found(USER))
@app.post("/api/projects")
def p_new():
    P = request.get_json(); pid, d = new_pid(); P.update(id=pid, rev=1); wjson(os.path.join(d, "project.json"), P); return jsonify(P)
@app.get("/api/projects/<pid>")
def p_get(pid): return jsonify(pload(pid))
@app.put("/api/projects/<pid>")
def p_put(pid):
    P = request.get_json(); d = pdir(pid)
    with LOCK:
        rev = int((rjson(os.path.join(d, "project.json")) or {}).get("rev") or 0)
        if int(P.get("rev") or 0) != rev: return jsonify(conflict=True, rev=rev), 409   # drugi egzemplarz okna zapisał nowszą wersję
        try: backup(d)
        except OSError: traceback.print_exc()
        P.update(id=pid, rev=rev+1); wjson(os.path.join(d, "project.json"), P)
    return jsonify(rev=rev+1)
@app.delete("/api/projects/<pid>")
def p_del(pid): shutil.rmtree(pdir(pid), ignore_errors=True); return jsonify(ok=True)
@app.post("/api/projects/<pid>/duplicate")
def p_dup(pid):
    src = pdir(pid); nid = uuid.uuid4().hex[:8]; dst = os.path.join(PROJ, nid); shutil.copytree(src, dst, ignore=shutil.ignore_patterns("backups", "claude_chat.json", "*.tmp", "*.part*"))
    P = rjson(os.path.join(dst, "project.json")); P.update(id=nid, name=(P.get("name") or "Projekt")+" (kopia)"); wjson(os.path.join(dst, "project.json"), P); return jsonify(id=nid)
@app.post("/api/projects/<pid>/thumb")
def p_thumb(pid): open(os.path.join(pdir(pid), "thumb.jpg"), "wb").write(request.get_data()); return jsonify(ok=True)
@app.get("/api/projects/<pid>/thumb")
def p_thumb_get(pid): return send_from_directory(pdir(pid), "thumb.jpg", max_age=0)
@app.get("/api/projects/<pid>/backups")
def p_bk(pid): bd = os.path.join(pdir(pid), "backups"); return jsonify(sorted(os.listdir(bd), reverse=True) if os.path.isdir(bd) else [])
@app.get("/api/projects/<pid>/backups/<name>")
def p_bk_get(pid, name): return jsonify(rjson(os.path.join(pdir(pid), "backups", os.path.basename(name))) or abort(404))
@app.post("/api/v3/<old>")
def v3_import(old):
    P, files = fe_v3.convert(USER, old, M.probe); pid, d = new_pid()
    for mid, src in files.items(): reg_put(d, mid, dict(src=src))
    P.update(id=pid, rev=1); wjson(os.path.join(d, "project.json"), P); return jsonify(id=pid, prepare=list(files))

# ------------------------------------------------------------------ media: rejestr plików projektu (media.json), kopia do montażu, dźwięk
RL = threading.RLock()
def reg(d): return rjson(os.path.join(d, "media.json"), {}) or {}
def reg_put(d, mid, upd):
    with RL: r = reg(d); r[mid] = {**r.get(mid, {}), **upd}; wjson(os.path.join(d, "media.json"), r); return r[mid]
def src_of(d, mid):
    e = reg(d).get(mid) or abort(404); p = e["src"] if os.path.isabs(e["src"]) else os.path.join(d, "media", e["src"])
    if not os.path.exists(p): raise RuntimeError(f"Nie ma pliku źródłowego: {p}. Przenieś go z powrotem albo zaimportuj ponownie.")
    return p
def sfx_path(mid): b = os.path.join(HERE, "static", "sfx", os.path.basename(mid[4:])); return b+(".wav" if os.path.exists(b+".wav") else ".flac")
def pcm_of(pid, mid, speed=1.0, dn="", eq=""):
    d = pdir(pid); cd = os.path.join(d, "media"); src = sfx_path(mid) if mid.startswith("sfx-") else src_of(d, mid); return M.pcm(src, cd, re.sub(r"[^\w-]", "", mid), speed, dn, eq)
def prepare(d, mid, name, cb, cancel):
    """Analiza + (gdy trzeba) kopia do montażu + PCM + miniatury. Zwraca wpis media dla projektu."""
    src = src_of(d, mid); kind = M.kind_of(src); md = os.path.join(d, "media"); cb(.02, "Czytam plik…")
    if kind == "image": reg_put(d, mid, dict(play="")); return dict(id=mid, kind="image", name=name)   # wymiary zna przeglądarka
    try: i = M.probe(src)
    except subprocess.CalledProcessError as e: raise RuntimeError(f"Nie da się odczytać pliku „{name}”: {M.err_text(e)}")
    if kind == "video" and not i["video"]: kind = "audio"
    if not i["dur"]: raise RuntimeError(f"Plik „{name}” nie ma czasu trwania (uszkodzony albo pusty).")
    m = dict(id=mid, kind=kind, name=name, dur=i["dur"], audio=i["audio"])
    if kind == "video":
        m.update(w=i["w"], h=i["h"], fps=i["fps"]); lim = 3840 if settings()["keep4k"] else 1920
        if M.direct_ok(src, i, lim): reg_put(d, mid, dict(play=""))
        else:
            fn = f"e_{mid}.mp4"; m["w"], m["h"] = M.make_edit_copy(src, os.path.join(md, fn), i, lim, lambda p: cb(.05+.75*p, f"Przygotowuję do montażu… {int(p*100)}%"), cancel); reg_put(d, mid, dict(play=fn)); m["prepared"] = True
        cb(.82, "Miniatury…"); play = os.path.join(md, f"e_{mid}.mp4") if m.get("prepared") else src
        try: m["thumbs"] = M.thumbs(play, os.path.join(md, f"t_{mid}.jpg"), i["dur"], m["w"], m["h"])
        except Exception: traceback.print_exc()
    if i["audio"]: cb(.9, "Dźwięk…"); pk = M.peaks(M.pcm(src, md, mid)); m["silent"] = max(pk, default=0) < 9   # poniżej ok. -58 dB: ścieżka jest, ale pusta
    return m
def start_import(pid, name, src=None, save=None, mid=None):
    d = pdir(pid); mid = mid or "m"+uuid.uuid4().hex[:7]; name = os.path.basename(name)
    if not M.kind_of(name): raise ValueError(f"Nieobsługiwany typ pliku: {name}")
    if save: fn = mid+os.path.splitext(name)[1].lower(); save(os.path.join(d, "media", fn)); reg_put(d, mid, dict(src=fn))
    elif src: reg_put(d, mid, dict(src=os.path.abspath(src)))
    return mid, submit("import", name, lambda cb, c: prepare(d, mid, name, cb, c), pid=pid, mid=mid)
@app.post("/api/media/<pid>")
def m_add(pid):
    if request.files: f = request.files["file"]; mid, jid = start_import(pid, f.filename, save=f.save)
    else:
        p = os.path.expanduser((request.get_json() or {}).get("path") or "")
        if not os.path.isfile(p): raise ValueError(f"Nie ma pliku: {p}")
        mid, jid = start_import(pid, p, src=p)
    return jsonify(mid=mid, job=jid)
@app.post("/api/media/<pid>/<mid>/prepare")
def m_prep(pid, mid): a = request.get_json() or {}; return jsonify(mid=mid, job=start_import(pid, a.get("name") or src_of(pdir(pid), mid), mid=mid)[1])
@app.get("/api/media/<pid>/<mid>")
def m_get(pid, mid):
    d = pdir(pid); e = reg(d).get(mid) or abort(404); p = os.path.join(d, "media", e["play"]) if e.get("play") else src_of(d, mid); return send_file(p, conditional=True, max_age=0)
@app.get("/api/media/<pid>/<mid>/thumbs")
def m_thumbs(pid, mid): return send_from_directory(os.path.join(pdir(pid), "media"), f"t_{os.path.basename(mid)}.jpg", max_age=86400)
@app.get("/api/audio/<pid>/<mid>")
def a_get(pid, mid): a = request.args; return send_file(pcm_of(pid, mid, float(a.get("speed") or 1), a.get("dn", ""), a.get("eq", "")), mimetype="application/octet-stream", conditional=True, max_age=0)
@app.get("/api/audio/<pid>/<mid>/peaks")
def a_peaks(pid, mid): return Response(M.peaks(pcm_of(pid, mid)), mimetype="application/octet-stream", headers={"Cache-Control": "max-age=86400"})
@app.get("/api/audio/<pid>/<mid>/silence")
def a_sil(pid, mid): return jsonify(M.silence(pcm_of(pid, mid, dn="light"), float(request.args.get("sens") or .5)))
@app.get("/api/audio/<pid>/<mid>/beats")
def a_beats(pid, mid): return jsonify(M.beats(pcm_of(pid, mid)))
@app.post("/api/transcribe/<pid>/<mid>")
def transcribe(pid, mid):
    a = request.get_json() or {}; s = settings(); size, lang = a.get("size") or s["speech"], a.get("lang") or s["lang"]
    return jsonify(job=submit("speech", "Transkrypcja", lambda cb, c: fe_speech.transcribe(pcm_of(pid, mid), size, lang, s["dict"], cb, c), pid=pid, mid=mid))
@app.post("/api/text")
def save_text():
    a = request.get_json(); e = a.get("ext") if a.get("ext") in ("srt", "vtt", "txt") else "txt"; p = uniq(os.path.join(export_dir(), f"{safe(a.get('name'))}.{e}"))
    with open(p, "w", encoding="utf-8") as f: f.write(a["text"])
    return jsonify(path=p)

# ------------------------------------------------------------------ eksport: okno wysyła gotowe klatki i miks, tu koduje ffmpeg
EXP = {}
def uniq(p):
    b, e = os.path.splitext(p); n = 2
    while os.path.exists(p): p = f"{b} ({n}){e}"; n += 1
    return p
@app.post("/api/export")
def x_start():
    s = request.get_json(); ext = {"prores": ".mov", "prores4444": ".mov", "gif": ".gif", "mp3": ".mp3", "wav": ".wav"}.get(s["codec"], ".mp4"); eid = uuid.uuid4().hex[:10]
    for k in ("w", "h", "fps"): s[k] = int(s.get(k) or 0)
    for k, e in list(EXP.items()):   # okno zamknięte albo przeładowane w trakcie eksportu zostawiało wiszący ffmpeg
        if time.time()-e.last > 120: EXP.pop(k, None); e.close()
    EXP[eid] = M.Export({**s, "accel": settings()["accel"]}, uniq(os.path.join(export_dir(), safe(s.get("name"))+ext)), os.path.join(USER, f"_exp_{eid}")); return jsonify(id=eid)
def exp(eid): return EXP.get(eid) or abort(404)
@app.post("/api/export/<eid>/audio")
def x_audio(eid): exp(eid).audio(request.get_data()); return jsonify(ok=True)
@app.post("/api/export/<eid>/frames")
def x_frames(eid): exp(eid).frames(request.get_data(cache=False)); return "", 204
@app.post("/api/export/<eid>/finish")
def x_fin(eid):
    try: return jsonify(exp(eid).finish())
    finally: EXP.pop(eid, None)
@app.post("/api/export/<eid>/cancel")
def x_cancel(eid):
    e = EXP.pop(eid, None); e and e.close(); return jsonify(ok=True)
@app.post("/api/still")
def still():
    p = uniq(os.path.join(export_dir(), safe(request.args.get("name"))+".png")); open(p, "wb").write(request.get_data()); return jsonify(path=p)

# ------------------------------------------------------------------ Claude Code: narzędzia wykonuje otwarte okno (te same funkcje co UI, więc działa podgląd i Ctrl+Z)
WAIT = {}
def ui_call(name, args, timeout=170):
    with CLL: cid = next(reversed(CL), None)
    if not cid: raise RuntimeError("Okno FancyEdit nie jest otwarte. Otwórz aplikację i spróbuj ponownie.")
    rid = uuid.uuid4().hex[:10]; w = WAIT[rid] = dict(ev=threading.Event(), res=None); emit(dict(type="tool", rid=rid, name=name, args=args), cid)
    try:
        if not w["ev"].wait(timeout): raise RuntimeError("Okno edytora nie odpowiedziało na czas.")
        return w["res"]
    finally: WAIT.pop(rid, None)
@app.post("/api/tool/<rid>")
def tool_reply(rid):
    w = WAIT.get(rid)
    if w: w["res"] = request.get_json(); w["ev"].set()
    return jsonify(ok=bool(w))
fe_mcp.register(app, ui_call, VERSION, os.path.join(HERE, "static", "tools.json"))
def mcp_url(): return request.host_url.rstrip("/")+"/mcp"
@app.get("/api/claude")
def cl_status(): return jsonify(fe_claude.status(mcp_url()))
@app.get("/api/claude/<pid>")
def cl_chat(pid): return jsonify(fe_claude.chat(pdir(pid)))
@app.post("/api/claude/<pid>")
def cl_send(pid):
    a = request.get_json() or {}; text = (a.get("text") or "").strip(); d = pdir(pid); url = mcp_url()
    if not text: raise ValueError("Puste polecenie.")
    return jsonify(job=submit("claude", text[:60], lambda cb, c: fe_claude.run(d, pid, text, url, a.get("model") or "", cb, c, lambda: emit(dict(type="chat", pid=pid))), pid=pid))
@app.delete("/api/claude/<pid>")
def cl_reset(pid): fe_claude.reset(pdir(pid)); return jsonify(ok=True)

# ------------------------------------------------------------------ start
class Api:
    """Funkcje systemowe dla okna (window.pywebview.api): prawdziwe okno wyboru plików, bez kopiowania dużych nagrań."""
    def pick(self, kind="media"):
        import webview
        t = {"media": ("Wideo, zdjęcia, dźwięk ("+";".join("*"+e for e in sorted(M.VIDEO_EXT | M.IMG_EXT | M.AUD_EXT))+")",)}.get(kind, ()); r = webview.windows[0].create_file_dialog(webview.OPEN_DIALOG, allow_multiple=True, file_types=t+("Wszystkie pliki (*.*)",)); return list(r or [])
    def folder(self):
        import webview
        r = webview.windows[0].create_file_dialog(webview.FOLDER_DIALOG); return (r[0] if isinstance(r, (list, tuple)) else r) if r else None
def free_port(p=8765):
    for q_ in range(p, p+50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", q_)) != 0: return q_
    return p
def edge_app(url):
    """Zapas, gdy w systemie nie ma WebView2: to samo okno jako aplikacja Edge. Zwraca False, jeśli nie ma też Edge."""
    if os.name != "nt": return False
    for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        p = os.path.join(os.environ.get(v) or "", "Microsoft", "Edge", "Application", "msedge.exe")
        if os.path.isfile(p): subprocess.Popen([p, "--app="+url, "--user-data-dir="+os.path.join(USER, "edge"), "--no-first-run", "--window-size=1600,960"]).wait(); return True
    return False
def main():
    from werkzeug.serving import make_server, WSGIRequestHandler
    class HQ(WSGIRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_request(self, *a): pass
    try:
        port = int(os.environ.get("FANCYEDIT_PORT") or free_port()); srv = make_server("127.0.0.1", port, app, threaded=True, request_handler=HQ); srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except Exception: crash("Nie udało się uruchomić serwera lokalnego:\n"+traceback.format_exc())
    url = f"http://127.0.0.1:{port}"; threading.Thread(target=M.encoders, daemon=True).start()
    try: open(os.path.join(USER, "port.txt"), "w").write(str(port))
    except OSError: pass
    print(f"FancyEdit Studio {VERSION} działa na {url} · MCP: {url}/mcp", flush=True)
    if "--server" in sys.argv: threading.Event().wait()   # testy: sam serwer, bez okna
    try:
        import webview
        if os.name == "nt":
            from webview.platforms import winforms
            if winforms.renderer != "edgechromium": raise RuntimeError("brak WebView2 (okno dostałoby silnik Internet Explorera)")
        webview.settings["ALLOW_DOWNLOADS"] = True
        if os.environ.get("FANCYEDIT_DEBUG_PORT"): webview.settings["REMOTE_DEBUGGING_PORT"] = int(os.environ["FANCYEDIT_DEBUG_PORT"])   # test okna w CI
        webview.create_window("FancyEdit Studio", url, js_api=Api(), width=1600, height=960, min_size=(1100, 700), background_color="#141415")
        webview.start(private_mode=False, storage_path=os.path.join(USER, "webview"))
    except Exception:
        print("Okno aplikacji niedostępne, otwieram przeglądarkę:\n"+traceback.format_exc(), flush=True)
        if edge_app(url): return
        webbrowser.open(url)
        try: threading.Event().wait()
        except KeyboardInterrupt: pass
if __name__ == "__main__": main()
