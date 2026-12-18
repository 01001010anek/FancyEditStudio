"""FancyEdit Studio 2.0 - serwer lokalny + okno aplikacji."""
import os, sys, json, uuid, threading, queue, shutil, socket, traceback, webbrowser, time, io
FROZEN = getattr(sys, "frozen", False)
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
    import fe_core, fe_models, fe_seg, fe_render as R, fe_tpl
except Exception:
    import traceback; crash(traceback.format_exc())

PROJ = os.path.join(USER, "projects"); os.makedirs(PROJ, exist_ok=True); VERSION = "2.5"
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
def jload(pid): return json.load(open(os.path.join(pdir(pid), "project.json"), encoding="utf-8"))
def jsave(pid, P): json.dump(P, open(os.path.join(pdir(pid), "project.json"), "w", encoding="utf-8"), ensure_ascii=False)
def P_of(a, pid): return a.get("project") or jload(pid)

# ------------------------------------------------------------------ kolejka zadan
JOBS, Q, Q2 = {}, queue.Queue(), queue.Queue()
def submit(kind, title, fn):
    jid = uuid.uuid4().hex[:10]; JOBS[jid] = dict(id=jid, kind=kind, title=title, state="queued", p=0.0, msg="", res=None, note="", cancel=False, t=time.time()); (Q2 if kind == "preview" else Q).put((jid, fn)); return jid
def worker(q):
    while True:
        jid, fn = q.get(); j = JOBS[jid]
        if j["cancel"]: j["state"] = "canceled"; continue
        j["state"] = "run"
        def cb(p, msg=None):
            j["p"] = float(p)
            if msg is not None: j["msg"] = msg
        try: j["res"] = fn(cb, lambda: j["cancel"]); j["state"] = "done"; j["p"] = 1.0; j["note"] = fe_seg.eng_note("auto") if j["kind"] in ("render", "mask") else ""
        except Exception as e:
            traceback.print_exc(); j["state"] = "canceled" if j["cancel"] else "error"
            j["msg"] = (getattr(e, "stderr", b"") or b"").decode("utf-8", "ignore")[-300:] or str(e)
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
        templates=fe_tpl.public_templates(), transitions=fe_core.TRANSITIONS, exports=[dict(id=k, **v) for k, v in R.EXPORTS.items()], export_dir=EXPORT, workers=WORKERS, canvas=list(R.CANVAS), fonts=fonts, models_dir=fe_core.MODELS)

# ------------------------------------------------------------------ projekty
def new_project(name, canvas="9:16"):
    pid = uuid.uuid4().hex[:8]; os.makedirs(os.path.join(PROJ, pid))
    P = dict(v=2, id=pid, name=name or "Nowy projekt", canvas=canvas, media={}, seq=[], over=[], music=[], style="studio", look=R.LOOKS["original"]["look"],
             cap=dict(on=True, words=3, y=.74, anim="pop", safe=True, avoid=False, cps=17, shadow=3), key=dict(place="behind"), motion=dict(auto_punch=True, punch=1.06),
             audio=dict(denoise="light", norm=True, duck=True, sfx=True, sfx_vol=.5, gap=0), mask=dict(engine="auto", q="good", edge=0, soft=1, fixes=[]), export=dict(accel="auto"))
    jsave(pid, P); return P
@app.post("/api/project")
def p_new(): a = request.get_json() or {}; return jsonify(new_project(a.get("name"), a.get("canvas", "9:16")))
@app.get("/api/project/<pid>")
def p_get(pid): return jsonify(jload(pid))
@app.post("/api/project/<pid>")
def p_set(pid): P = request.get_json(); P["id"] = pid; jsave(pid, P); return jsonify(ok=True)
@app.delete("/api/project/<pid>")
def p_del(pid): shutil.rmtree(pdir(pid), ignore_errors=True); return jsonify(ok=True)
@app.get("/api/projects")
def p_list():
    out = []
    for pid in sorted(os.listdir(PROJ), key=lambda p: -os.path.getmtime(os.path.join(PROJ, p))):
        try:
            P = jload(pid)
            if P.get("v") == 2: out.append(dict(id=pid, name=P.get("name"), clips=len(P.get("seq", []))))
        except Exception: pass
    return jsonify(out[:20])
