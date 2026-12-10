"""FancyEdit Studio - lokalny serwer + okno aplikacji."""
import os, sys, json, uuid, threading, shutil, socket, traceback, webbrowser, time
from flask import Flask, request, jsonify, send_file, send_from_directory, abort, Response
import engine

FROZEN = getattr(sys, "frozen", False)
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
EXE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE
os.environ["PATH"] = EXE_DIR + os.pathsep + os.path.join(EXE_DIR, "ffmpeg") + os.pathsep + os.environ.get("PATH", "")
if FROZEN:  # tryb --windowed: brak konsoli, loguj do pliku
    os.makedirs(os.path.join(os.path.expanduser("~"), "FancyEditStudio"), exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(os.path.expanduser("~"), "FancyEditStudio", "log.txt"), "a", encoding="utf-8")
ROOT = os.path.join(os.path.expanduser("~"), "FancyEditStudio"); PROJ = os.path.join(ROOT, "projects")
os.makedirs(PROJ, exist_ok=True)
app = Flask(__name__, static_folder=os.path.join(HERE, "static"), static_url_path="/static")
jobs = {}

def pdir(pid):
    d = os.path.join(PROJ, os.path.basename(pid))
    if not os.path.isdir(d): abort(404)
    return d
def jload(pid):
    with open(os.path.join(pdir(pid), "project.json"), encoding="utf-8") as f: return json.load(f)
def jsave(pid, P):
    with open(os.path.join(pdir(pid), "project.json"), "w", encoding="utf-8") as f: json.dump(P, f, ensure_ascii=False, indent=1)
def src_of(pid): return os.path.join(pdir(pid), jload(pid)["src"])

def start_job(fn):
    jid = uuid.uuid4().hex[:10]; jobs[jid] = dict(state="run", p=0.0, msg="", res=None, note="")
    def cb(p, msg=None):
        jobs[jid]["p"] = float(p)
        if msg is not None: jobs[jid]["msg"] = msg
    def w():
        try: jobs[jid]["res"] = fn(cb); jobs[jid]["state"] = "done"; jobs[jid]["p"] = 1.0; jobs[jid]["note"] = engine.seg_note()
        except Exception as e:
            traceback.print_exc(); jobs[jid]["state"] = "error"
            jobs[jid]["msg"] = (getattr(e, "stderr", b"") or b"").decode("utf-8", "ignore")[-300:] or str(e)
    threading.Thread(target=w, daemon=True).start(); return jid

@app.get("/")
def index(): return send_from_directory(os.path.join(HERE, "static"), "index.html")
@app.get("/assets/<path:n>")
def assets(n): return send_from_directory(os.path.join(HERE, "assets"), n)

@app.get("/api/info")
def info():
    return jsonify(ffmpeg=bool(shutil.which("ffmpeg")), whisper=engine.have("faster_whisper"), rembg=engine.have("rembg"), styles=engine.public_styles())

@app.post("/api/upload")
def upload():
    f = request.files["file"]; pid = uuid.uuid4().hex[:8]; d = os.path.join(PROJ, pid); os.makedirs(d)
    ext = os.path.splitext(f.filename)[1].lower() or ".mp4"; src = "src" + ext; f.save(os.path.join(d, src))
    def work(cb):
        meta = engine.ffprobe(os.path.join(d, src)); engine.make_proxy(os.path.join(d, src), os.path.join(d, "proxy.mp4"))
        P = dict(id=pid, name=f.filename, src=src, dur=meta["dur"], meta=meta, style="studio", words=[], trim=[0, meta["dur"]],
                 opts=dict(cutout="auto", denoise="light", punch=1.06, h=1920, fps=30, caption=True, music=None, music_vol=.18))
        jsave(pid, P); return pid
    return jsonify(pid=pid, job=start_job(work))

@app.get("/api/project/<pid>")
def get_project(pid): return jsonify(jload(pid))
@app.post("/api/project/<pid>")
def set_project(pid):
    P = request.get_json(); P["id"] = pid; jsave(pid, P); return jsonify(ok=True)
