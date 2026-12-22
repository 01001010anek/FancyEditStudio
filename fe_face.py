"""Auto-reframe po twarzy: sciezka srodka twarzy w czasie (detektor Haar z OpenCV, bez dodatkowych modeli).
Wynik face_<mid>.json: fps, xs/ys (0-1, wygladzone jak praca operatora: martwa strefa + plynny ruch)."""
import os, json, time, subprocess
import numpy as np, cv2
from fe_core import NOWIN, clamp

def fpath(pdir, mid): return os.path.join(pdir, f"face_{mid}.json")
def meta(pdir, mid):
    try:
        with open(fpath(pdir, mid), encoding="utf-8") as f: return json.load(f)
    except Exception: return None

def _detector():
    """OpenCV 5 nie ma juz CascadeClassifier ani plikow haarcascade, dlatego requirements.txt trzyma wersje 4.x."""
    if not hasattr(cv2, "CascadeClassifier"): raise RuntimeError(f"Auto-reframe wymaga OpenCV 4.x (zainstalowane: {cv2.__version__}).")
    for base in [getattr(getattr(cv2, "data", None), "haarcascades", ""), os.path.join(os.path.dirname(cv2.__file__), "data")]:
        p = os.path.join(base or "", "haarcascade_frontalface_default.xml")
        if os.path.exists(p):
            d = cv2.CascadeClassifier(p)
            if not d.empty(): return d
    raise RuntimeError("Brak detektora twarzy w OpenCV (haarcascade_frontalface_default.xml).")

def smooth_path(raw, fps, dead=.05, follow=.8):
    """Uzupelnia braki, wygladza i dodaje martwa strefe, zeby kadr nie 'plywal' przy kazdym ruchu glowy."""
    n = len(raw); xs = np.array([np.nan if v is None else v for v in raw], np.float64)
    if n == 0 or np.all(np.isnan(xs)): return [None]*n
    idx = np.arange(n); ok = ~np.isnan(xs); xs = np.interp(idx, idx[ok], xs[ok])
    k = max(1, int(fps*1.0)); ker = np.ones(k*2+1)/(k*2+1); xs = np.convolve(np.pad(xs, k, mode="edge"), ker, "valid")
    out, cam = [], xs[0]
    for x in xs:   # operator: rusza kamere dopiero gdy twarz wyjdzie poza martwa strefe, potem plynnie dochodzi
        if abs(x-cam) > dead: cam += (x-cam-np.sign(x-cam)*dead)*(1-np.exp(-follow/fps*6))
        out.append(round(float(cam), 4))
    return out

def analyze(src, pdir, mid, info, cb=None, cancel=None, fps=5):
    cb = cb or (lambda *a: None); det = _detector(); w, h = info["w"], info["h"]; sc = min(1, 800/max(w, h)); mw, mh = int(w*sc)//2*2, int(h*sc)//2*2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps={fps},scale={mw}:{mh}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    n = int(info["dur"]*fps)+1; xs, ys, found, prev, i = [], [], 0, None, 0
    try:
        while True:
            if cancel and cancel(): p.kill(); raise RuntimeError("anulowano")
            b = p.stdout.read(mw*mh)
            if len(b) < mw*mh: break
            g = np.frombuffer(b, np.uint8).reshape(mh, mw)   # bez equalizeHist i w 800 px: lapie twarze od ok. 5% szerokosci kadru 16:9
            fs = det.detectMultiScale(g, 1.12, 6, minSize=(max(24, mw//24), max(24, mw//24)))
            if len(fs):
                if prev is not None: fs = sorted(fs, key=lambda r: -r[2]*r[3]+abs((r[0]+r[2]/2)/mw-prev)*mw*mw*.5)   # duza i blisko poprzedniej
                else: fs = sorted(fs, key=lambda r: -r[2]*r[3])
                x, y, fw, fh = fs[0]; prev = (x+fw/2)/mw; xs.append(prev); ys.append((y+fh/2)/mh); found += 1
            else: xs.append(None); ys.append(None)
            i += 1
            if i % 5 == 0: cb(min(.97, i/max(1, n)), f"Szukam twarzy {i}/{n} · znaleziono {found}")
    finally:
        try: p.kill()
        except Exception: pass
    if not found: raise RuntimeError("Nie znaleziono twarzy w tym klipie (reframe zostanie na środku maski / kadru).")
    m = dict(fps=fps, xs=smooth_path(xs, fps), ys=smooth_path(ys, fps, .08), found=round(found/max(1, i), 3), t=time.time())
    with open(fpath(pdir, mid), "w", encoding="utf-8") as f: json.dump(m, f)
    return dict(found=m["found"], frames=i)

class FaceTrack:
    def __init__(self, pdir, mid): self.m = meta(pdir, mid)
    def x(self, ts):
        if not self.m or not self.m.get("xs"): return None
        xs = self.m["xs"]; f = ts*self.m["fps"]; i = int(clamp(f, 0, len(xs)-1)); j = min(i+1, len(xs)-1); a = f-i
        if xs[i] is None or xs[j] is None: return None
        return xs[i]*(1-a)+xs[j]*a
