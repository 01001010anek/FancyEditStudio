"""FancyEdit Studio 3.1 - serwer lokalny + okno aplikacji + serwer MCP dla Claude Code."""
import os, sys, json, uuid, threading, queue, shutil, socket, traceback, webbrowser, time, io
FROZEN = getattr(sys, "frozen", False)
if len(sys.argv) > 2 and sys.argv[1] == "--render-chunk":   # proces roboczy renderu rownoleglego (bez serwera i okna)
    if FROZEN: os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.path.join(os.path.dirname(sys.executable), "ffmpeg") + os.pathsep + os.environ.get("PATH", "")
    if sys.stdout is None: sys.stdout = sys.stderr = open(os.devnull, "w")
    import fe_worker; fe_worker.main(sys.argv[2]); sys.exit(0)
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
EXE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
os.environ["PATH"] = EXE_DIR + os.pathsep + os.path.join(EXE_DIR, "ffmpeg") + os.pathsep + os.environ.get("PATH", "")
USER = os.path.join(os.path.expanduser("~"), "FancyEditStudio"); os.makedirs(USER, exist_ok=True)
if FROZEN: sys.stdout = sys.stderr = open(os.path.join(USER, "log.txt"), "a", encoding="utf-8")
def crash(msg):
    try: open(os.path.join(USER, "log.txt"), "a", encoding="utf-8").write("\n[START] "+msg+"\n")
    except Exception: pass
    print(msg, file=sys.__stderr__ if sys.__stderr__ else sys.stderr)
    if os.name == "nt":
        try:
            import ctypes; ctypes.windll.user32.MessageBoxW(0, "FancyEdit nie wystartował:\n\n"+msg[-900:]+"\n\nPełny log: "+os.path.join(USER, "log.txt"), "FancyEdit Studio", 0x10)
        except Exception: pass
    sys.exit(1)
try:
    from flask import Flask, request, jsonify, send_file, send_from_directory, abort, Response
    import fe_core, fe_models, fe_seg, fe_render as R, fe_tpl, fe_mcp, fe_claude, fe_face
except Exception:
    import traceback; crash(traceback.format_exc())

PROJ = os.path.join(USER, "projects"); os.makedirs(PROJ, exist_ok=True); VERSION = "3.1"
_V = os.path.join(os.path.expanduser("~"), "Videos")
EXPORT = os.path.join(_V, "FancyEdit") if os.path.isdir(_V) else os.path.join(USER, "exports"); os.makedirs(EXPORT, exist_ok=True)
import re
def safe(n): return (re.sub(r"[^\w.\- ]", "_", n or "film").strip().replace(" ", "_")[:60]) or "film"
def reveal_path(path):
    import subprocess
    try:
        if os.name == "nt": subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin": subprocess.Popen(["open", "-R", path])
        else: subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception: traceback.print_exc()
app = Flask(__name__, static_folder=os.path.join(HERE, "static"), static_url_path="/static")
def pdir(pid):
    d = os.path.join(PROJ, os.path.basename(pid))
    if not os.path.isdir(d): abort(404)
    return d
# ------------------------------------------------------------------ zapis projektu: atomowo, z wersja (rev) i kopiami zapasowymi
LOCK = threading.RLock(); REV, ORIGIN, LASTBAK = {}, {}, {}
ACTIVE = dict(pid=None, by="ui")   # projekt otwarty w oknie (domyslny dla Claude Code)
def jload(pid):
    with open(os.path.join(pdir(pid), "project.json"), encoding="utf-8") as f: P = json.load(f)
    REV.setdefault(pid, int(P.get("rev") or 0)); return P
def backup(pid, fp, every=90, keep=12):
    if time.time()-LASTBAK.get(pid, 0) < every: return
    LASTBAK[pid] = time.time(); bd = os.path.join(os.path.dirname(fp), "backups"); os.makedirs(bd, exist_ok=True)
    shutil.copy2(fp, os.path.join(bd, time.strftime("project_%Y%m%d_%H%M%S.json")))
    for old in sorted(os.listdir(bd))[:-keep]:
        try: os.remove(os.path.join(bd, old))
        except OSError: pass
