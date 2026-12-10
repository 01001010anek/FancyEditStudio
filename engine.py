"""FancyEdit Studio - silnik: probe, transkrypcja, wycinanie osoby, style, render."""
import os, sys, re, json, math, subprocess, tempfile, importlib
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
NOWIN = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
FONT_PATH = os.path.join(HERE, "assets", "Poppins-Bold.ttf")
EXIT = 0.18

MODELS = os.path.join(os.path.expanduser("~"), "FancyEditStudio", "models")
def setup_env():
    for sub in ("hf/hub", "u2net", "whisper"): os.makedirs(os.path.join(MODELS, sub), exist_ok=True)
    os.environ["HF_HOME"] = os.path.join(MODELS, "hf"); os.environ["HF_HUB_CACHE"] = os.path.join(MODELS, "hf", "hub")
    os.environ["U2NET_HOME"] = os.path.join(MODELS, "u2net")
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
setup_env()

def run(cmd): return subprocess.run(cmd, check=True, capture_output=True, creationflags=NOWIN)
def have(mod):
    try: importlib.import_module(mod); return True
    except Exception: return False

# ---------------------------------------------------------------- probe / proxy
def ffprobe(path):
    j = json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",path]).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    w, h, rot = int(v["width"]), int(v["height"]), 0
    for sd in (v.get("side_data_list") or []):
        if "rotation" in sd: rot = int(sd["rotation"])
    rot = rot or int((v.get("tags") or {}).get("rotate", 0) or 0)
    if abs(rot) % 180 == 90: w, h = h, w
    dur = float(j["format"].get("duration") or v.get("duration") or 0)
    return dict(w=w, h=h, dur=round(dur, 3), audio=any(s["codec_type"] == "audio" for s in j["streams"]))

def vf_cover(W, H, z=1.0, fps=None):
    f = f"fps={fps}," if fps else ""
    return f"{f}scale={int(W*z)}:{int(H*z)}:force_original_aspect_ratio=increase,crop={W}:{H}"

def make_proxy(src, dst, W=540, H=960):
    run(["ffmpeg","-y","-i",src,"-vf",vf_cover(W,H,1,30),"-c:v","libx264","-preset","veryfast","-crf","26",
         "-pix_fmt","yuv420p","-c:a","aac","-b:a","96k","-movflags","+faststart",dst])

# ---------------------------------------------------------------- transkrypcja
def transcribe(src, lang="pl", model="small", cb=None):
    setup_env()
    cb = cb or (lambda *a: None)
    try: from faster_whisper import WhisperModel
    except Exception as e: raise RuntimeError(f"Brak faster-whisper: {e}")
    tmp = tempfile.mktemp(suffix=".wav")
    run(["ffmpeg","-y","-i",src,"-vn","-ac","1","-ar","16000",tmp])
    cb(.02, "Ładuję model (pierwszy raz pobiera go z internetu)…")
    try: m = WhisperModel(model, device="cpu", compute_type="int8", download_root=os.path.join(MODELS, "whisper"))
    except Exception as e: raise RuntimeError(f"Nie udało się załadować modelu '{model}': {e}. Sprawdź internet albo użyj 'Przygotuj modele'.")
    cb(.08, "Transkrybuję…")
    segs, info = m.transcribe(tmp, language=None if lang == "auto" else lang, word_timestamps=True, vad_filter=True)
    words = []
    for sg in segs:
        for w in (sg.words or []):
            t = w.word.strip()
            if t: words.append(dict(w=t, s=round(w.start,3), e=round(w.end,3), key=False, cut=False))
        if info.duration: cb(min(.98, .08 + .9*sg.end/info.duration), f"Transkrybuję… {len(words)} słów")
    os.remove(tmp)
    return words