@app.get("/api/projects")
def projects():
    out = []
    for pid in sorted(os.listdir(PROJ), key=lambda p: -os.path.getmtime(os.path.join(PROJ, p))):
        try: P = jload(pid); out.append(dict(id=pid, name=P.get("name"), dur=P.get("dur")))
        except Exception: pass
    return jsonify(out[:12])

@app.get("/api/proxy/<pid>")
def proxy(pid): return send_file(os.path.join(pdir(pid), "proxy.mp4"), mimetype="video/mp4", conditional=True)

@app.post("/api/music/<pid>")
def music(pid):
    f = request.files["file"]; n = "music" + (os.path.splitext(f.filename)[1].lower() or ".mp3"); f.save(os.path.join(pdir(pid), n))
    return jsonify(name=n, label=f.filename)

@app.post("/api/bgimage/<pid>")
def bgimage(pid):
    f = request.files["file"]; n = "bg" + (os.path.splitext(f.filename)[1].lower() or ".jpg"); f.save(os.path.join(pdir(pid), n))
    return jsonify(name=n, label=f.filename)

@app.get("/api/peaks/<pid>")
def peaks(pid):
    fp = os.path.join(pdir(pid), "peaks.json")
    if not os.path.exists(fp):
        with open(fp, "w") as f: json.dump(engine.peaks(os.path.join(pdir(pid), "proxy.mp4")), f)
    return send_file(fp, mimetype="application/json")

@app.post("/api/srt/<pid>")
def srt(pid):
    return Response(engine.srt(request.get_json()), mimetype="text/plain; charset=utf-8")

@app.post("/api/prepare")
def prepare():
    m = (request.get_json() or {}).get("model", "small")
    return jsonify(job=start_job(lambda cb: engine.prepare(m, cb)))

@app.post("/api/transcribe/<pid>")
def transcribe(pid):
    a = request.get_json() or {}; s = src_of(pid)
    return jsonify(job=start_job(lambda cb: engine.transcribe(s, a.get("lang", "pl"), a.get("model", "small"), cb)))

def with_music(P, pid):
    o = P.get("opts", {})
    if o.get("music"): o["music_path"] = os.path.join(pdir(pid), o["music"])
    if o.get("bg_image"): o["bg_image_path"] = os.path.join(pdir(pid), o["bg_image"])
    return P

@app.post("/api/frame/<pid>")
def frame(pid):
    a = request.get_json()
    try:
        r = Response(engine.preview_frame(with_music(a["project"], pid), src_of(pid), float(a["t"]), mask_view=bool(a.get("mask"))), mimetype="image/jpeg")
        r.headers["X-Seg-Note"] = engine.seg_note().encode("ascii", "ignore").decode() or ""
        return r
    except Exception as e: return jsonify(error=str(e)), 500

@app.post("/api/render/<pid>")
def render(pid):
    a = request.get_json(); P = with_music(a["project"], pid); prev = bool(a.get("preview")); s = src_of(pid)
    name = f"{os.path.splitext(P.get('name','video'))[0]}_{P.get('style')}{'_preview' if prev else ''}.mp4"
    outp = os.path.join(pdir(pid), name)
    return jsonify(job=start_job(lambda cb: (engine.render(P, s, outp, prev, cb), name)[1]))

@app.get("/api/job/<jid>")
def job(jid): return jsonify(jobs.get(jid) or dict(state="error", msg="brak zadania"))
@app.get("/api/download/<pid>/<name>")
def download(pid, name): return send_file(os.path.join(pdir(pid), os.path.basename(name)), as_attachment=True)

def free_port(p=8765):
    for q in range(p, p+50):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", q)) != 0: return q
    return p

if __name__ == "__main__":
    port = free_port(); url = f"http://127.0.0.1:{port}"
    threading.Thread(target=lambda: app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False), daemon=True).start()
    time.sleep(.8)
    try:
        import webview
        webview.create_window("FancyEdit Studio", url, width=1500, height=920, min_size=(1100, 700)); webview.start()
    except Exception:
        print("FancyEdit Studio działa na", url, "(Ctrl+C = zamknij)"); webbrowser.open(url)
        try:
            while True: time.sleep(3600)
        except KeyboardInterrupt: pass
