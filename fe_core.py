"""FancyEdit 3.1 - rdzen graficzny: kolory, look (tlo/osoba/grade), slowa-klucze, napisy, przejscia."""
import os, sys, re, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
NOWIN = 0x08000000 if os.name == "nt" else 0
USER = os.path.join(os.path.expanduser("~"), "FancyEditStudio")
MODELS = os.path.join(USER, "models"); BRAND = os.path.join(USER, "brand"); FONTS = os.path.join(BRAND, "fonts")
for d in (MODELS, BRAND, FONTS): os.makedirs(d, exist_ok=True)
FONT_PATH = os.path.join(HERE, "assets", "Poppins-Bold.ttf")
os.environ["HF_HOME"] = os.path.join(MODELS, "hf"); os.makedirs(os.path.join(MODELS, "hf"), exist_ok=True); os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
EXIT = .18

# ------------------------------------------------------------------ podstawy
def ease(p): p = min(max(p, 0), 1); return 1-(1-p)**3
def back(p, s=1.7): p = min(max(p, 0), 1)-1; return 1+(s+1)*p**3+s*p**2
def clamp(x, a=0, b=1): return max(a, min(b, x))
def hexrgb(h, d=(255,255,255)):
    if isinstance(h, (tuple, list)): return tuple(int(x) for x in h[:3])
    h = (h or "").lstrip("#")
    if len(h) == 3: h = "".join(c*2 for c in h)
    try: return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16))
    except Exception: return d
def hexbgr(h, d=(0,0,0)): r = hexrgb(h, d[::-1]); return (r[2], r[1], r[0])
def bgr(c): return (int(c[2]), int(c[1]), int(c[0]))

_F = {}
def font(sz, name=None):
    path = FONT_PATH
    if name and name != "Poppins":
        c = os.path.join(FONTS, os.path.basename(name))
        if os.path.exists(c): path = c
    k = (max(8, int(sz)), path)
    if k not in _F:
        try: _F[k] = ImageFont.truetype(path, k[0])
        except Exception: _F[k] = ImageFont.truetype(FONT_PATH, k[0])
    return _F[k]

def over(dst, spr, x, y, a=1.0):
    H, W = dst.shape[:2]; h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(x,0), max(y,0), min(x+w,W), min(y+h,H)
    if x0 >= x1 or y0 >= y1 or a <= 0: return
    s = spr[y0-y:y1-y, x0-x:x1-x]
    al = (s[..., 3:4].astype(np.float32)/255)*min(1, a)
    roi = dst[y0:y1, x0:x1].astype(np.float32)
    dst[y0:y1, x0:x1] = (roi*(1-al) + s[..., 2::-1].astype(np.float32)*al).astype(np.uint8)