def prepare(model="small", cb=None):
    setup_env(); cb = cb or (lambda *a: None)
    cb(.05, "Pobieram model wycinania osoby (~170 MB)…")
    sg = Segmenter("rembg")
    if sg.backend != "rembg": raise RuntimeError("Model wycinania: " + (sg.err or "błąd"))
    _SEG["rembg"] = _SEG["auto"] = sg
    cb(.4, "Pobieram model transkrypcji…")
    from faster_whisper import WhisperModel
    WhisperModel(model, device="cpu", compute_type="int8", download_root=os.path.join(MODELS, "whisper"))
    cb(1, "Gotowe"); return "ok"

# ---------------------------------------------------------------- wycinanie osoby
class Segmenter:
    """rembg (u2net_human_seg) jesli dziala, inaczej GrabCut (bez modeli, slabszy)."""
    def __init__(self, backend="auto"):
        self.session, self.backend, self.err, self.t = None, "grabcut", "", __import__("time").time()
        self.prev, self.n, self.last, self.stride, self.edge, self.soft = None, 0, None, 3, 0.0, 1.0
        if backend in ("auto", "rembg"):
            if not have("rembg"): self.err = "pakiet rembg niedostępny w tej aplikacji"
            else:
                try:
                    from rembg import new_session
                    self.session = new_session("u2net_human_seg"); self.backend = "rembg"
                except Exception as e: self.err = f"{type(e).__name__}: {e}"[:220]
    def reset(self): self.prev, self.n, self.last = None, 0, None
    def mask(self, bgr):
        self.n += 1
        if self.backend == "rembg" and self.last is not None and (self.n-1) % max(1, self.stride) != 0: return self.last
        h, w = bgr.shape[:2]
        sc = (512 if self.backend == "rembg" else 270) / max(h, w)
        small = cv2.resize(bgr, (max(2,int(w*sc)), max(2,int(h*sc))), interpolation=cv2.INTER_AREA)
        m = self._rembg(small) if self.backend == "rembg" else self._grabcut(small)
        if self.prev is not None and self.prev.shape == m.shape: m = 0.6*m + 0.4*self.prev
        self.prev = m
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC)
        thr = .5 + self.edge*.15
        m = np.clip((m - (thr-.15)) / .3, 0, 1)
        if self.soft > 0: m = cv2.GaussianBlur(m, (0, 0), max(.3, w/540*self.soft))
        self.last = m.astype(np.float32)
        return self.last
    def _rembg(self, small):
        from rembg import remove
        pil = Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        return np.asarray(remove(pil, session=self.session, only_mask=True), dtype=np.float32) / 255
    def _grabcut(self, s):
        h, w = s.shape[:2]
        gm = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
        if self.prev is None:  # zalozenie: osoba na srodku kadru
            gm[int(.3*h):, int(.08*w):int(.92*w)] = cv2.GC_PR_FGD
            gm[int(.5*h):, int(.38*w):int(.62*w)] = cv2.GC_FGD
            gm[:int(.12*h), :] = cv2.GC_BGD
        else:
            fg = (self.prev > .5).astype(np.uint8); k = np.ones((9, 9), np.uint8)
            gm[fg > 0] = cv2.GC_PR_FGD
            gm[cv2.erode(fg, k, iterations=2) > 0] = cv2.GC_FGD
            gm[cv2.dilate(fg, k, iterations=3) == 0] = cv2.GC_BGD
        bgd, fgd = np.zeros((1,65)), np.zeros((1,65))
        try: cv2.grabCut(s, gm, None, bgd, fgd, 2, cv2.GC_INIT_WITH_MASK)
        except cv2.error: pass
        return ((gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)).astype(np.float32)

_SEG = {}
def get_seg(b):
    import time
    sg = _SEG.get(b)
    if sg is None or (sg.backend == "grabcut" and b != "grabcut" and time.time() - sg.t > 20): sg = _SEG[b] = Segmenter(b)
    return sg
def seg_note():
    sg = _SEG.get("auto") or _SEG.get("rembg")
    return f"Wycinanie osoby działa w trybie awaryjnym (GrabCut). Powód: {sg.err}" if sg and sg.backend == "grabcut" and sg.err else ""