@app.get("/api/file/<pid>/<path:name>")
def p_file(pid, name): return send_file(os.path.join(pdir(pid), os.path.basename(name)), conditional=True)
@app.get("/api/download/<pid>/<path:name>")
def p_dl(pid, name): return send_file(os.path.join(pdir(pid), os.path.basename(name)), as_attachment=True)

# ------------------------------------------------------------------ media
@app.post("/api/media/<pid>")
def m_up(pid):
    f = request.files["file"]; d = pdir(pid); mid = "m"+uuid.uuid4().hex[:6]; ext = os.path.splitext(f.filename)[1].lower() or ".mp4"; fn = f"{mid}{ext}"; f.save(os.path.join(d, fn))
    P = jload(pid)
    def work(cb, cancel):
        cb(.1, "Analizuję plik…"); kind = R.kind_of(fn); inf = R.ffprobe(os.path.join(d, fn)); m = dict(file=fn, kind=kind, name=f.filename, dur=inf["dur"], w=inf["w"], h=inf["h"], audio=inf["audio"], words=[])
        if kind == "video":
            cb(.3, "Tworzę podgląd (proxy)…"); W, H = R.canvas_wh(P, 540); m["proxy"] = f"proxy_{mid}.mp4"; R.make_proxy(os.path.join(d, fn), os.path.join(d, m["proxy"]), W, H, inf["audio"])
        return dict(mid=mid, media=m)
    return jsonify(mid=mid, job=submit("import", "Import: "+f.filename, work))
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
@app.post("/api/transcribe/<pid>/<mid>")
def tr(pid, mid):
    a = request.get_json() or {}; P = jload(pid); src = os.path.join(pdir(pid), P["media"][mid]["file"]); size = a.get("size") or fe_models.best_whisper() or "small"
    return jsonify(job=submit("transcribe", f"Transkrypcja ({size})", lambda cb, cancel: R.transcribe(src, size, a.get("lang", "pl"), dict_pairs(), cb)))
@app.post("/api/mask/<pid>/<mid>")
def mk(pid, mid):
    a = request.get_json() or {}; P = jload(pid); m = P["media"][mid]; d = pdir(pid)
    return jsonify(job=submit("mask", "Wycinanie osoby: "+m.get("name", mid), lambda cb, cancel: fe_seg.compute_mask(os.path.join(d, m["file"]), d, mid, m, a.get("engine", "auto"), a.get("q", "good"), a.get("pref", "auto"), cb, cancel)))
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
@app.post("/api/render/<pid>")
def render(pid):
    a = request.get_json(); P = a["project"]; d = pdir(pid); jl = []; base = safe(os.path.splitext(P.get("name", "film"))[0]); stamp = time.strftime("%H%M%S")
    for preset in (a.get("presets") or ["reels"]):
        prev = bool(a.get("preview")); name = f"{base}_{preset}{'_podglad' if prev else ''}_{stamp}.mp4"; rng = a.get("range"); outdir = d if prev else EXPORT
        def work(cb, cancel, preset=preset, name=name, prev=prev, rng=rng, outdir=outdir):
            path = os.path.join(outdir, name); r = R.render(P, d, path, preset, prev, rng, cb, cancel); return dict(name=name, path=path, **r)
        jid = submit("render", f"Eksport: {R.EXPORTS.get(preset, {}).get('name', 'podgląd') if not prev else 'podgląd 540p'}", work)
        if any(j["state"] == "run" and j["kind"] != "preview" for j in JOBS.values() if j["id"] != jid): JOBS[jid]["msg"] = "Czeka na zakończenie poprzedniego zadania (np. liczenia maski)."
        jl.append(jid)
    return jsonify(jobs=jl, folder=EXPORT)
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
    print("FancyEdit Studio działa na", url, flush=True)
    try:
        import webview
        try: webview.settings["ALLOW_DOWNLOADS"] = True
        except Exception: pass
        webview.create_window("FancyEdit Studio 2.0", url, width=1560, height=940, min_size=(1200, 720)); webview.start()
    except Exception:
        import traceback; print("Okno aplikacji niedostępne, otwieram przeglądarkę:\n"+traceback.format_exc(), flush=True)
        webbrowser.open(url)
        try:
            while True: time.sleep(3600)
        except KeyboardInterrupt: pass