_TS = {}
def text_sprite(text, size, color, stroke=0, stroke_color=(0,0,0), shear=0, fontname=None, shadow=0):
    k = (text, int(size), tuple(color), stroke, tuple(stroke_color), round(shear,2), fontname, shadow)
    if k in _TS: return _TS[k]
    f = font(size, fontname); lines = text.split("\n"); pad = int(size*.3)+shadow*2; lh = int(size*1.15)
    ws = [f.getlength(l) for l in lines]
    Wt = int(max(ws))+2*pad+int(abs(shear)*lh*len(lines)); Ht = lh*len(lines)+2*pad
    im = Image.new("RGBA", (Wt, Ht), tuple(color)+(0,)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((Wt/2-ws[i]/2, pad+i*lh), l, font=f, fill=tuple(color)+(255,), stroke_width=stroke, stroke_fill=tuple(stroke_color)+(255,))
    if shear: im = im.transform(im.size, Image.AFFINE, (1, shear, -shear*Ht/2, 0, 1, 0), resample=Image.BICUBIC)
    if shadow:
        a = np.array(im)[..., 3].astype(np.float32)/255
        sh = cv2.GaussianBlur(a, (0,0), max(1.5, size/18)); M = np.float32([[1,0,0],[0,1,shadow]]); sh = cv2.warpAffine(sh, M, (Wt, Ht))
        base = Image.fromarray(np.dstack([np.zeros_like(sh, np.uint8)]*3+[(np.clip(sh*1.4,0,1)*200).astype(np.uint8)]), "RGBA")
        im = Image.alpha_composite(base, im)
    out = np.array(im)
    if len(_TS) > 500: _TS.clear()
    _TS[k] = out; return out

def split_balanced(words, n):
    tgt = len(" ".join(words))/n; lines, cur = [], []
    for w in words:
        cur.append(w)
        if len(" ".join(cur)) >= tgt and len(lines) < n-1: lines.append(" ".join(cur)); cur = []
    if cur: lines.append(" ".join(cur))
    return lines

def fit_lines(text, maxw, size, maxh=None, fontname=None, maxlines=3):
    words = text.split() or [" "]; best = None
    for n in range(1, min(maxlines, len(words))+1):
        lines = split_balanced(words, n); wmax = max(font(100, fontname).getlength(l) for l in lines)
        sz = min(size, 100*maxw/wmax)
        if maxh: sz = min(sz, maxh/(1.15*len(lines)))
        if best is None or sz > best[0]: best = (sz, lines)
    return best

# ------------------------------------------------------------------ style slow-kluczy i napisow
STYLES = {
 "studio": dict(name="Studio", desc="Wielkie słowo za osobą, motion blur", kmode="behind", kanim="blur", ky=.36, ksize=.30, kcolor=(24,24,28), kstroke=0, shear=0, kupper=False, deco=None, accent=(230,45,45), cap=dict(color=(255,255,255), hl=(255,80,70), stroke=(0,0,0), upper=False)),
 "spotlight": dict(name="Spotlight", desc="Kursywa i plusy, światło", kmode="behind", kanim="blur", ky=.34, ksize=.26, kcolor=(255,255,255), kstroke=0, shear=.2, kupper=False, deco="plus", accent=(255,214,0), cap=dict(color=(255,255,255), hl=(255,214,0), stroke=(0,0,0), upper=False)),
 "glass": dict(name="Glass UI", desc="Szklana karta ze słowem", kmode="card", kanim="bounce", ky=.30, ksize=.12, kcolor=(255,255,255), kstroke=0, shear=0, kupper=False, deco=None, accent=(80,150,255), cap=dict(color=(255,255,255), hl=(120,200,255), stroke=(10,20,50), upper=False)),
 "kinetic": dict(name="Kinetic", desc="Duży napis z pierścieniem", kmode="front", kanim="bounce", ky=.28, ksize=.18, kcolor=(255,255,255), kstroke=0, shear=0, kupper=True, deco="ring", accent=(200,255,60), cap=dict(color=(255,255,255), hl=(200,255,60), stroke=(0,30,0), upper=True)),
 "clean": dict(name="Clean", desc="Prosty biały napis", kmode="behind", kanim="blur", ky=.36, ksize=.22, kcolor=(255,255,255), kstroke=0, shear=0, kupper=False, deco=None, accent=(255,214,0), cap=dict(color=(255,255,255), hl=(255,214,0), stroke=(0,0,0), upper=False)),
}
def public_styles():
    h = lambda c: "#%02x%02x%02x" % tuple(c)
    return [dict(id=k, name=v["name"], desc=v["desc"], kmode=v["kmode"], ky=v["ky"], kcolor=h(v["kcolor"]), accent=h(v["accent"]), color=h(v["cap"]["color"]), hl=h(v["cap"]["hl"]), stroke=h(v["cap"]["stroke"]), upper=v["cap"]["upper"]) for k, v in STYLES.items()]

def make_cfg(P):
    st = dict(STYLES.get(P.get("style"), STYLES["studio"])); st["cap"] = dict(st["cap"])
    k, c = P.get("key") or {}, P.get("cap") or {}
    if k.get("place") in ("behind", "front"): st["kmode"] = k["place"]
    if k.get("ky") not in (None, ""): st["ky"] = float(k["ky"])
    if k.get("color"): st["kcolor"] = hexrgb(k["color"])
    if k.get("accent"): st["accent"] = hexrgb(k["accent"])
    if k.get("size"): st["ksize"] = float(k["size"])
    st["kfont"] = k.get("font")
    for f in ("color", "hl", "stroke"):
        if c.get(f): st["cap"][f] = hexrgb(c[f])
    if "upper" in c: st["cap"]["upper"] = bool(c["upper"])
    st["capc"] = dict(on=c.get("on", True), words=max(1, int(c.get("words", 3) or 3)), y=float(c.get("y", .74)), size=float(c.get("size", .072)),
                      anim=c.get("anim", "pop"), font=c.get("font"), safe=c.get("safe", True), avoid=c.get("avoid", False), cps=float(c.get("cps", 17) or 17), shadow=int(c.get("shadow", 3)), box=bool(c.get("box")))
    return st

def key_sprite(text, W, H, cfg):
    t = text.upper() if cfg["kupper"] else text
    sz, lines = fit_lines(t, W*.88, H*cfg["ksize"], H*.4, cfg.get("kfont"))
    return text_sprite("\n".join(lines), sz, cfg["kcolor"], cfg["kstroke"], shear=cfg["shear"], fontname=cfg.get("kfont"))

def draw_card(img, spr, x, y, a, cfg):
    H, W = img.shape[:2]; h, w = spr.shape[:2]
    if x >= 0 and y >= 0 and x+w <= W and y+h <= H and a > 0:
        msk = Image.new("L", (w, h), 0); ImageDraw.Draw(msk).rounded_rectangle((0,0,w-1,h-1), radius=int(h*.3), fill=255)
        m = np.asarray(msk, np.float32)[..., None]/255*a; roi = img[y:y+h, x:x+w]
        glass = cv2.GaussianBlur(roi, (0,0), max(6, W*.015)).astype(np.float32)*.62 + np.array(bgr(cfg["accent"]), np.float32)*.16 + 255*.2
        img[y:y+h, x:x+w] = (roi*(1-m) + glass*m).astype(np.uint8)
        ov = Image.new("RGBA", (w, h), (0,0,0,0)); ImageDraw.Draw(ov).rounded_rectangle((1,1,w-2,h-2), radius=int(h*.3), outline=(255,255,255,170), width=max(2, int(W*.003)))
        over(img, np.array(ov), x, y, a)
    over(img, spr, x, y, a)

def draw_key(img, k, t, cfg, W, H):
    p = (t-k["t0"])/.30
    if p < 0: return
    a = max(0, 1-(t-k["t1"])/EXIT) if t > k["t1"] else 1.0
    if a <= 0: return
    pe = ease(p); spr = k["spr"]; h, w = spr.shape[:2]
    sc = .55+.45*back(p) if cfg["kanim"] == "bounce" else 1.18-.18*pe
    nw, nh = max(2, int(w*sc)), max(2, int(h*sc)); s2 = cv2.resize(spr, (nw, nh), interpolation=cv2.INTER_LINEAR)
    if cfg["kanim"] == "blur" and pe < 1:
        kk = int(W*.06*(1-pe)) | 1; s2 = cv2.filter2D(s2, -1, np.ones((1, kk), np.float32)/kk)
    x, y = (W-nw)//2, int(cfg["ky"]*H-nh/2)
    if cfg["kmode"] == "card": draw_card(img, s2, x, y, a*min(1, pe*1.5), cfg)
    else: over(img, s2, x, y, a*min(1, pe*1.5))
    acc = bgr(cfg["accent"])
    if cfg["deco"] == "plus" and a >= 1:
        for i, (fx, fy) in enumerate([(.96,.05),(.03,.82),(.82,.97)]):
            cx, cy = x+int(nw*fx), y+int(nh*fy); r = int(W*.022*(.8+.2*math.sin(t*8+i))*pe)
            cv2.line(img,(cx-r,cy),(cx+r,cy),acc,max(2,r//3),cv2.LINE_AA); cv2.line(img,(cx,cy-r),(cx,cy+r),acc,max(2,r//3),cv2.LINE_AA)
    if cfg["deco"] == "ring" and a >= 1:
        cv2.ellipse(img, (W//2, int(cfg["ky"]*H)), (int(nw*.56), int(nh*.5)), -8, 0, int(300*pe), acc, max(4, int(W*.008)), cv2.LINE_AA)

# ------------------------------------------------------------------ napisy
def build_chunks(words, cfg):
    cw = cfg["capc"]["words"]; ch, cur = [], []
    for w in words:
        if cur and (len(cur) >= cw or w["s"]-cur[-1]["e"] > .45 or re.search(r"[.!?…]$", cur[-1]["w"])): ch.append(cur); cur = []
        cur.append(w)
    if cur: ch.append(cur)
    out = [dict(words=c, t0=c[0]["s"], t1=c[-1]["e"]+.25) for c in ch]
    for i, c in enumerate(out):  # minimalny czas czytania (CPS)
        need = max(.4, sum(len(w["w"])+1 for w in c["words"])/cfg["capc"]["cps"])
        nxt = out[i+1]["t0"] if i+1 < len(out) else 1e9
        c["t1"] = min(max(c["t1"], c["t0"]+need), nxt)
    return out

def cap_sprite(texts, active, W, cfg):
    cc, c = cfg["capc"], cfg["cap"]; size = int(W*cc["size"])
    for _ in range(2):
        f = font(size, cc["font"]); gap = int(size*.28); ws = [f.getlength(w) for w in texts]; tot = sum(ws)+gap*(len(texts)-1); pad = int(size*.35)+cc["shadow"]*2
        if tot+2*pad <= W*.86: break
        size = int(size*W*.86/(tot+2*pad))
    Wt, Ht = int(tot)+2*pad, int(size*1.4)+2*pad
    im = Image.new("RGBA", (Wt, Ht), (255,255,255,0)); d = ImageDraw.Draw(im); x = pad
    for i, w in enumerate(texts):
        if cc.get("box") and i == active:   # tlo pod aktywnym slowem (styl "karaoke")
            bx = d.textbbox((x, pad), w, font=f); e = size*.14
            d.rounded_rectangle((bx[0]-e, bx[1]-e*.8, bx[2]+e, bx[3]+e*.8), radius=int(size*.22), fill=tuple(c["hl"])+(255,))
            d.text((x, pad), w, font=f, fill=tuple(c["stroke"])+(255,))
        else: d.text((x, pad), w, font=f, fill=tuple(c["hl"] if i == active else c["color"])+(255,), stroke_width=max(2, size//14) if cc["shadow"] >= 0 else 0, stroke_fill=tuple(c["stroke"])+(255,))
        x += ws[i]+gap
    arr = np.array(im)
    if cc["shadow"] > 0:
        a = arr[..., 3].astype(np.float32)/255; sh = cv2.GaussianBlur(a, (0,0), max(1.5, size/16)); sh = cv2.warpAffine(sh, np.float32([[1,0,0],[0,1,cc["shadow"]]]), (Wt, Ht))
        base = np.dstack([np.zeros((Ht, Wt, 3), np.uint8), (np.clip(sh*1.3, 0, 1)*190).astype(np.uint8)])
        arr = np.array(Image.alpha_composite(Image.fromarray(base, "RGBA"), im))
    return arr

def head_box(m):
    """Gorna czesc maski osoby -> (y_top, y_bottom_glowy) w ulamkach wysokosci; None gdy brak."""
    if m is None: return None
    small = cv2.resize(m, (48, 85)); rows = np.where((small > .5).sum(1) > 2)[0]
    if len(rows) == 0: return None
    return rows[0]/85, min(1, rows[0]/85 + .30)

def draw_caps(img, t, ctx, W, H, mask=None):
    cfg = ctx["cfg"]; cc = cfg["capc"]
    for ci, c in enumerate(ctx["chunks"]):
        if c["t0"] <= t < c["t1"]:
            act = max([i for i, w in enumerate(c["words"]) if w["s"] <= t] or [0]); key = (ci, act, W, cc["size"])
            if key not in ctx["capcache"]:
                tx = [w["w"].upper() if cfg["cap"]["upper"] else w["w"] for w in c["words"]]; ctx["capcache"][key] = cap_sprite(tx, act, W, cfg)
            spr = ctx["capcache"][key]; q = (t-c["t0"])/.14; pop = ease(q)
            if cc["anim"] == "pop": sc = .85+.15*pop
            else: sc = 1.0
            if sc < .999: spr = cv2.resize(spr, (int(spr.shape[1]*sc), int(spr.shape[0]*sc)))
            yc = cc["y"]
            if cc["avoid"]:
                if ci not in ctx["capy"]:
                    hb = head_box(mask); y = yc
                    if hb and hb[0]-.04 <= y <= hb[1]: y = hb[0]-.09 if hb[0] > .2 else hb[1]+.09
                    ctx["capy"][ci] = y
                yc = ctx["capy"][ci]
            if cc["safe"]: yc = clamp(yc, .12, .76)
            dy = int((1-pop)*H*.025) if cc["anim"] == "rise" else 0
            a = pop if cc["anim"] in ("pop", "fade", "rise") else 1
            over(img, spr, (W-spr.shape[1])//2, int(yc*H-spr.shape[0]/2)+dy, a); return

# ------------------------------------------------------------------ grade / look
GRADE0 = dict(b=0, c=1, s=1, temp=0, tint=0, vig=0, grain=0, sharp=0, lift=0, gamma=1, gain=1, sh=0, hl=0, hue=0, la=0, ga=0)
_VM = {}; _NZ = {}
def grade_lut(g):
    """Krzywe per kanal (BGR) w jednej tablicy 256x3: ekspozycja/kontrast/temperatura, cienie/swiatla, lift/gamma/gain z kolorami (kola barw)."""
    x = np.arange(256, dtype=np.float32); offs = (g["b"]-g["temp"]*18, g["b"]+g["tint"]*14, g["b"]+g["temp"]*18)
    lc = np.array(hexbgr(g.get("lc") or "#808080", (128,128,128)), np.float32)/255; gc = np.array(hexbgr(g.get("gc") or "#808080", (128,128,128)), np.float32)/255
    out = []
    for ch in range(3):
        y = np.clip((x-128)*g["c"]+128+offs[ch], 0, 255)/255
        y = y+g["sh"]*.3*(1-y)**3-g["hl"]*.3*y**3   # podnies cienie / przyciagnij swiatla
        lo = g["lift"]*.35+g["la"]*.35*(lc[ch]-lc.mean()); hi = g["gain"]*(1+g["ga"]*.6*(gc[ch]-gc.mean()))
        y = np.clip(lo+y*(hi-lo), 0, 1)**(1/max(.2, g["gamma"]))
        out.append(np.clip(y*255, 0, 255))
    return np.stack(out, 1).astype(np.uint8)
def grade(img, g):
    g = {**GRADE0, **(g or {})}
    if all(abs(float(g[k])-GRADE0[k]) < 1e-3 for k in GRADE0): return img.copy()
    H, W = img.shape[:2]
    out = cv2.LUT(img, grade_lut(g).reshape(256, 1, 3))
    if abs(g["hue"]) > .5:
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV); hsv[..., 0] = ((hsv[..., 0].astype(np.int16)+int(g["hue"]/2)) % 180).astype(np.uint8); out = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    if abs(g["s"]-1) > .01:
        gr = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); out = cv2.addWeighted(out, g["s"], gr, 1-g["s"], 0)
    if g["sharp"] > 0: out = cv2.addWeighted(out, 1+g["sharp"], cv2.GaussianBlur(out, (0,0), 2), -g["sharp"], 0)
    if g["vig"] > 0:
        k = (W, H, g["vig"])
        if k not in _VM:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); _VM[k] = (1-g["vig"]*np.clip((((xx-W/2)/W)**2+((yy-H*.45)/H)**2)*2.4, 0, 1))[..., None].astype(np.float32)
        out = (out.astype(np.float32)*_VM[k]).astype(np.uint8)
    if g["grain"] > 0:
        k = (W, H, int(np.random.randint(0, 4)))
        if k not in _NZ: _NZ[k] = np.random.normal(0, 1, (H, W, 1)).astype(np.float32)
        out = np.clip(out.astype(np.float32)+_NZ[k]*g["grain"]*14, 0, 255).astype(np.uint8)
    return out

_BG = {}
def bg_plate(frame, bg, W, H, mfeed=None):
    mode = bg.get("mode", "none")
    if mode == "blur":
        small = cv2.GaussianBlur(cv2.resize(frame, (max(2, W//6), max(2, H//6))), (0,0), 3); return cv2.resize(small, (W, H))
    if mode == "color":
        k = ("c", W, H, bg.get("color"), bg.get("color2"))
        if k not in _BG:
            c1 = np.array(hexbgr(bg.get("color", "#000000")), np.float32); c2 = np.array(hexbgr(bg["color2"]), np.float32) if bg.get("color2") else c1
            t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]; _BG[k] = np.repeat((c1*(1-t)+c2*t).astype(np.uint8), W, axis=1)
        return _BG[k].copy()
    if mode in ("image", "video") and mfeed is not None: return mfeed
    return frame

def shift(m, dx, dy): return cv2.warpAffine(m, np.float32([[1,0,dx],[0,1,dy]]), (m.shape[1], m.shape[0]))

def apply_look(frame, m, look, W, H, bgmedia=None, behind=None):
    """frame BGR (W,H), m float maska lub None. behind(canvas) rysuje slowa-klucze za osoba."""
    look = look or {}; bg = look.get("bg") or {}; pf = look.get("person") or {}; gp = look.get("gp"); gb = look.get("gb")
    mode = bg.get("mode", "none"); fx = any(pf.get(k) for k in ("shadow", "outline", "rim")) or abs(pf.get("scale", 1)-1) > .001 or pf.get("dx") or pf.get("dy")
    person = grade(frame, gp)
    if m is None or (mode == "none" and behind is None and not fx and not gb): return person
    plate = bg_plate(frame, bg, W, H, bgmedia)
    plate = grade(plate, gb if gb else gp) if mode in ("none", "blur", "image", "video") else plate
    if fx and (abs(pf.get("scale", 1)-1) > .001 or pf.get("dx") or pf.get("dy")):
        s = float(pf.get("scale", 1)); M = np.float32([[s,0,(1-s)*W/2+pf.get("dx", 0)*W],[0,s,(1-s)*H+pf.get("dy", 0)*H]])
        person = cv2.warpAffine(person, M, (W, H), borderMode=cv2.BORDER_REPLICATE); m = cv2.warpAffine(m, M, (W, H))
    if pf.get("shadow"):
        sh = cv2.GaussianBlur(shift(m, W*.012, H*.02), (0,0), W*.02); plate = (plate.astype(np.float32)*(1-float(pf["shadow"])*sh[..., None])).astype(np.uint8)
    if behind is not None: plate = plate.copy(); behind(plate)
    m3 = m[..., None]; out = plate.astype(np.float32)*(1-m3)+person.astype(np.float32)*m3
    if pf.get("outline"):
        k = max(1, int(pf["outline"]*W)); ring = np.clip(cv2.dilate(m, np.ones((k*2+1, k*2+1), np.uint8))-m, 0, 1)[..., None]
        out = out*(1-ring)+np.array(hexbgr(pf.get("outline_color", "#ffffff")), np.float32)*ring
    if pf.get("rim"):
        r = max(2, int(W*.006)); rim = cv2.GaussianBlur(np.clip(m-shift(m, r, r), 0, 1), (0,0), 1.5)[..., None]
        out = np.clip(out+np.array(hexbgr(pf.get("rim_color", "#ffffff")), np.float32)*rim*float(pf["rim"]), 0, 255)
    return out.astype(np.uint8)

def zoom_img(img, z, cx=.5, cy=.45):
    if abs(z-1) < .002: return img
    H, W = img.shape[:2]; w, h = W/z, H/z; x0 = clamp(cx*W-w/2, 0, W-w); y0 = clamp(cy*H-h/2, 0, H-h)
    M = np.float32([[z,0,-x0*z],[0,z,-y0*z]]); return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR)

# ------------------------------------------------------------------ przejscia
TRANSITIONS = [("cut","Cięcie"),("fade","Przenikanie"),("dip_black","Przez czerń"),("dip_white","Przez biel"),("slide_left","Wsuń z prawej"),("slide_right","Wsuń z lewej"),
               ("push","Pchnięcie"),("zoom","Zoom"),("whip","Whip-pan"),("glitch","Glitch"),("flash","Błysk"),("wipe","Wipe")]
def transition(kind, a, b, p):
    p = clamp(p); e = p*p*(3-2*p); H, W = a.shape[:2]
    if kind == "fade": return cv2.addWeighted(a, 1-e, b, e, 0)
    if kind in ("dip_black", "dip_white"):
        c = 0 if kind == "dip_black" else 255
        return (a*(1-2*p)+c*2*p).astype(np.uint8) if p < .5 else (b*(2*p-1)+c*(2-2*p)).astype(np.uint8)
    if kind == "flash": return (a*(1-2*p)+255*2*p).astype(np.uint8) if p < .5 else (b*(2*p-1)+255*(2-2*p)).astype(np.uint8)
    if kind in ("slide_left", "slide_right"):
        out = a.copy(); x = int(W*(1-e))
        if kind == "slide_left": out[:, x:] = b[:, :W-x]
        else: out[:, :W-x] = b[:, x:]
        return out
    if kind == "push": return np.concatenate([a, b], 1)[:, int(e*W):int(e*W)+W]
    if kind == "wipe": out = a.copy(); x = int(W*e); out[:, :x] = b[:, :x]; return out
    if kind == "zoom": return cv2.addWeighted(zoom_img(a, 1+e*.6), 1-e, zoom_img(b, 1.6-e*.6), e, 0)
    if kind == "whip":
        k = int(W*.2*math.sin(math.pi*e))*2+1; c = np.concatenate([a, b], 1)[:, int(e*W):int(e*W)+W]
        return cv2.blur(c, (k, 1)) if k > 3 else c
    if kind == "glitch":
        src = a if p < .5 else b; out = src.copy(); rng = np.random.RandomState(int(p*40)); amp = int(W*.06*math.sin(math.pi*p))
        for _ in range(8):
            y0 = rng.randint(0, H-10); hh = rng.randint(10, max(11, H//12)); out[y0:y0+hh] = np.roll(out[y0:y0+hh], rng.randint(-amp-1, amp+1), 1)
        out[..., 2] = np.roll(out[..., 2], amp//2, 1); out[..., 0] = np.roll(out[..., 0], -amp//2, 1); return out
    return b if p >= 1 else a

# ------------------------------------------------------------------ skopy (jak w Resolve: histogram RGB i waveform luminancji)
def scopes(img, w=360, h=150):
    sm = cv2.resize(img, (w, int(img.shape[0]*w/img.shape[1])), interpolation=cv2.INTER_AREA)
    hist = np.zeros((h, 256, 3), np.uint8)
    for ch, colr in enumerate(((255, 90, 60), (60, 220, 60), (60, 90, 255))):
        hv = cv2.calcHist([sm], [ch], None, [256], [0, 256]).ravel(); hv = np.sqrt(hv/max(1, hv[2:254].max()))
        for xx in range(256):
            y0 = int(h-min(1, hv[xx])*(h-4)); hist[y0:, xx] = np.maximum(hist[y0:, xx], np.array(colr, np.uint8)//2)
    hist = cv2.resize(hist, (w, h), interpolation=cv2.INTER_NEAREST)
    luma = cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY); wf = np.zeros((h, w), np.float32)
    ys = (h-1-(luma.astype(np.int32)*(h-1)//255)); xs = np.broadcast_to(np.arange(w), luma.shape)
    np.add.at(wf, (ys.ravel(), xs.ravel()), 1); wf = np.clip(np.sqrt(wf/max(1, luma.shape[0]*.05)), 0, 1)
    wfi = cv2.merge([(wf*120).astype(np.uint8), (wf*255).astype(np.uint8), (wf*140).astype(np.uint8)])
    for q in (.25, .5, .75): cv2.line(wfi, (0, int(h*q)), (w, int(h*q)), (60, 60, 60), 1); cv2.line(hist, (int(w*q), 0), (int(w*q), h), (60, 60, 60), 1)
    cv2.putText(hist, "RGB", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, .4, (200, 200, 200), 1, cv2.LINE_AA); cv2.putText(wfi, "Waveform", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, .4, (200, 200, 200), 1, cv2.LINE_AA)
    return np.concatenate([hist, np.full((4, w, 3), 30, np.uint8), wfi], 0)

def clip_tf(img, tf, W, H, border=cv2.BORDER_CONSTANT):
    """Transformacja klipu: pozycja (x, y w ulamkach), skala, obrot (stopnie), odbicie H/V."""
    if not tf: return img
    s, r, dx, dy = float(tf.get("s", 1) or 1), float(tf.get("r", 0) or 0), float(tf.get("x", 0) or 0)*W, float(tf.get("y", 0) or 0)*H
    if tf.get("fh"): img = img[:, ::-1]
    if tf.get("fv"): img = img[::-1]
    if abs(s-1) < .001 and abs(r) < .01 and abs(dx) < .5 and abs(dy) < .5: return np.ascontiguousarray(img)
    M = cv2.getRotationMatrix2D((W/2, H/2), -r, s); M[0, 2] += dx; M[1, 2] += dy
    return cv2.warpAffine(np.ascontiguousarray(img), M, (W, H), flags=cv2.INTER_LINEAR, borderMode=border)

# ------------------------------------------------------------------ klatki kluczowe dla dowolnego parametru: obj["anim"]["tf.x"] = [[t, v], ...]
def anim_at(pts, t, lin=False):
    p = sorted(pts, key=lambda q: q[0])
    if t <= p[0][0]: return float(p[0][1])
    if t >= p[-1][0]: return float(p[-1][1])
    for (a, va), (b, vb) in zip(p, p[1:]):
        if t <= b:
            q = (t-a)/max(1e-3, b-a)
            if not lin: q = q*q*(3-2*q)
            return float(va)+(float(vb)-float(va))*q
    return float(p[-1][1])
def animated(obj, prefix, base, t):
    """Kopia base z wartosciami z klatek kluczowych obj['anim'] (klucze 'prefix.pole' albo 'pole' gdy prefix pusty)."""
    an = (obj or {}).get("anim") or {}
    if not an: return base
    out = dict(base or {})
    for k, pts in an.items():
        if not pts: continue
        if prefix and k.startswith(prefix+"."): out[k[len(prefix)+1:]] = anim_at(pts, t)
        elif not prefix and "." not in k: out[k] = anim_at(pts, t)
    return out
def vol_expr(pts, shift=0.0):
    """Obwiednia glosnosci jako wyrazenie ffmpeg (liniowo), t = czas segmentu + shift."""
    p = sorted(pts, key=lambda q: q[0]); T = f"(t+{shift:.4f})"; e = f"({float(p[-1][1]):.4f})"
    for (a, va), (b, vb) in reversed(list(zip(p, p[1:]))):
        e = f"if(lt({T},{b:.4f}),({float(va):.4f})+(({float(vb):.4f})-({float(va):.4f}))*({T}-{a:.4f})/{max(1e-3, b-a):.4f},{e})"
    return f"if(lt({T},{p[0][0]:.4f}),({float(p[0][1]):.4f}),{e})"