class LazySeg:
    def __init__(self, o): self.o, self.i = o, None
    def _get(self):
        if self.i is None:
            self.i = get_seg(self.o.get("cutout", "auto")); self.i.reset()
            self.i.stride = {"fast": 3, "good": 2, "best": 1}.get(self.o.get("mask_q", "fast"), 3)
            self.i.edge = float(self.o.get("mask_edge", 0) or 0); self.i.soft = float(self.o.get("mask_soft", 1) or 0)
        return self.i
    def reset(self):
        if self.i: self.i.reset()
    def mask(self, f): return self._get().mask(f)

# ---------------------------------------------------------------- style
STYLES = {
 "studio": dict(name="Studio", desc="Jasno, wielkie słowo za osobą, motion blur",
    grade=dict(b=8, c=1.05, s=.88, tint=(0,0,0), vig=0, spot=False), kmode="behind", kanim="blur", ky=.36, ksize=.30,
    kcolor=(24,24,28), kstroke=0, shear=0, kupper=False, deco=None, accent=(230,45,45),
    cap=dict(color=(255,255,255), hl=(255,80,70), stroke=(0,0,0), upper=False)),
 "spotlight": dict(name="Spotlight", desc="Ciemne tło, światło na osobie, kursywa",
    grade=dict(b=-18, c=1.12, s=.85, tint=(0,0,0), vig=.7, spot=True), kmode="behind", kanim="blur", ky=.34, ksize=.26,
    kcolor=(255,255,255), kstroke=0, shear=.2, kupper=False, deco="plus", accent=(255,214,0),
    cap=dict(color=(255,255,255), hl=(255,214,0), stroke=(0,0,0), upper=False)),
 "glass": dict(name="Glass UI", desc="Szklana karta ze słowem, chłodny grade",
    grade=dict(b=0, c=1.05, s=1.1, tint=(-8,0,12), vig=.2, spot=False), kmode="card", kanim="bounce", ky=.30, ksize=.12,
    kcolor=(255,255,255), kstroke=0, shear=0, kupper=False, deco=None, accent=(80,150,255),
    cap=dict(color=(255,255,255), hl=(120,200,255), stroke=(10,20,50), upper=False)),
 "kinetic": dict(name="Kinetic", desc="Zielony grade, duży napis z odbiciem i pierścieniem",
    grade=dict(b=-6, c=1.08, s=.95, tint=(-8,10,-6), vig=.3, spot=False), kmode="front", kanim="bounce", ky=.28, ksize=.18,
    kcolor=(255,255,255), kstroke=0, shear=0, kupper=True, deco="ring", accent=(200,255,60),
    cap=dict(color=(255,255,255), hl=(200,255,60), stroke=(0,30,0), upper=True)),
 "clean": dict(name="Clean", desc="Sam napis i delikatny grade",
    grade=dict(b=0, c=1.04, s=1.05, tint=(0,0,0), vig=.12, spot=False), kmode="behind", kanim="blur", ky=.36, ksize=.22,
    kcolor=(255,255,255), kstroke=0, shear=0, kupper=False, deco=None, accent=(255,214,0),
    cap=dict(color=(255,255,255), hl=(255,214,0), stroke=(0,0,0), upper=False)),
}
def public_styles():
    return [dict(id=k, name=v["name"], desc=v["desc"], kmode=v["kmode"], ky=v["ky"], kcolor="#%02x%02x%02x" % v["kcolor"],
                 grade=v["grade"], hl="#%02x%02x%02x" % v["cap"]["hl"], accent="#%02x%02x%02x" % v["accent"], upper=v["cap"]["upper"]) for k, v in STYLES.items()]

# ---------------------------------------------------------------- grafika
def ease(p): p = min(max(p,0),1); return 1-(1-p)**3
def back(p, s=1.7): p = min(max(p,0),1)-1; return 1+(s+1)*p**3+s*p**2
def bgr(c): return (int(c[2]), int(c[1]), int(c[0]))
_F = {}
def font(sz):
    sz = max(8, int(sz))
    if sz not in _F: _F[sz] = ImageFont.truetype(FONT_PATH, sz)
    return _F[sz]

