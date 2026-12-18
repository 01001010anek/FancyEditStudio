"""Wycinanie osoby: silniki (U2Net/IS-Net/RVM/GrabCut), cache maski na dysku, poprawki pedzlem."""
import os, json, time, subprocess
import numpy as np, cv2
from PIL import Image
import fe_models
from fe_core import MODELS, NOWIN, clamp

os.environ["U2NET_HOME"] = os.path.join(MODELS, "u2net")
def providers(pref="auto"):
    try:
        import onnxruntime as ort; av = ort.get_available_providers()
    except Exception: return None
    if pref == "cpu": return ["CPUExecutionProvider"]
    return [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in av]+["CPUExecutionProvider"]

class Eng:
    def __init__(self, name="auto", pref="auto"):
        self.err, self.name, self.s, self.rvm = "", "grabcut", None, None; self.prev = None
        order = ["u2net_human_seg", "isnet-general-use"] if name in ("auto", "rembg") else [name]
        if name == "rvm": order = ["rvm"]
        for n in order:
            if n == "grabcut": break
            if not fe_models.is_ready(fe_models.entry(n)): self.err = f"model '{n}' nie jest pobrany (menu Modele)"; continue
            try:
                if n == "rvm":
                    import onnxruntime as ort; so = ort.SessionOptions(); so.intra_op_num_threads = max(2, (os.cpu_count() or 4)-1); self.s = ort.InferenceSession(fe_models.onnx_path(n), sess_options=so, providers=providers(pref)); self.reset()
                else:
                    from rembg import new_session
                    try: self.s = new_session(n, providers=providers(pref))
                    except TypeError: self.s = new_session(n)
                self.name = n; self.err = ""; break
            except Exception as e: self.err = f"{type(e).__name__}: {e}"[:200]
    def reset(self):
        self.prev = None; self.r = [np.zeros((1,1,1,1), np.float32) for _ in range(4)]
    def long(self): return 512 if self.name != "grabcut" else 270
    def predict(self, bgr):
        if self.name == "rvm":
            src = (cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)/255).transpose(2,0,1)[None]
            o = self.s.run(None, dict(src=src, r1i=self.r[0], r2i=self.r[1], r3i=self.r[2], r4i=self.r[3], downsample_ratio=np.array([.5], np.float32)))
            self.r = list(o[2:6]); return o[1][0, 0].astype(np.float32)
        if self.name != "grabcut":
            from rembg import remove
            return np.asarray(remove(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), session=self.s, only_mask=True), np.float32)/255
        return self._gc(bgr)
    def _gc(self, s):
        h, w = s.shape[:2]; gm = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
        if self.prev is None:
            gm[int(.3*h):, int(.08*w):int(.92*w)] = cv2.GC_PR_FGD; gm[int(.5*h):, int(.38*w):int(.62*w)] = cv2.GC_FGD; gm[:int(.12*h)] = cv2.GC_BGD
        else:
            fg = (self.prev > .5).astype(np.uint8); k = np.ones((9, 9), np.uint8); gm[fg > 0] = cv2.GC_PR_FGD
            gm[cv2.erode(fg, k, iterations=2) > 0] = cv2.GC_FGD; gm[cv2.dilate(fg, k, iterations=3) == 0] = cv2.GC_BGD
        try: cv2.grabCut(s, gm, None, np.zeros((1,65)), np.zeros((1,65)), 2, cv2.GC_INIT_WITH_MASK)
        except cv2.error: pass
        self.prev = ((gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)).astype(np.float32); return self.prev
    def mask_frame(self, bgr, long=None):
        h, w = bgr.shape[:2]; sc = (long or self.long())/max(h, w)
        return self.predict(cv2.resize(bgr, (max(2, int(w*sc)), max(2, int(h*sc))), interpolation=cv2.INTER_AREA))

_E = {}
def get_eng(name="auto", pref="auto"):
    k = (name, pref); e = _E.get(k)
    if e is None or (e.name == "grabcut" and name not in ("grabcut",) and time.time()-getattr(e, "t", 0) > 20):
        e = _E[k] = Eng(name, pref); e.t = time.time()
    return e
def eng_note(name="auto"):
    e = _E.get((name, "auto")) or _E.get((name, "cpu"))
    return f"Wycinanie osoby działa w trybie awaryjnym (GrabCut): {e.err}" if e and e.name == "grabcut" and e.err and name != "grabcut" else ""