def jsave(pid, P, origin="ui"):
    """Zapis atomowy (tmp + replace), zwieksza rev; origin = kto zmienil (ui / claude / job)."""
    fp = os.path.join(pdir(pid), "project.json")
    with LOCK:
        rev = max(REV.get(pid, 0), int(P.get("rev") or 0))+1; P["rev"] = rev; P["id"] = pid
        with open(fp+".tmp", "w", encoding="utf-8") as f: json.dump(P, f, ensure_ascii=False)
        os.replace(fp+".tmp", fp); REV[pid] = rev; ORIGIN[pid] = origin
        try: backup(pid, fp)
        except Exception: traceback.print_exc()
    return rev
def P_of(a, pid): return a.get("project") or jload(pid)
def modify(pid, fn, origin="job"):
    """Bezpieczna zmiana projektu z watku zadania (np. transkrypcja zlecona przez Claude)."""
    with LOCK: P = jload(pid); r = fn(P); jsave(pid, P, origin); return r

# ------------------------------------------------------------------ ochrona serwera lokalnego (DNS rebinding / zapytania z obcych stron)
@app.before_request
def guard():
    if (request.host or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"): abort(403)
    o = request.headers.get("Origin")
    if o and o.rstrip("/") != request.host_url.rstrip("/"): abort(403)

# ------------------------------------------------------------------ kolejka zadan
JOBS, Q, Q2 = {}, queue.Queue(), queue.Queue()
def submit(kind, title, fn):
    jid = uuid.uuid4().hex[:10]; JOBS[jid] = dict(id=jid, kind=kind, title=title, state="queued", p=0.0, msg="", res=None, note="", cancel=False, t=time.time())
    old = sorted((j for j in JOBS.values() if j["state"] in ("done", "error", "canceled")), key=lambda j: j["t"])
    for j in old[:max(0, len(JOBS)-200)]: JOBS.pop(j["id"], None)
    if kind == "claude": threading.Thread(target=run_job, args=(jid, fn), daemon=True).start()   # asystent nie blokuje kolejki renderu
    else: (Q2 if kind == "preview" else Q).put((jid, fn))
    return jid
def run_job(jid, fn):
    j = JOBS[jid]
    if j["cancel"]: j["state"] = "canceled"; return
    j["state"] = "run"
    def cb(p, msg=None):
        j["p"] = float(p)
        if msg is not None: j["msg"] = msg
    try: j["res"] = fn(cb, lambda: j["cancel"]); j["state"] = "done"; j["p"] = 1.0; j["note"] = fe_seg.eng_note("auto") if j["kind"] in ("render", "mask") else ""
    except Exception as e:
        traceback.print_exc(); j["state"] = "canceled" if j["cancel"] else "error"
        j["msg"] = (getattr(e, "stderr", b"") or b"").decode("utf-8", "ignore")[-300:] or str(e)
def worker(q):
    while True: jid, fn = q.get(); run_job(jid, fn)
WORKERS = max(2, min(4, (os.cpu_count() or 4)//2))
for _ in range(WORKERS): threading.Thread(target=worker, args=(Q,), daemon=True).start()
threading.Thread(target=worker, args=(Q2,), daemon=True).start()
@app.get("/api/jobs")
def jobs(): return jsonify(sorted((j for j in JOBS.values() if j["kind"] != "preview"), key=lambda j: -j["t"])[:40])
@app.get("/api/job/<jid>")
def job(jid): return jsonify(JOBS.get(jid) or dict(state="error", msg="brak zadania"))
@app.post("/api/job/<jid>/cancel")
def jcancel(jid):
    if jid in JOBS: JOBS[jid]["cancel"] = True
    return jsonify(ok=True)

# ------------------------------------------------------------------ strona / info
@app.get("/")
def index(): return send_from_directory(os.path.join(HERE, "static"), "index.html")
@app.get("/assets/<path:n>")
def assets(n): return send_from_directory(os.path.join(HERE, "assets"), n)
@app.get("/api/info")
def info():
    try: import onnxruntime as ort; prov = ort.get_available_providers()
    except Exception: prov = []
    fonts = ["Poppins"]+sorted(f for f in os.listdir(fe_core.FONTS) if f.lower().endswith((".ttf", ".otf")))
    return jsonify(version=VERSION, ffmpeg=bool(shutil.which("ffmpeg")), providers=prov, styles=fe_core.public_styles(), looks=[dict(id=k, name=v["name"], look=v["look"]) for k, v in R.LOOKS.items()],
        templates=fe_tpl.public_templates(), transitions=fe_core.TRANSITIONS, exports=[dict(id=k, **v) for k, v in R.EXPORTS.items()], export_dir=EXPORT, workers=WORKERS, canvas=list(R.CANVAS), fonts=fonts, models_dir=fe_core.MODELS,
        mcp_url=request.host_url.rstrip("/")+"/mcp")

# ------------------------------------------------------------------ projekty
def new_project(name, canvas="9:16"):
    pid = uuid.uuid4().hex[:8]; os.makedirs(os.path.join(PROJ, pid)); canvas = canvas if canvas in R.CANVAS else "9:16"
    P = dict(v=2, id=pid, name=name or "Nowy projekt", canvas=canvas, media={}, seq=[], over=[], music=[], style="studio", look=R.LOOKS["original"]["look"],
             cap=dict(on=True, words=3, y=.74, anim="pop", safe=True, avoid=False, cps=17, shadow=3), key=dict(place="behind"), motion=dict(auto_punch=True, punch=1.06),
             audio=dict(denoise="light", norm=True, duck=True, sfx=True, sfx_vol=.5, gap=0), mask=dict(engine="auto", q="good", edge=0, soft=1, fixes=[]), export=dict(accel="auto"))
    jsave(pid, P); return P
@app.post("/api/project")
def p_new(): a = request.get_json() or {}; P = new_project(a.get("name"), a.get("canvas", "9:16")); ACTIVE.update(pid=P["id"], by="ui"); return jsonify(P)
@app.get("/api/project/<pid>")
def p_get(pid):
    P = jload(pid)
    if request.args.get("ui"): ACTIVE.update(pid=pid, by="ui")
    return jsonify(P)
@app.post("/api/project/<pid>")
def p_set(pid):
    P = request.get_json(); P["id"] = pid
    with LOCK:
        if pid not in REV: jload(pid)
        if int(P.get("rev") or 0) < REV[pid] and ORIGIN.get(pid) not in (None, "ui"):   # ktos inny (Claude / zadanie) zmienil projekt w miedzyczasie
            return jsonify(conflict=True, project=jload(pid), origin=ORIGIN.get(pid))
        rev = jsave(pid, P, "ui")
    ACTIVE.update(pid=pid, by="ui"); return jsonify(ok=True, rev=rev)
@app.get("/api/rev/<pid>")
def p_rev(pid):
    if pid not in REV: jload(pid)
    return jsonify(rev=REV[pid], origin=ORIGIN.get(pid, "ui"), active=ACTIVE["pid"], active_by=ACTIVE["by"])
@app.delete("/api/project/<pid>")
def p_del(pid): shutil.rmtree(pdir(pid), ignore_errors=True); return jsonify(ok=True)
@app.post("/api/project/<pid>/duplicate")
def p_dup(pid):
    src = pdir(pid); nid = uuid.uuid4().hex[:8]; dst = os.path.join(PROJ, nid)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("preview_*", "_pv_*", "backups", "claude_chat.json", "*.tmp"))
    P = jload(nid); P["name"] = (P.get("name") or "Projekt")+" (kopia)"; jsave(nid, P); return jsonify(id=nid)
@app.get("/api/backups/<pid>")
def bk_list(pid):
    bd = os.path.join(pdir(pid), "backups")
    return jsonify(sorted(os.listdir(bd), reverse=True) if os.path.isdir(bd) else [])
@app.post("/api/backups/<pid>/<name>")
def bk_restore(pid, name):
    with open(os.path.join(pdir(pid), "backups", os.path.basename(name)), encoding="utf-8") as f: P = json.load(f)
    P["rev"] = REV.get(pid, 0); jsave(pid, P, "restore"); return jsonify(ok=True)
@app.get("/api/projects")
def p_list():
    out = []
    for pid in sorted(os.listdir(PROJ), key=lambda p: -os.path.getmtime(os.path.join(PROJ, p))):
        try:
            P = jload(pid)
            if int(P.get("v") or 0) >= 2: out.append(dict(id=pid, name=P.get("name"), clips=len(P.get("seq", [])), t=os.path.getmtime(os.path.join(PROJ, pid, "project.json"))))
        except Exception: pass
    return jsonify(out[:40])
@app.get("/api/file/<pid>/<path:name>")
def p_file(pid, name): return send_file(os.path.join(pdir(pid), os.path.basename(name)), conditional=True)
@app.get("/api/download/<pid>/<path:name>")
def p_dl(pid, name): return send_file(os.path.join(pdir(pid), os.path.basename(name)), as_attachment=True)

# ------------------------------------------------------------------ media
def start_import(pid, save_fn, name, apply=False, to_timeline=False):
    """save_fn(sciezka_docelowa) zapisuje plik w folderze projektu. apply=True: zadanie samo dopisze medium do projektu (Claude Code)."""
    d = pdir(pid); mid = "m"+uuid.uuid4().hex[:6]; ext = os.path.splitext(name)[1].lower() or ".mp4"; fn = f"{mid}{ext}"; save_fn(os.path.join(d, fn))
    P = jload(pid)
    def work(cb, cancel):
        cb(.1, "Analizuję plik…"); kind = R.kind_of(fn); inf = R.ffprobe(os.path.join(d, fn)); m = dict(file=fn, kind=kind, name=name, dur=inf["dur"], w=inf["w"], h=inf["h"], audio=inf["audio"], words=[])
        if kind == "video":
            cb(.3, "Tworzę podgląd (proxy)…"); W, H = R.canvas_wh(P, 540); m["proxy"] = f"proxy_{mid}.mp4"; R.make_proxy(os.path.join(d, fn), os.path.join(d, m["proxy"]), W, H, inf["audio"])
        if apply:
            def put(Q):
                Q.setdefault("media", {})[mid] = m
                if to_timeline and kind != "audio":
                    Q.setdefault("seq", []).append(dict(id=uuid.uuid4().hex[:6], media=mid, dur=3, tr=dict(type="cut", dur=.4)) if kind == "image" else dict(id=uuid.uuid4().hex[:6], media=mid, trim=[0, m["dur"]], speed=1, tr=dict(type="cut", dur=.4)))
                if to_timeline and kind == "audio": Q.setdefault("music", []).append(dict(media=mid, t0=0, vol=.18))
            modify(pid, put, "claude")
        return dict(mid=mid, media=m)
    return mid, submit("import", "Import: "+name, work)
@app.post("/api/media/<pid>")
def m_up(pid):
    f = request.files["file"]; mid, jid = start_import(pid, f.save, f.filename); return jsonify(mid=mid, job=jid)
@app.post("/api/reproxy/<pid>")
def m_reproxy(pid):
    P = request.get_json(); d = pdir(pid)
    def work(cb, cancel):
        W, H = R.canvas_wh(P, 540); items = [(k, m) for k, m in P["media"].items() if m["kind"] == "video"]
        for i, (k, m) in enumerate(items): cb(i/max(1, len(items)), f"Podgląd {i+1}/{len(items)}"); R.make_proxy(os.path.join(d, m["file"]), os.path.join(d, m["proxy"]), W, H, m["audio"])
        return "ok"
    return jsonify(job=submit("import", "Odświeżenie podglądów", work))
@app.get("/api/peaks/<pid>/<mid>")
def m_peaks(pid, mid):
    d = pdir(pid); fp = os.path.join(d, f"peaks_{mid}.json")
    if not os.path.exists(fp):
        src = next((f for f in os.listdir(d) if f.startswith(mid+".")), None)
        if not src: abort(404)
        json.dump(R.peaks(os.path.join(d, src)), open(fp, "w"))
    return send_file(fp, mimetype="application/json")
@app.post("/api/lut/<pid>")
def m_lut(pid): f = request.files["file"]; f.save(os.path.join(pdir(pid), "lut.cube")); return jsonify(name="lut.cube")
@app.post("/api/plan/<pid>")
def plan(pid): return jsonify(R.plan_json(request.get_json()))

# ------------------------------------------------------------------ transkrypcja, maska
def dict_pairs():
    try: return json.load(open(os.path.join(USER, "dict.json"), encoding="utf-8"))
    except Exception: return [["na stuwe", "na 100"]]
@app.get("/api/dict")
def d_get(): return jsonify(dict_pairs())
@app.post("/api/dict")
def d_set(): json.dump(request.get_json(), open(os.path.join(USER, "dict.json"), "w", encoding="utf-8"), ensure_ascii=False); return jsonify(ok=True)
@app.post("/api/dict/apply")
def d_apply(): return jsonify(R.apply_dict(request.get_json(), dict_pairs()))
def start_transcribe(pid, mid, size=None, lang="pl", apply=False):
    P = jload(pid); src = os.path.join(pdir(pid), P["media"][mid]["file"]); size = size or fe_models.best_whisper() or "small"
    def work(cb, cancel):
        words = R.transcribe(src, size, lang, dict_pairs(), cb)
        if apply:
            def put(Q): Q["media"][mid]["words"] = words
            modify(pid, put, "claude")
        return words
    return submit("transcribe", f"Transkrypcja ({size})", work)
def start_mask(pid, mid, engine="auto", q="good", pref="auto"):
    P = jload(pid); m = P["media"][mid]; d = pdir(pid)
    return submit("mask", "Wycinanie osoby: "+m.get("name", mid), lambda cb, cancel: fe_seg.compute_mask(os.path.join(d, m["file"]), d, mid, m, engine, q, pref, cb, cancel))
def start_reframe(pid, canvas="9:16", mids=None):
    """Auto-reframe jednym kliknieciem: szuka twarzy w klipach wideo, ustawia kadr sledzacy twarz i (opcjonalnie) nowy format."""
    P = jload(pid); d = pdir(pid)
    todo = [mid for mid in dict.fromkeys(c.get("media") for c in P.get("seq", [])) if mid and (P["media"].get(mid) or {}).get("kind") == "video" and (not mids or mid in mids)]
    if not todo: raise ValueError("Na osi nie ma klipów wideo.")
    def fn(cb, cancel):
        fe_face._detector(); ok, miss = [], []   # brak detektora = blad zadania, a nie "bez twarzy"
        for k, mid in enumerate(todo):
            m = P["media"][mid]
            try: fe_face.analyze(os.path.join(d, m["file"]), d, mid, m, lambda f, msg: cb((k+f)/len(todo), f"{m.get('name', mid)}: {msg}"), cancel); ok.append(mid)
            except RuntimeError as e:
                if str(e) == "anulowano": raise
                miss.append(m.get("name", mid))
        def ap(Q):
            if canvas: Q["canvas"] = canvas
            for c in Q.get("seq", []):
                if c.get("media") in todo: c["reframe"] = {**(c.get("reframe") or {}), "mode": "face" if c["media"] in ok else "track"}
        modify(pid, ap, "job")
        return dict(note=("Bez twarzy (kadr wg maski/środka): "+", ".join(miss)) if miss else "", faces=len(ok))
    return submit("face", "Auto-reframe po twarzy", fn)
def do_beats(pid, k=0, snap=False, markers=False, origin="ui"):
    """Beat muzyki nr k -> bpm, beats (czas osi); snap przesuwa ciecia na beat, markers dodaje markery co takt."""
    P = jload(pid); mus = P.get("music") or []
    if not 0 <= k < len(mus): raise ValueError("Najpierw dodaj muzykę.")
    mu = mus[k]; m = P["media"].get(mu.get("media")); r = R.beats(os.path.join(pdir(pid), m["file"]))
    t0, si = float(mu.get("t0", 0)), float(mu.get("src_in") or 0); bt = [b-si for b in r["beats"] if b >= si]; res = dict(bpm=r["bpm"], beats=[round(b+t0, 3) for b in bt][:2000])
    if snap or markers:
        def ap(Q):
            if snap: res["changed"] = R.snap_cuts_to_beats(Q, bt, t0)
            if markers:
                tot = R.build(Q, 30)["total"]/30; Q["markers"] = [x for x in (Q.get("markers") or []) if x.get("label") != "beat"] + [dict(t=b, label="beat", c="#5ad1ff") for b in res["beats"][::4] if b <= tot]
        modify(pid, ap, origin)
    return res
SHEETS = {}
@app.post("/api/sheet/<pid>")
def sheet(pid):
    """Podglad na zywo: arkusz klatek jednej grafiki (nakladki albo planszy) jako WebP + metadane w naglowkach."""
    import hashlib
    a = request.get_json() or {}; P = a.get("project") or jload(pid); ovid, clip = a.get("ov"), a.get("clip"); w = int(a.get("w", 270))
    item = next((o for o in P.get("over", []) if o.get("id") == ovid), None) if ovid else (P.get("seq") or [None]*999)[int(clip)] if clip is not None else None
    if item is None: return jsonify(error="Brak elementu."), 404
    key = hashlib.md5(json.dumps([item, P.get("canvas"), w, R.load_brand() if hasattr(R, "load_brand") else 0], sort_keys=True, default=str).encode()).hexdigest()
    if key not in SHEETS:
        try: SHEETS[key] = R.gfx_sheet(P, pdir(pid), ovid, clip, w)
        except ValueError as e: return jsonify(error=str(e)), 404
        while len(SHEETS) > 60: SHEETS.pop(next(iter(SHEETS)))
    data, meta = SHEETS[key]; r = Response(data, mimetype="image/webp")
    for k, v in meta.items(): r.headers["X-" + k] = str(v)
    return r
@app.post("/api/beats/<pid>")
def beats_route(pid):
    a = request.get_json() or {}
    try: res = do_beats(pid, int(a.get("music", 0)), bool(a.get("snap")), bool(a.get("markers")), "job")
    except ValueError as e: return jsonify(error=str(e)), 400
    except Exception as e: return jsonify(error=f"Nie udało się wykryć beatu: {e}"), 500
    if a.get("snap") or a.get("markers"): res["project"] = jload(pid)
    return jsonify(res)
@app.post("/api/reframe/<pid>")
def reframe(pid):
    a = request.get_json() or {}
    try: return jsonify(job=start_reframe(pid, a.get("canvas", "9:16"), a.get("mids")))
    except ValueError as e: return jsonify(error=str(e)), 400
@app.post("/api/transcribe/<pid>/<mid>")
def tr(pid, mid): a = request.get_json() or {}; return jsonify(job=start_transcribe(pid, mid, a.get("size"), a.get("lang", "pl")))
@app.post("/api/mask/<pid>/<mid>")
def mk(pid, mid): a = request.get_json() or {}; return jsonify(job=start_mask(pid, mid, a.get("engine", "auto"), a.get("q", "good"), a.get("pref", "auto")))
@app.get("/api/mask/<pid>/<mid>")
def mk_get(pid, mid): return jsonify(fe_seg.mask_meta(pdir(pid), mid) or {})
@app.delete("/api/mask/<pid>/<mid>")
def mk_del(pid, mid):
    for p in fe_seg.mpaths(pdir(pid), mid):
        if os.path.exists(p): os.remove(p)
    return jsonify(ok=True)

# ------------------------------------------------------------------ podglad / render / eksport
@app.post("/api/frame/<pid>")
def frame(pid):
    a = request.get_json()
    try:
        b, note = R.preview_frame(a["project"], pdir(pid), float(a["t"]), bool(a.get("mask")), bool(a.get("before")))
        r = Response(b, mimetype="image/jpeg"); r.headers["X-Note"] = note.encode("ascii", "ignore").decode(); return r
    except Exception as e: traceback.print_exc(); return jsonify(error=str(e)), 500
def start_render(pid, P, presets, prev=False, rng=None):
    d = pdir(pid); jl = []; base = safe(os.path.splitext(P.get("name", "film"))[0]); stamp = time.strftime("%H%M%S")
    for preset in (presets or ["reels"]):
        ext = ".mp4" if prev else R.export_spec(P, preset).get("ext", ".mp4")
        name = f"{base}_{preset}{'_podglad' if prev else ''}_{stamp}{ext}"; outdir = d if prev else EXPORT
        def work(cb, cancel, preset=preset, name=name, prev=prev, rng=rng, outdir=outdir):
            path = os.path.join(outdir, name); r = R.render(P, d, path, preset, prev, rng, cb, cancel); return dict(name=name, path=path, **r)
        jid = submit("render", f"Eksport: {R.EXPORTS.get(preset, {}).get('name', 'podgląd') if not prev else 'podgląd 540p'}", work)
        if any(j["state"] == "run" and j["kind"] != "preview" for j in JOBS.values() if j["id"] != jid): JOBS[jid]["msg"] = "Czeka na zakończenie poprzedniego zadania (np. liczenia maski)."
        jl.append(jid)
    return jl
@app.post("/api/render/<pid>")
def render(pid):
    a = request.get_json(); return jsonify(jobs=start_render(pid, a["project"], a.get("presets"), bool(a.get("preview")), a.get("range")), folder=EXPORT)
@app.post("/api/reveal")
def reveal(): reveal_path(request.get_json()["path"]); return jsonify(ok=True)
@app.get("/api/export_file/<path:name>")
def export_file(name): return send_file(os.path.join(EXPORT, os.path.basename(name)), as_attachment=True)
@app.post("/api/save_text/<pid>")
def save_text(pid):
    P = request.get_json(); fmt = request.args.get("fmt", "srt"); txt = R.srt(P, 30, fmt == "vtt"); path = os.path.join(EXPORT, f"{safe(os.path.splitext(P.get('name','film'))[0])}.{fmt}")
    open(path, "w", encoding="utf-8").write(txt); reveal_path(path); return jsonify(path=path)
@app.post("/api/preview/<pid>")
def preview(pid):
    a = request.get_json(); P = a["project"]; d = pdir(pid); key = "".join(ch for ch in str(a.get("key", "x")) if ch.isalnum())[:16]; pw = int(a.get("w", 360)); name = f"preview_{key}_{pw}.mp4"
    for j in JOBS.values():
        if j["kind"] == "preview" and j["state"] in ("queued", "run"): j["cancel"] = True
    def work(cb, cancel):
        out = os.path.join(d, name); tmp = os.path.join(d, "_pv_"+key+".mp4"); rr = R.render(P, d, tmp, "reels", True, None, cb, cancel, pw); os.replace(tmp, out)
        for f in os.listdir(d):
            if f.startswith("preview_") and f != name:
                try: os.remove(os.path.join(d, f))
                except OSError: pass
        return dict(name=name, note=rr.get("note", ""))
    return jsonify(job=submit("preview", "Podgląd z efektami", work), name=name)
BASE = {}
@app.post("/api/tplframe/<pid>")
def tplframe(pid):
    a = request.get_json()
    try:
        b, bb = R.tpl_frame(a["project"], pdir(pid), float(a["t"]), a.get("ov"), BASE, int(a.get("w", 640)))
        r = Response(b, mimetype="image/jpeg"); r.headers["X-Bbox"] = json.dumps(bb) if bb else ""; return r
    except Exception as e: traceback.print_exc(); return jsonify(error=str(e)), 500
@app.post("/api/scope/<pid>")
def scope(pid):
    a = request.get_json()
    try: return Response(R.scope_png(a["project"], pdir(pid), float(a["t"])), mimetype="image/png")
    except Exception as e: traceback.print_exc(); return jsonify(error=str(e)), 500
@app.post("/api/srt/<pid>")
def srt(pid):
    vtt = request.args.get("fmt") == "vtt"; return Response(R.srt(request.get_json(), 30, vtt), mimetype="text/plain; charset=utf-8")
@app.post("/api/cover/<pid>")
def cover(pid):
    a = request.get_json(); png = R.cover_png(a["project"], pdir(pid), float(a["t"]))
    if request.args.get("save"):
        path = os.path.join(EXPORT, f"{safe(os.path.splitext(a['project'].get('name','film'))[0])}_okladka_{time.strftime('%H%M%S')}.png"); open(path, "wb").write(png); reveal_path(path); return jsonify(path=path)
    return Response(png, mimetype="image/png")

# ------------------------------------------------------------------ modele, marka
@app.get("/api/models")
def models(): return jsonify(fe_models.status())
@app.post("/api/models/<mid>/<action>")
def model_act(mid, action):
    {"download": fe_models.start, "pause": fe_models.pause, "cancel": fe_models.cancel, "delete": fe_models.delete}[action](mid); return jsonify(ok=True)
@app.get("/api/brand")
def brand_get(): return jsonify(R.load_brand())
@app.post("/api/brand")
def brand_set(): b = request.get_json(); R.save_brand(b); return jsonify(ok=True)
@app.post("/api/brand/logo")
def brand_logo():
    f = request.files["file"]; lid = "l"+uuid.uuid4().hex[:5]; fn = lid+".png"; f.save(os.path.join(fe_core.BRAND, fn)); b = R.load_brand()
    b["logos"].append(dict(id=lid, file=fn, label=request.form.get("label") or os.path.splitext(f.filename)[0], svg=request.form.get("svg") or "", tint=""))
    R.save_brand(b); return jsonify(b)
@app.post("/api/brand/logo/<lid>")
def brand_logo_upd(lid):  # ponowny raster po zmianie kolorow SVG
    f = request.files["file"]; b = R.load_brand(); l = next(x for x in b["logos"] if x["id"] == lid); f.save(os.path.join(fe_core.BRAND, l["file"])); R.save_brand(b); return jsonify(b)
@app.get("/api/brand/file/<name>")
def brand_file(name): return send_file(os.path.join(fe_core.BRAND, os.path.basename(name)))
@app.post("/api/brand/font")
def brand_font(): f = request.files["file"]; f.save(os.path.join(fe_core.FONTS, os.path.basename(f.filename))); return jsonify(name=os.path.basename(f.filename))

# ------------------------------------------------------------------ Claude Code: serwer MCP (/mcp) i asystent w aplikacji
from types import SimpleNamespace
HOST = SimpleNamespace(start_reframe=start_reframe, do_beats=do_beats, VERSION=VERSION, USER=USER, EXPORT=EXPORT, JOBS=JOBS, ACTIVE=ACTIVE, LOCK=LOCK, jload=jload, jsave=jsave, pdir=pdir, new_project=new_project, safe=safe,
    start_import=start_import, start_transcribe=start_transcribe, start_mask=start_mask, start_render=start_render, dict_pairs=dict_pairs, reveal=reveal_path,
    list_projects=lambda: p_list().get_json())
fe_mcp.register(app, HOST)
def mcp_url(): return request.host_url.rstrip("/")+"/mcp"
@app.get("/api/claude/status")
def cl_status(): return jsonify(fe_claude.status(mcp_url()))
@app.get("/api/claude/chat/<pid>")
def cl_chat(pid): return jsonify(fe_claude.chat(pdir(pid)))
@app.post("/api/claude/send/<pid>")
def cl_send(pid):
    a = request.get_json() or {}; text = (a.get("text") or "").strip()
    if not text: return jsonify(error="pusty prompt"), 400
    ACTIVE.update(pid=pid, by="ui"); d = pdir(pid); url = mcp_url()
    return jsonify(job=submit("claude", "Claude: "+text[:40], lambda cb, cancel: fe_claude.run(d, pid, text, url, a.get("model") or "", cb, cancel)))
@app.post("/api/claude/reset/<pid>")
def cl_reset(pid): fe_claude.reset(pdir(pid)); return jsonify(ok=True)

def free_port(p=8765):
    for q in range(p, p+50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", q)) != 0: return q
    return p
def wait_ready(port, tries=75):
    for _ in range(tries):
        try: socket.create_connection(("127.0.0.1", port), timeout=.3).close(); return True
        except OSError: time.sleep(.2)
    return False
if __name__ == "__main__":
    try:
        from werkzeug.serving import make_server
        port = free_port(); srv = make_server("127.0.0.1", port, app, threaded=True)  # gniazdo jest juz zwiazane i nasluchuje
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except Exception:
        import traceback; crash("Nie udało się uruchomić serwera lokalnego:\n"+traceback.format_exc())
    url = f"http://127.0.0.1:{port}"
    if not wait_ready(port): crash("Serwer lokalny nie odpowiada na "+url)
    try: open(os.path.join(USER, "port.txt"), "w").write(str(port))   # dla narzedzi zewnetrznych (adres MCP)
    except OSError: pass
    print("FancyEdit Studio działa na", url, "· MCP:", url+"/mcp", flush=True)
    try:
        import webview
        try: webview.settings["ALLOW_DOWNLOADS"] = True
        except Exception: pass
        webview.create_window(f"FancyEdit Studio {VERSION}", url, width=1560, height=940, min_size=(1200, 720)); webview.start()
    except Exception:
        import traceback; print("Okno aplikacji niedostępne, otwieram przeglądarkę:\n"+traceback.format_exc(), flush=True)
        webbrowser.open(url)
        try:
            while True: time.sleep(3600)
        except KeyboardInterrupt: pass