def over(dst, spr, x, y, a=1.0):
    H, W = dst.shape[:2]; h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(x,0), max(y,0), min(x+w,W), min(y+h,H)
    if x0 >= x1 or y0 >= y1 or a <= 0: return
    s = spr[y0-y:y1-y, x0-x:x1-x]
    al = (s[..., 3:4].astype(np.float32) / 255) * a
    roi = dst[y0:y1, x0:x1].astype(np.float32)
    dst[y0:y1, x0:x1] = (roi*(1-al) + s[..., 2::-1].astype(np.float32)*al).astype(np.uint8)

def text_sprite(text, size, color, stroke=0, stroke_color=(0,0,0), shear=0):
    f = font(size); lines = text.split("\n"); pad = int(size*.25); lh = int(size*1.15)
    ws = [f.getlength(l) for l in lines]
    Wt = int(max(ws)) + 2*pad + int(abs(shear)*lh*len(lines)); Ht = lh*len(lines) + 2*pad
    im = Image.new("RGBA", (Wt, Ht), tuple(color)+(0,)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((Wt/2 - ws[i]/2, pad + i*lh), l, font=f, fill=tuple(color)+(255,), stroke_width=stroke, stroke_fill=tuple(stroke_color)+(255,))
    if shear: im = im.transform(im.size, Image.AFFINE, (1, shear, -shear*Ht/2, 0, 1, 0), resample=Image.BICUBIC)
    return np.array(im)

def split_balanced(words, n):
    tot = len(" ".join(words)); tgt = tot / n; lines, cur = [], []
    for w in words:
        cur.append(w)
        if len(" ".join(cur)) >= tgt and len(lines) < n-1: lines.append(" ".join(cur)); cur = []
    if cur: lines.append(" ".join(cur))
    return lines

def key_sprite(text, W, H, cfg):
    t = text.upper() if cfg["kupper"] else text
    words = t.split() or [" "]; best = None
    for n in range(1, min(3, len(words))+1):
        lines = split_balanced(words, n)
        wmax = max(font(100).getlength(l) for l in lines)
        size = min(H*cfg["ksize"], 100*W*.88/wmax, H*.4/(1.15*len(lines)))
        if best is None or size > best[0]: best = (size, lines)
    return text_sprite("\n".join(best[1]), best[0], cfg["kcolor"], cfg["kstroke"], shear=cfg["shear"])

_VM = {}
def grade(frame, cfg):
    g = cfg["grade"]; H, W = frame.shape[:2]
    x = np.arange(256, dtype=np.float32); t = g["tint"]
    lut = np.stack([np.clip((x-128)*g["c"]+128+g["b"]+t[i], 0, 255) for i in (2,1,0)], 1).astype(np.uint8)
    img = cv2.LUT(frame, lut.reshape(256,1,3))
    if abs(g["s"]-1) > .01:
        gr = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        img = cv2.addWeighted(img, g["s"], gr, 1-g["s"], 0)
    if g["vig"] > 0:
        k = (W, H, g["vig"], g["spot"])
        if k not in _VM:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); nx = (xx-W/2)/W; ny = (yy-H*.42)/H
            if g["spot"]: v = (1-g["vig"]) + g["vig"]*np.exp(-(nx**2*7 + ny**2*4.5))
            else: v = 1 - g["vig"]*np.clip((nx**2+ny**2)*2.2, 0, 1)
            _VM[k] = v[..., None].astype(np.float32)
        img = (img.astype(np.float32) * _VM[k]).astype(np.uint8)
    return img