# ------------------------------------------------------------------ cache maski
MFPS = {"fast": 8, "good": 12, "best": 24}
def mpaths(pdir, mid): return os.path.join(pdir, f"mask_{mid}.u8"), os.path.join(pdir, f"mask_{mid}.json")
def mask_meta(pdir, mid):
    try: return json.load(open(mpaths(pdir, mid)[1]))
    except Exception: return None

def compute_mask(src, pdir, mid, info, engine="auto", q="good", pref="auto", cb=None, cancel=None):
    cb = cb or (lambda *a: None); cb(.01, "Ładuję model wycinania…"); e = get_eng(engine, pref)
    if e.name == "grabcut" and engine not in ("grabcut",): raise RuntimeError("Brak modelu wycinania: "+(e.err or "pobierz model w menu Modele")+" (albo wybierz silnik GrabCut).")
    fps = min(MFPS.get(q, 12), 30); long = 512; w, h = info["w"], info["h"]; sc = long/max(w, h); mw, mh = int(w*sc)//2*2, int(h*sc)//2*2
    n = int(info["dur"]*fps)+2; bp, jp = mpaths(pdir, mid); e.reset()
    mm = np.memmap(bp, dtype=np.uint8, mode="w+", shape=(n, mh, mw))
    meta = dict(n=n, mw=mw, mh=mh, fps=fps, engine=e.name, done=0, q=q); json.dump(meta, open(jp, "w"))
    p = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-vf",f"fps={fps},scale={mw}:{mh}","-f","rawvideo","-pix_fmt","bgr24","-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    i, t0, sz = 0, time.time(), mw*mh*3; import queue, threading; qf = queue.Queue(32)
    def prod():
        try:
            while True:
                b = p.stdout.read(sz)
                if len(b) < sz: break
                qf.put(b)
        finally: qf.put(None)
    threading.Thread(target=prod, daemon=True).start(); cb(.02, "Liczę maskę…")
    while i < n:
        if cancel and cancel(): p.kill(); json.dump({**meta, "done": 0}, open(jp, "w")); raise RuntimeError("anulowano")
        b = qf.get()
        if b is None: break
        fr = np.frombuffer(b, np.uint8).reshape(mh, mw, 3)
        m = e.mask_frame(fr); mm[i] = (cv2.resize(m, (mw, mh))*255).astype(np.uint8); i += 1
        if i % 3 == 0:
            el = time.time()-t0; cb(i/n, f"Maska {i}/{n} klatek · {e.name} · ETA {int(el/i*(n-i))} s")
    mm.flush(); p.stdout.close(); p.wait()
    for j in range(i, n): mm[j] = mm[max(0, i-1)]
    mm.flush(); json.dump({**meta, "done": n}, open(jp, "w")); return meta

class MaskCache:
    def __init__(self, pdir, mid):
        self.meta = mask_meta(pdir, mid); self.mm = None
        if self.meta and self.meta["done"] >= self.meta["n"]:
            self.mm = np.memmap(mpaths(pdir, mid)[0], dtype=np.uint8, mode="r", shape=(self.meta["n"], self.meta["mh"], self.meta["mw"]))
    def at(self, ts):
        if self.mm is None: return None
        f = ts*self.meta["fps"]; i = int(clamp(f, 0, self.meta["n"]-1)); j = min(i+1, self.meta["n"]-1); a = f-i
        return (self.mm[i].astype(np.float32)*(1-a)+self.mm[j].astype(np.float32)*a)/255

def refine(m, edge, soft, W, H):
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC); thr = .5+float(edge or 0)*.15
    m = np.clip((m-(thr-.15))/.3, 0, 1)
    if soft and float(soft) > 0: m = cv2.GaussianBlur(m, (0, 0), max(.3, W/540*float(soft)))
    return m.astype(np.float32)

def apply_fixes(m, fixes, ts, W, H):
    for f in fixes or []:
        if f["t0"] <= ts <= f["t1"]:
            pts = np.array([[int(x*W), int(y*H)] for x, y in f["pts"]], np.int32); layer = np.zeros((H, W), np.float32)
            r = max(2, int(f.get("r", .03)*W))
            if len(pts) == 1: cv2.circle(layer, tuple(pts[0]), r, 1, -1)
            else: cv2.polylines(layer, [pts], False, 1, r*2, cv2.LINE_AA)
            layer = cv2.GaussianBlur(layer, (0, 0), max(1, r*.25))
            m = np.clip(m+layer, 0, 1) if f["mode"] == "add" else m*(1-layer)
    return m