def draw_card(img, spr, x, y, a, cfg):
    H, W = img.shape[:2]; h, w = spr.shape[:2]
    if x >= 0 and y >= 0 and x+w <= W and y+h <= H and a > 0:
        msk = Image.new("L", (w, h), 0); ImageDraw.Draw(msk).rounded_rectangle((0,0,w-1,h-1), radius=int(h*.3), fill=255)
        m = np.asarray(msk, np.float32)[..., None] / 255 * a
        roi = img[y:y+h, x:x+w]
        glass = cv2.GaussianBlur(roi, (0,0), max(6, W*.015)).astype(np.float32)*.62 + np.array(bgr(cfg["accent"]), np.float32)*.16 + 255*.2
        img[y:y+h, x:x+w] = (roi*(1-m) + glass*m).astype(np.uint8)
        ov = Image.new("RGBA", (w, h), (0,0,0,0))
        ImageDraw.Draw(ov).rounded_rectangle((1,1,w-2,h-2), radius=int(h*.3), outline=(255,255,255,170), width=max(2, int(W*.003)))
        over(img, np.array(ov), x, y, a)
    over(img, spr, x, y, a)

def draw_key(img, k, t, cfg, W, H):
    p = (t - k["t0"]) / .30
    if p < 0: return
    a = max(0, 1-(t-k["t1"])/EXIT) if t > k["t1"] else 1.0
    if a <= 0: return
    pe = ease(p); spr = k["spr"]; h, w = spr.shape[:2]
    sc = .55 + .45*back(p) if cfg["kanim"] == "bounce" else 1.18 - .18*pe
    nw, nh = max(2, int(w*sc)), max(2, int(h*sc))
    s2 = cv2.resize(spr, (nw, nh), interpolation=cv2.INTER_LINEAR)
    if cfg["kanim"] == "blur" and pe < 1:
        kk = int(W*.06*(1-pe)) | 1
        s2 = cv2.filter2D(s2, -1, np.ones((1, kk), np.float32)/kk)
    x, y = (W-nw)//2, int(cfg["ky"]*H - nh/2)
    if cfg["kmode"] == "card": draw_card(img, s2, x, y, a*min(1, pe*1.5), cfg)
    else: over(img, s2, x, y, a*min(1, pe*1.5))
    acc = bgr(cfg["accent"])
    if cfg["deco"] == "plus" and a >= 1:
        for i, (fx, fy) in enumerate([(.96,.05),(.03,.82),(.82,.97)]):
            cx, cy = x+int(nw*fx), y+int(nh*fy); r = int(W*.022*(.8+.2*math.sin(t*8+i))*pe)
            cv2.line(img,(cx-r,cy),(cx+r,cy),acc,max(2,r//3),cv2.LINE_AA); cv2.line(img,(cx,cy-r),(cx,cy+r),acc,max(2,r//3),cv2.LINE_AA)
    if cfg["deco"] == "ring" and a >= 1:
        cv2.ellipse(img, (W//2, int(cfg["ky"]*H)), (int(nw*.56), int(nh*.5)), -8, 0, int(300*pe), acc, max(4, int(W*.008)), cv2.LINE_AA)

def cap_sprite(texts, active, W, cfg):
    size = int(W*.072)
    for _ in range(2):
        f = font(size); gap = int(size*.28); ws = [f.getlength(w) for w in texts]
        tot = sum(ws) + gap*(len(texts)-1); pad = int(size*.35)
        if tot + 2*pad <= W*.94: break
        size = int(size * W*.94 / (tot+2*pad))
    Wt, Ht = int(tot)+2*pad, int(size*1.4)+2*pad
    im = Image.new("RGBA", (Wt, Ht), (255,255,255,0)); d = ImageDraw.Draw(im); x = pad; c = cfg["cap"]
    for i, w in enumerate(texts):
        d.text((x, pad), w, font=f, fill=tuple(c["hl"] if i == active else c["color"])+(255,), stroke_width=max(3, size//12), stroke_fill=tuple(c["stroke"])+(255,))
        x += ws[i] + gap
    return np.array(im)

def draw_caps(img, t, ctx, W, H):
    cfg = ctx["cfg"]
    for ci, c in enumerate(ctx["chunks"]):
        if c["t0"] <= t < c["t1"]:
            act = max([i for i, w in enumerate(c["words"]) if w["s"] <= t] or [0])
            key = (ci, act, W)
            if key not in ctx["capcache"]:
                tx = [w["w"].upper() if cfg["cap"]["upper"] else w["w"] for w in c["words"]]
                ctx["capcache"][key] = cap_sprite(tx, act, W, cfg)
            spr = ctx["capcache"][key]; pop = ease((t-c["t0"])/.12); sc = .85 + .15*pop
            if sc < .999: spr = cv2.resize(spr, (int(spr.shape[1]*sc), int(spr.shape[0]*sc)))
            over(img, spr, (W-spr.shape[1])//2, int(.74*H - spr.shape[0]/2), pop)
            return

_BG = {}
def hexbgr(h):
    h = (h or "#000000").lstrip("#"); h = h if len(h) == 6 else "000000"
    return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))
def make_bg(frame, o, W, H):
    mode = o.get("bg", "none")
    if mode == "blur":
        small = cv2.GaussianBlur(cv2.resize(frame, (max(2, W//6), max(2, H//6))), (0, 0), 3)
        return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
    if mode == "color":
        k = ("c", W, H, o.get("bg_color"), o.get("bg_color2"))
        if k not in _BG:
            c1 = np.array(hexbgr(o.get("bg_color")), np.float32); c2 = np.array(hexbgr(o.get("bg_color2")), np.float32) if o.get("bg_color2") else c1
            t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            _BG[k] = np.repeat((c1*(1-t) + c2*t).astype(np.uint8), W, axis=1)
        return _BG[k]
    if mode == "image" and o.get("bg_image_path"):
        k = ("i", W, H, o["bg_image_path"])
        if k not in _BG:
            im = cv2.imread(o["bg_image_path"])
            if im is None: return frame
            sc = max(W/im.shape[1], H/im.shape[0]); im = cv2.resize(im, (int(im.shape[1]*sc)+1, int(im.shape[0]*sc)+1))
            y, x = (im.shape[0]-H)//2, (im.shape[1]-W)//2; _BG[k] = im[y:y+H, x:x+W].copy()
        return _BG[k]
    return frame

def compose(frame, t, ctx):
    cfg, o, seg = ctx["cfg"], ctx["opts"], ctx["seg"]; H, W = frame.shape[:2]
    bgmode = o.get("bg", "none")
    act = [k for k in ctx["keys"] if k["t0"] <= t <= k["t1"] + EXIT]
    behind = bool(act) and cfg["kmode"] == "behind"
    gf = grade(frame, cfg)
    if bgmode == "none" and not behind:
        seg.reset(); out = gf
    else:
        plate = gf if bgmode == "none" else make_bg(frame, o, W, H)
        if bgmode in ("blur", "image"): plate = grade(plate, cfg)
        comp = plate.copy()
        if behind:
            for k in act: draw_key(comp, k, t, cfg, W, H)
        m = seg.mask(frame)[..., None]
        out = (comp.astype(np.float32)*(1-m) + gf.astype(np.float32)*m).astype(np.uint8)
    if act and not behind:
        for k in act: draw_key(out, k, t, cfg, W, H)
    if ctx["captions"]: draw_caps(out, t, ctx, W, H)
    return out

# ---------------------------------------------------------------- os czasu / ctx
def build_ctx(P, W, H, fps):
    words, opts = P.get("words", []), P.get("opts", {})
    cfg = dict(STYLES.get(P.get("style"), STYLES["studio"]))
    if opts.get("ky") not in (None, ""): cfg["ky"] = float(opts["ky"])
    if opts.get("kplace") in ("behind", "front"): cfg["kmode"] = opts["kplace"]
    dur = float(P.get("dur", 0)); trim = P.get("trim") or [0, dur]
    segs = [[trim[0], trim[1]]]
    cuts = [(w["s"], w["e"]) for w in words if w.get("cut")]
    gap = float(opts.get("gap", 0) or 0)
    if gap > 0:
        ws = [w for w in words if not w.get("cut")]
        cuts += [(a["e"]+.12, b["s"]-.12) for a, b in zip(ws, ws[1:]) if b["s"]-a["e"] > gap and a["e"] >= trim[0] and b["s"] <= trim[1]]
    for cs, ce in cuts:
        new = []
        for s, e in segs:
            if ce <= s or cs >= e: new.append([s, e]); continue
            if cs > s: new.append([s, cs])
            if ce < e: new.append([ce, e])
        segs = new
    out, off = [], 0.0
    for s, e in segs:
        n = int(round((e-s)*fps))
        if n >= 2: out.append(dict(s=s, n=n, off=off, d=n/fps)); off += n/fps
    kept = []
    for w in words:
        if w.get("cut"): continue
        mid = (w["s"]+w["e"])/2
        for sg in out:
            if sg["s"] <= mid < sg["s"]+sg["d"]:
                kept.append(dict(w=w["w"], key=w.get("key"), s=sg["off"]+max(0, w["s"]-sg["s"]), e=sg["off"]+min(sg["d"], w["e"]-sg["s"]))); break
    keys, grp = [], []
    def flush():
        if grp:
            t = " ".join(g["w"].strip(".,!?;:") for g in grp)
            keys.append(dict(t0=max(0, grp[0]["s"]-.05), t1=grp[-1]["e"]+.6, spr=key_sprite(t, W, H, cfg)))
    for w in kept:
        if w["key"] and grp and w["s"]-grp[-1]["e"] < .5: grp.append(w)
        elif w["key"]: flush(); grp = [w]
        else: flush(); grp = []
    flush()
    chunks, cur, cw_max = [], [], max(1, int(opts.get("cap_words", 3) or 3))
    for w in kept:
        if cur and (len(cur) >= cw_max or w["s"]-cur[-1]["e"] > .45 or re.search(r"[.!?…]$", cur[-1]["w"])): chunks.append(cur); cur = []
        cur.append(w)
    if cur: chunks.append(cur)
    ch = [dict(words=c, t0=c[0]["s"], t1=c[-1]["e"]+.25) for c in chunks]
    for i in range(len(ch)-1): ch[i]["t1"] = min(ch[i]["t1"], ch[i+1]["t0"])
    return dict(cfg=cfg, segs=out, keys=keys, chunks=ch, capcache={}, captions=opts.get("caption", True),
                seg=LazySeg(opts), opts=opts, total=off, kept=kept)

def read_frames(src, s, n, W, H, fps, z):
    dec = subprocess.Popen(["ffmpeg","-v","error","-ss",f"{s:.4f}","-i",src,"-frames:v",str(n),"-vf",vf_cover(W,H,z,fps),
                            "-f","rawvideo","-pix_fmt","bgr24","-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    sz, last = W*H*3, None
    for _ in range(n):
        b = dec.stdout.read(sz)
        if len(b) == sz: last = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
        if last is None: break
        yield last
    dec.stdout.close(); dec.wait()

# ---------------------------------------------------------------- render
def render(P, src, out_path, preview=False, cb=None):
    opts = P.get("opts", {}); info = ffprobe(src)
    H = 960 if preview else int(opts.get("h", 1920)); W = H*9//16; fps = 24 if preview else int(opts.get("fps", 30))
    P = dict(P); P.setdefault("dur", info["dur"])
    ctx = build_ctx(P, W, H, fps); segs = ctx["segs"]
    if not segs: raise RuntimeError("Brak materiału do wyrenderowania (trim/cięcia).")
    punch = float(opts.get("punch", 1.06)); total = sum(s["n"] for s in segs)
    vtmp = out_path + ".v.mp4"
    enc = subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(fps),"-i","-",
        "-c:v","libx264","-preset","veryfast","-crf","24" if preview else "17","-pix_fmt","yuv420p",vtmp], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    done = 0
    for i, sg in enumerate(segs):
        z = punch if i % 2 == 1 else 1.0
        for j, fr in enumerate(read_frames(src, sg["s"], sg["n"], W, H, fps, z)):
            enc.stdin.write(compose(fr, sg["off"] + j/fps, ctx).tobytes()); done += 1
            if cb and done % 5 == 0: cb(done/total*.92)
    enc.stdin.close(); enc.wait()
    music = opts.get("music_path")
    if not info["audio"] and not music: os.replace(vtmp, out_path); return out_path
    tot = ctx["total"]; fc = []
    if info["audio"]:
        for i, sg in enumerate(segs): fc.append(f"[1:a]atrim=start={sg['s']:.4f}:duration={sg['d']:.4f},asetpts=PTS-STARTPTS[a{i}]")
        dn = {"light": ",afftdn=nr=6:nf=-50", "strong": ",afftdn=nr=14:nf=-40"}.get(opts.get("denoise", "light"), "")
        fc.append("".join(f"[a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1[cat]")
        fc.append(f"[cat]highpass=f=80{dn},acompressor=threshold=-18dB:ratio=3:attack=5:release=120[voice]")
    cmd = ["ffmpeg","-y","-i",vtmp,"-i",src]
    if music:
        cmd += ["-stream_loop","-1","-i",music]
        fc.append(f"[2:a]volume={float(opts.get('music_vol',.18))},atrim=duration={tot:.3f},afade=t=out:st={max(0,tot-1.5):.3f}:d=1.5[m]")
        if info["audio"]:
            fc += ["[voice]asplit=2[v1][v2]", "[m][v1]sidechaincompress=threshold=0.04:ratio=10:attack=20:release=300[md]",
                   "[v2][md]amix=inputs=2:duration=first:normalize=0[mix]", "[mix]loudnorm=I=-14:TP=-1.5:LRA=11[aout]"]
        else: fc.append("[m]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    else: fc.append("[voice]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    cmd += ["-filter_complex",";".join(fc),"-map","0:v","-map","[aout]","-c:v","copy","-c:a","aac","-b:a","192k","-shortest",out_path]
    run(cmd); os.remove(vtmp)
    if cb: cb(1)
    return out_path

def preview_frame(P, src, t_src, W=540, H=960, mask_view=False):
    P = dict(P); P.setdefault("dur", ffprobe(src)["dur"])
    ctx = build_ctx(P, W, H, 30); segs = ctx["segs"]
    if not segs: raise RuntimeError("Brak materiału.")
    zi, t_out, sg, ts = 0, 0.0, segs[0], segs[0]["s"]
    for i, s in enumerate(segs):
        if s["s"] <= t_src < s["s"]+s["d"]: zi, sg, t_out, ts = i, s, s["off"]+t_src-s["s"], t_src; break
    z = float(P.get("opts", {}).get("punch", 1.06)) if zi % 2 else 1.0
    fr = next(read_frames(src, ts, 1, W, H, 30, z))
    img = cv2.cvtColor((ctx["seg"].mask(fr)*255).astype(np.uint8), cv2.COLOR_GRAY2BGR) if mask_view else compose(fr, t_out, ctx)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return buf.tobytes()

def srt(P):
    P = dict(P); ctx = build_ctx(P, 108, 192, 30)
    ts = lambda t: "%02d:%02d:%02d,%03d" % (int(t//3600), int(t//60) % 60, int(t) % 60, int(round((t % 1)*1000)) % 1000)
    return "\n".join(f"{i}\n{ts(c['t0'])} --> {ts(c['t1'])}\n" + " ".join(w["w"] for w in c["words"]) + "\n" for i, c in enumerate(ctx["chunks"], 1))

def peaks(src, per_s=50):
    raw = subprocess.run(["ffmpeg","-v","error","-i",src,"-vn","-ac","1","-ar","8000","-f","s16le","-"], capture_output=True, creationflags=NOWIN).stdout
    a = np.abs(np.frombuffer(raw, np.int16).astype(np.float32)) / 32768
    n = int(len(a)/8000*per_s)
    if n < 1: return []
    bs = len(a)//n; p = a[:bs*n].reshape(n, bs).max(1)
    return [int(min(255, x*255*1.8)) for x in p]
