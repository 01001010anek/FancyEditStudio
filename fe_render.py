"""Timeline wieloklipowy, renderer, audio, eksport."""
import os, re, json, math, subprocess, tempfile, wave, time, threading
import numpy as np, cv2
from PIL import Image
from fe_core import *
import fe_tpl, fe_seg, fe_models, fe_face

def run(cmd, **kw): return subprocess.run(cmd, check=True, capture_output=True, creationflags=NOWIN, **kw)
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}; IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}; AUD_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
def kind_of(name):
    e = os.path.splitext(name)[1].lower(); return "image" if e in IMG_EXT else "audio" if e in AUD_EXT else "video"

def ffprobe(path):
    j = json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",path]).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None); w = h = 0; rot = 0
    if v:
        w, h = int(v["width"]), int(v["height"])
        for sd in (v.get("side_data_list") or []):
            if "rotation" in sd: rot = int(sd["rotation"])
        rot = rot or int((v.get("tags") or {}).get("rotate", 0) or 0)
        if abs(rot) % 180 == 90: w, h = h, w
    dur = float(j["format"].get("duration") or (v or {}).get("duration") or 0)
    return dict(w=w, h=h, dur=round(dur, 3), audio=any(s["codec_type"] == "audio" for s in j["streams"]))

CANVAS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}
def canvas_wh(P, scale_w=None):
    W, H = CANVAS.get(P.get("canvas", "9:16"), (1080, 1920))
    if scale_w: H = int(round(H*scale_w/W/2)*2); W = scale_w
    return W, H

def make_proxy(src, dst, W, H, has_audio=True):
    run(["ffmpeg","-y","-i",src,"-vf",f"fps=30,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}","-c:v","libx264","-preset","veryfast","-crf","26","-pix_fmt","yuv420p"]
        + (["-c:a","aac","-b:a","96k"] if has_audio else ["-an"]) + ["-movflags","+faststart",dst])

def peaks(path, per_s=50):
    raw = subprocess.run(["ffmpeg","-v","error","-i",path,"-vn","-ac","1","-ar","8000","-f","s16le","-"], capture_output=True, creationflags=NOWIN).stdout
    a = np.abs(np.frombuffer(raw, np.int16).astype(np.float32))/32768; n = int(len(a)/8000*per_s)
    if n < 1: return []
    bs = len(a)//n; return [int(min(255, x*255*1.8)) for x in a[:bs*n].reshape(n, bs).max(1)]

# ------------------------------------------------------------------ marka (wspolna dla projektow)
BRAND_DEF = dict(colors=dict(primary="#ffffff", secondary="#111111", accent="#ffd600", text="#ffffff", bg="#0a0a0a"), logos=[], fonts=[])
def load_brand():
    try: b = json.load(open(os.path.join(BRAND, "brand.json"), encoding="utf-8"))
    except Exception: b = {}
    return {**BRAND_DEF, **b, "colors": {**BRAND_DEF["colors"], **(b.get("colors") or {})}}
def save_brand(b): json.dump(b, open(os.path.join(BRAND, "brand.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def load_logos(b):
    out = {}
    for l in b.get("logos", []):
        try:
            im = np.array(Image.open(os.path.join(BRAND, l["file"])).convert("RGBA"))
            if l.get("tint"): r = hexrgb(l["tint"]); im[..., :3] = r
            out[l["id"]] = im
        except Exception: pass
    return out

# ------------------------------------------------------------------ gotowe looki / eksporty
G = lambda **k: k
LOOKS = {
 "original": dict(name="Oryginał", look=dict(bg=dict(mode="none"), person={}, gp={}, gb=None, lut=None)),
 "studio": dict(name="Jasne studio", look=dict(bg=dict(mode="color", color="#efeeea", color2=""), person=dict(shadow=.3), gp=G(b=8, c=1.05, s=.9), gb=None, lut=None)),
 "spotlight": dict(name="Czarny spotlight", look=dict(bg=dict(mode="color", color="#050506", color2="#17171b"), person=dict(rim=.5), gp=G(b=-12, c=1.12, s=.85, vig=.45), gb=None, lut=None)),
 "glass": dict(name="Granatowy gradient", look=dict(bg=dict(mode="color", color="#1b3a8a", color2="#0a1230"), person=dict(shadow=.3, rim=.4, rim_color="#9ec5ff"), gp=G(c=1.05, s=1.1, temp=-.2, vig=.2), gb=None, lut=None)),
 "kinetic": dict(name="Zielone tło", look=dict(bg=dict(mode="color", color="#3f5d4a", color2=""), person=dict(shadow=.3), gp=G(b=-6, c=1.08, s=.95, tint=.3, vig=.3), gb=None, lut=None)),
 "blur": dict(name="Rozmyte tło", look=dict(bg=dict(mode="blur"), person=dict(shadow=.2), gp=G(c=1.04), gb=G(s=.9), lut=None)),
 "cinema": dict(name="Kino ciepłe", look=dict(bg=dict(mode="none"), person={}, gp=G(c=1.12, s=.9, temp=.2, vig=.35, grain=.4), gb=None, lut=None)),
 "bright": dict(name="Jasny i ostry", look=dict(bg=dict(mode="none"), person={}, gp=G(b=10, c=1.04, s=1.1, sharp=.3), gb=None, lut=None)),
}
EXPORTS = {
 "reels": dict(name="Reels / TikTok / Shorts 1080×1920", w=1080, h=1920, fps=30, crf=17, codec="h264"),
 "reels720": dict(name="Szybki 720×1280", w=720, h=1280, fps=30, crf=21, codec="h264"),
 "square": dict(name="Kwadrat 1080×1080", w=1080, h=1080, fps=30, crf=18, codec="h264"),
 "portrait": dict(name="Pion 4:5 1080×1350", w=1080, h=1350, fps=30, crf=18, codec="h264"),
 "wide": dict(name="Poziomo 1920×1080", w=1920, h=1080, fps=30, crf=18, codec="h264"),
 "hevc": dict(name="H.265 1080×1920 (mały plik)", w=1080, h=1920, fps=30, crf=22, codec="h265"),
 "prores": dict(name="ProRes 422 1080×1920 (.mov do dalszej obróbki)", w=1080, h=1920, fps=30, crf=0, codec="prores", ext=".mov"),
 "custom": dict(name="Własny (rozdzielczość, kl./s, jakość, kodek z ustawień eksportu)", w=1080, h=1920, fps=30, crf=18, codec="h264"),
 "mp3": dict(name="Tylko dźwięk MP3", w=0, h=0, fps=30, crf=0, codec="audio", ext=".mp3"),
 "wav": dict(name="Tylko dźwięk WAV", w=0, h=0, fps=30, crf=0, codec="audio", ext=".wav"),
}
def export_spec(P, preset):
    ex = {**EXPORTS.get(preset, EXPORTS["reels"])}
    if preset == "custom":
        cu = (P.get("export") or {}).get("custom") or {}
        for k in ("w", "h", "fps", "crf"):
            if cu.get(k): ex[k] = int(cu[k])
        if cu.get("codec") in ("h264", "h265", "prores"): ex["codec"] = cu["codec"]
        if ex["codec"] == "prores": ex["ext"] = ".mov"
        ex["w"], ex["h"] = max(16, ex["w"]//2*2), max(16, ex["h"]//2*2)
    return ex

# ------------------------------------------------------------------ timeline
def _subtract(segs, cuts):
    for cs, ce in cuts:
        new = []
        for s, e in segs:
            if ce <= s or cs >= e: new.append([s, e]); continue
            if cs > s: new.append([s, cs])
            if ce < e: new.append([ce, e])
        segs = new
    return segs

def build(P, fps):
    media = P.get("media", {}); gap = float((P.get("audio") or {}).get("gap", 0) or 0); plans, cur = [], 0
    for ci, c in enumerate(P.get("seq", [])):
        kind = c.get("kind", "video"); sp = float(c.get("speed", 1) or 1); segs = []; off = 0
        def add(k, s, d, n):
            nonlocal off
            if n >= 2: segs.append(dict(kind=k, s=s, d=d, n=n, off=off)); off += n
        if kind == "gfx": add("gfx", 0, 0, max(2, int(round(float(c.get("dur", 2))*fps))))
        else:
            m = media.get(c.get("media"))
            if not m or m["kind"] == "audio": continue
            if m["kind"] == "image": add("img", 0, 0, max(2, int(round(float(c.get("dur", 3))*fps))))
            else:
                words = m.get("words", []); trim = c.get("trim") or [0, m["dur"]]
                cuts = [(w["s"], w["e"]) for w in words if w.get("cut")]
                if gap > 0:
                    ws = [w for w in words if not w.get("cut") and trim[0] <= w["s"] and w["e"] <= trim[1]]
                    cuts += [(a["e"]+.12, b["s"]-.12) for a, b in zip(ws, ws[1:]) if b["s"]-a["e"] > gap]
                frs = sorted(c.get("freezes") or [], key=lambda f: f["t"])
                for s, e in _subtract([[trim[0], trim[1]]], cuts):
                    cursor = s
                    for f in [f for f in frs if s < f["t"] < e]:
                        add("vid", cursor, f["t"]-cursor, int(round((f["t"]-cursor)/sp*fps))); add("frz", f["t"], 0, int(round(float(f["dur"])*fps))); cursor = f["t"]
                    add("vid", cursor, e-cursor, int(round((e-cursor)/sp*fps)))
        if not segs: continue
        n = off; tr = c.get("tr") or {}; tt = tr.get("type", "cut"); ov = 0
        if plans and tt != "cut": ov = int(min(round(float(tr.get("dur", .4))*fps), n//2, plans[-1]["n"]//2))
        plans.append(dict(idx=ci, c=c, kind=kind, segs=segs, n=n, start=cur-ov, ov=ov, tt=tt, sp=sp)); cur = cur-ov+n
    words = []
    for pl in plans:
        if pl["kind"] != "video": continue
        m = media[pl["c"]["media"]]; trim = pl["c"].get("trim") or [0, m["dur"]]
        for i, w in enumerate(m.get("words", [])):
            if w.get("cut"): continue
            mid = (w["s"]+w["e"])/2
            for sg in pl["segs"]:
                if sg["kind"] == "vid" and sg["s"] <= mid < sg["s"]+sg["d"]:
                    f0 = sg["off"]+max(0, w["s"]-sg["s"])/pl["sp"]*fps; f1 = sg["off"]+min(sg["d"], w["e"]-sg["s"])/pl["sp"]*fps
                    words.append(dict(w=w["w"], key=bool(w.get("key")), s=(pl["start"]+f0)/fps, e=(pl["start"]+f1)/fps, mid=pl["c"]["media"], i=i)); break
    keys, grp = [], []
    def fl():
        if grp: keys.append(dict(t0=max(0, grp[0]["s"]-.05), t1=grp[-1]["e"]+.6, text=" ".join(g["w"].strip(".,!?;:") for g in grp)))
    for w in words:
        if w["key"] and grp and w["s"]-grp[-1]["e"] < .5: grp.append(w)
        elif w["key"]: fl(); grp = [w]
        else: fl(); grp = []
    fl()
    return dict(plans=plans, total=cur, fps=fps, words=words, keys=keys, overlays=sorted(P.get("over", []), key=lambda o: int(o.get("track") or 2)))

def plan_json(P, fps=30):
    tl = build(P, fps); cfg = make_cfg(P)
    return dict(total=tl["total"]/fps, clips=[dict(idx=p["idx"], id=p["c"].get("id"), kind=p["kind"], t0=p["start"]/fps, t1=(p["start"]+p["n"])/fps, ov=p["ov"]/fps, tt=p["tt"],
        segs=[dict(kind=s["kind"], t0=(p["start"]+s["off"])/fps, t1=(p["start"]+s["off"]+s["n"])/fps, s0=s["s"], s1=s["s"]+s["d"]) for s in p["segs"]], sp=p["sp"]) for p in tl["plans"]],
        words=tl["words"], keys=tl["keys"], chunks=[dict(t0=c["t0"], t1=c["t1"], text=" ".join(w["w"] for w in c["words"])) for c in build_chunks(tl["words"], cfg)])

# ------------------------------------------------------------------ dekodowanie
def geo(w, h, W, H, fx=.5):
    sc = max(W/w, H/h); CW, CH = int(math.ceil(w*sc)), int(math.ceil(h*sc)); return CW, CH, int(round((CW-W)*fx)), int(round((CH-H)*.5))
def decode(src, s, d, n, speed, fps, lut, cwd, CW, CH, crop, nout=None, pre=None):
    vf = ",".join(([f"lut3d={lut}"] if lut else []) + ([pre] if pre else []) + [f"setpts=PTS/{speed}", f"fps={fps}", f"scale={CW}:{CH}"] + ([f"crop={crop[0]}:{crop[1]}:{crop[2]}:{crop[3]}"] if crop else []))
    w, h = (crop[0], crop[1]) if crop else (CW, CH)
    cmd = ["ffmpeg","-v","error","-ss",f"{s:.4f}"] + (["-t",f"{d:.4f}"] if d else []) + ["-i",src,"-an","-vf",vf,"-frames:v",str(n),"-f","rawvideo","-pix_fmt","bgr24","-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=cwd, creationflags=NOWIN); sz = w*h*3; last = None
    try:
        for _ in range(n):
            b = p.stdout.read(sz)
            if len(b) == sz: last = np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
            if last is None: break
            yield last
    finally:
        try: p.kill()
        except Exception: pass
def cover(im, W, H):
    h, w = im.shape[:2]; sc = max(W/w, H/h); im = cv2.resize(im, (int(math.ceil(w*sc)), int(math.ceil(h*sc)))); y, x = (im.shape[0]-H)//2, (im.shape[1]-W)//2; return im[y:y+H, x:x+W].copy()

# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(self, P, pdir, W, H, fps, seq=True, no_look=False, proxy=False):
        self.P, self.pdir, self.W, self.H, self.fps, self.seq, self.proxy = P, pdir, W, H, fps, seq, proxy
        self.tl = build(P, fps); self.cfg = make_cfg(P); self.look = {} if no_look else (P.get("look") or {})
        self.keys = [dict(t0=k["t0"], t1=k["t1"], spr=key_sprite(k["text"], W, H, self.cfg)) for k in self.tl["keys"]]
        self.cx = dict(cfg=self.cfg, chunks=build_chunks(self.tl["words"], self.cfg), capcache={}, capy={})
        b = load_brand(); self.c = dict(W=W, H=H, brand=b, logos=load_logos(b), media={})
        self.masks = {}; self.faces = {}; self.gens = {}; self.ovg = {}; self.last_mask = None; self.rtm = None; self.rtc = 0; self.last_i = {}
        self.mk = P.get("mask") or {}; self.mo = P.get("motion") or {}; self.pref = (P.get("export") or {}).get("accel", "auto")
        self.lut = self.look.get("lut"); self.notes = set()
    # ---- media
    def mpath(self, mid):
        m = self.P["media"][mid]
        if self.proxy and m.get("proxy") and m.get("w") and m.get("h"):
            pp = os.path.join(self.pdir, m["proxy"]); cw, ch = canvas_wh(self.P, 540)
            if os.path.exists(pp) and abs(m["w"]/m["h"]-cw/ch) < .02: return pp   # podglad czyta lekkie proxy (ten sam kadr)
        return os.path.join(self.pdir, m["file"])
    def mdim(self, mid):
        m = self.P["media"][mid]
        if os.path.basename(self.mpath(mid)) == m.get("proxy"): return canvas_wh(self.P, 540)
        return m["w"], m["h"]
    def mcache(self, mid):
        if mid not in self.masks: self.masks[mid] = fe_seg.MaskCache(self.pdir, mid)
        return self.masks[mid]
    @staticmethod
    def pre(c):   # stabilizacja (ffmpeg deshake) per klip
        st = float(c.get("stab") or 0)
        r = 16*(1+int(round(min(1, st)*3)))   # ffmpeg: wielokrotnosc 16, max 64
        return f"deshake=rx={r}:ry={r}:edge=mirror" if st > 0 else None
    def tracking(self, c): return (c.get("reframe") or {}).get("mode") in ("track", "face")
    def track_x(self, c, ts):
        """Srodek kadru (0-1) dla reframe: twarz (mode=face) albo srodek maski osoby (mode=track)."""
        mid = c["media"]; mode = (c.get("reframe") or {}).get("mode")
        if mode == "face":
            if mid not in self.faces: self.faces[mid] = fe_face.FaceTrack(self.pdir, mid)
            fx = self.faces[mid].x(ts)
            if fx is not None: return fx
        mm = self.mcache(mid).at(ts)
        if mm is None: return float((c.get("reframe") or {}).get("x", .5))
        col = mm.sum(0); return float((col*np.arange(len(col))).sum()/max(col.sum(), 1e-3)/len(col))
    def _gen(self, plan, start=0):
        """Generator klatek klipu; start = indeks klatki, od ktorej zaczac (przewijanie bez dekodowania poczatku)."""
        c = plan["c"]; mid = c["media"]; m = self.P["media"][mid]; sp = plan["sp"]; rf = c.get("reframe") or {}; track = self.tracking(c); pre = self.pre(c)
        if m["kind"] == "video": CW, CH, ox, oy = geo(*self.mdim(mid), self.W, self.H, float(rf.get("x", .5)))
        for sg in plan["segs"]:
            if sg["off"]+sg["n"] <= start: continue
            j0 = max(0, start-sg["off"]); n = sg["n"]-j0
            if sg["kind"] == "img":
                im = cover(cv2.imread(self.mpath(mid)), self.W, self.H)
                for _ in range(n): yield im, 0.0, None
            elif sg["kind"] == "frz":
                fr = next(decode(self.mpath(mid), sg["s"], 0, 1, 1, self.fps, self.lut, self.pdir, CW, CH, None if track else (self.W, self.H, ox, oy), pre=pre), None)
                if fr is None: fr = np.zeros((self.H, self.W, 3), np.uint8)
                for _ in range(n): yield fr, sg["s"], (CW, CH) if track else None
            else:
                crop = None if track else (self.W, self.H, ox, oy); j = j0; fr = np.zeros((self.H, self.W, 3), np.uint8); s0 = sg["s"]+j0*sp/self.fps
                for fr in decode(self.mpath(mid), s0, max(.05, sg["d"]-j0*sp/self.fps), n, sp, self.fps, self.lut, self.pdir, CW, CH, crop, pre=pre):
                    yield fr, sg["s"]+j*sp/self.fps, (CW, CH) if track else None; j += 1
                while j < sg["n"]: yield fr, sg["s"]+j*sp/self.fps, (CW, CH) if track else None; j += 1
    def seek(self, n):
        """Ustawia generatory tak, by nastepna klatka sekwencyjna byla n (render fragmentu / zakresu)."""
        for p in self.tl["plans"]:
            if p["kind"] == "gfx": continue
            i0 = n-p["start"]
            if 0 < i0 < p["n"]: self.gens[p["idx"]] = self._gen(p, i0); self.last_i[p["idx"]] = i0-1
    def clip_frame(self, plan, i):
        """-> (okno WxH BGR, czas zrodlowy, centroid_maski_x lub None)"""
        c = plan["c"]; m = self.P["media"][c["media"]]
        if self.seq and self.last_i.get(plan["idx"], -1)+1 == i or (self.seq and i == 0):
            g = self.gens.get(plan["idx"]) or self.gens.setdefault(plan["idx"], self._gen(plan)); self.last_i[plan["idx"]] = i
            try: fr, ts, canvas = next(g)
            except StopIteration: fr, ts, canvas = np.zeros((self.H, self.W, 3), np.uint8), 0.0, None
        else:  # dostep losowy
            sg, j = None, 0
            for s in plan["segs"]:
                if s["off"] <= i < s["off"]+s["n"]: sg, j = s, i-s["off"]; break
            sg = sg or plan["segs"][0]; sp = plan["sp"]; rf = c.get("reframe") or {}; track = self.tracking(c)
            if sg["kind"] == "img": return cover(cv2.imread(self.mpath(c["media"])), self.W, self.H), 0.0, None
            CW, CH, ox, oy = geo(*self.mdim(c["media"]), self.W, self.H, float(rf.get("x", .5))); ts = sg["s"]+(j*sp/self.fps if sg["kind"] == "vid" else 0)
            fr = next(decode(self.mpath(c["media"]), ts, 0, 1, 1, self.fps, self.lut, self.pdir, CW, CH, None if track else (self.W, self.H, ox, oy), pre=self.pre(c)), None)
            if fr is None: fr = np.zeros((self.H, self.W, 3), np.uint8)
            canvas = (CW, CH) if track else None
        if canvas is not None:  # reframe sledzacy: okno wokol twarzy albo srodka maski
            CW, CH = canvas; cx = self.track_x(c, ts)
            ox = int(clamp(cx*CW-self.W/2, 0, CW-self.W)); oy = (CH-self.H)//2; fr = fr[oy:oy+self.H, ox:ox+self.W]
        return fr, ts, None
    def window_mask(self, plan, ts, fr):
        c = plan["c"]; mid = c["media"]; m = self.P["media"][mid]; mc = self.mcache(mid); raw = mc.at(ts)
        if raw is not None and m["kind"] == "video":
            rf = c.get("reframe") or {}; CW, CH, ox, oy = geo(m["w"], m["h"], self.W, self.H, float(rf.get("x", .5)))
            if self.tracking(c): ox = int(clamp(self.track_x(c, ts)*CW-self.W/2, 0, CW-self.W))
            mh, mw = raw.shape; x0, x1 = int(round(ox/CW*mw)), int(round((ox+self.W)/CW*mw)); y0, y1 = int(round(oy/CH*mh)), int(round((oy+self.H)/CH*mh))
            sub = raw[y0:max(y1, y0+2), x0:max(x1, x0+2)]
        else:
            want = self.mk.get("engine", "auto")
            if self.proxy:  # podglad: szybka maska (RVM jesli pobrany, inaczej GrabCut)
                want = "rvm" if fe_models.is_ready(fe_models.entry("rvm")) else "grabcut"; self.notes.add("Podgląd używa szybkiej maski – policz maskę w zakładce Osoba, żeby zobaczyć pełną jakość.")
            e = fe_seg.get_eng(want, self.pref)
            if e.name == "grabcut" and want not in ("grabcut",) and not self.proxy: self.notes.add(fe_seg.eng_note(want))
            if self.rtm is None or not self.seq or self.proxy or self.rtc % 2 == 0: self.rtm = e.mask_frame(fr, 320 if self.proxy else None)
            self.rtc += 1; sub = self.rtm
        mm = fe_seg.refine(sub, self.mk.get("edge", 0), self.mk.get("soft", 1), self.W, self.H)
        return fe_seg.apply_fixes(mm, [f for f in (self.mk.get("fixes") or []) if f.get("mid") in (None, mid)], ts, self.W, self.H)
    def zoom_at(self, plan, i):
        c = plan["c"]; z = 1.0
        if plan["kind"] == "video" and self.mo.get("auto_punch", True):
            k = 0
            for si, s in enumerate(plan["segs"]):
                if s["off"] <= i < s["off"]+s["n"]: k = si; break
            if k % 2 == 1: z = float(c.get("punch") or self.mo.get("punch", 1.06))
        if c.get("kb"): z *= 1+float(c["kb"])*ease(i/max(1, plan["n"]-1))   # Ken Burns: powolny zoom przez caly klip
        kf = sorted(c.get("zoom") or [], key=lambda a: a["t"]); t = i/self.fps
        if kf:
            if t <= kf[0]["t"]: z *= kf[0]["z"]
            elif t >= kf[-1]["t"]: z *= kf[-1]["z"]
            else:
                for a, b in zip(kf, kf[1:]):
                    if a["t"] <= t <= b["t"]: z *= a["z"]+(b["z"]-a["z"])*ease((t-a["t"])/max(1e-3, b["t"]-a["t"])); break
        return z
    def bgmedia(self, T):
        bg = (self.look.get("bg") or {}); mode = bg.get("mode"); mid = bg.get("media")
        if mode not in ("image", "video") or mid not in self.P["media"]: return None
        m = self.P["media"][mid]
        if m["kind"] == "image":
            k = ("bgi", mid, self.W, self.H)
            if k not in self.c["media"]: self.c["media"][k] = cover(cv2.imread(self.mpath(mid)), self.W, self.H)
            return self.c["media"][k]
        return self.ov_frame(("bg", mid), mid, T, 0.0, loop=True)
    def ov_frame(self, key, mid, T, t0, loop=False, src_in=0.0, size=None):
        tw, th = size or (self.W, self.H); m = self.P["media"][mid]
        if m["kind"] == "image":
            k = ("img", mid, tw, th)
            if k not in self.c["media"]: self.c["media"][k] = cover(cv2.imread(self.mpath(mid)), tw, th)
            return self.c["media"][k]
        ts = src_in+(T-t0)
        if loop and m["dur"] > 0: ts = ts % m["dur"]
        CW, CH, ox, oy = geo(*self.mdim(mid), tw, th)
        if self.seq:
            if key not in self.ovg:
                def g(first=ts):   # pierwszy przebieg od biezacego czasu (render fragmentu zaczyna sie w srodku nakladki)
                    while True:
                        for fr in decode(self.mpath(mid), first, 0, int(max(.1, m["dur"]-first)*self.fps)+1, 1, self.fps, None, self.pdir, CW, CH, (tw, th, ox, oy)): yield fr
                        if not loop: break
                        first = src_in if src_in < m["dur"] else 0
                self.ovg[key] = g()
            try: return next(self.ovg[key])
            except StopIteration: return np.zeros((th, tw, 3), np.uint8)
        return next(decode(self.mpath(mid), ts, 0, 1, 1, self.fps, None, self.pdir, CW, CH, (tw, th, ox, oy)), np.zeros((th, tw, 3), np.uint8))
    # ---- kompozycja
    def need_mask(self, T, act_behind):
        lk = self.look; bg = (lk.get("bg") or {}).get("mode", "none"); pf = lk.get("person") or {}
        if bg != "none" or act_behind or any(pf.get(k) for k in ("shadow", "outline", "rim")) or abs(pf.get("scale", 1)-1) > .001 or pf.get("dx") or pf.get("dy"): return True
        if self.cfg["capc"]["on"] and self.cfg["capc"]["avoid"]:
            for ci, c in enumerate(self.cx["chunks"]):
                if c["t0"] <= T < c["t1"] and ci not in self.cx["capy"]: return True
        return False
    def clip_img(self, plan, i, T):
        W, H = self.W, self.H
        if plan["kind"] == "gfx":
            img = np.zeros((H, W, 3), np.uint8); c = plan["c"]; fe_tpl.draw(c.get("tpl", "title"), img, i/self.fps, plan["n"]/self.fps, c.get("p"), self.c); return self.fade(plan, i, img)
        fr, ts, _ = self.clip_frame(plan, i); z = self.zoom_at(plan, i)
        act = [k for k in self.keys if k["t0"] <= T <= k["t1"]+EXIT and self.cfg["kmode"] == "behind"]
        m = self.window_mask(plan, ts, fr) if plan["kind"] == "video" and self.need_mask(T, bool(act)) else None
        if z != 1: fr = zoom_img(fr, z); m = zoom_img(m, z) if m is not None else None
        c = plan["c"]; tc = i/self.fps; tf = animated(c, "tf", c.get("tf") or {}, tc)
        if tf: fr = clip_tf(fr, tf, W, H); m = clip_tf(m, tf, W, H) if m is not None else None
        if m is not None: self.last_mask = m
        behind = (lambda cv: [draw_key(cv, k, T, self.cfg, W, H) for k in act]) if act and m is not None else None
        return self.fade(plan, i, apply_look(fr, m, self.clip_look(c, tc), W, H, self.bgmedia(T), behind))
    def clip_look(self, c, t=0.0):
        """Korekta kolorow tego klipu (z klatkami kluczowymi) nakladana na globalny look (jak grading per klip w Resolve)."""
        g = animated(c, "grade", c.get("grade") or {}, t)
        if not g: return self.look
        lk = dict(self.look); lk["gp"] = {**(lk.get("gp") or {}), **g}
        if lk.get("gb"): lk["gb"] = {**lk["gb"], **g}
        return lk
    def fade(self, plan, i, img):
        c = plan["c"]; fi, fo = float(c.get("fin") or 0), float(c.get("fout") or 0)
        if not fi and not fo: return img
        t, d = i/self.fps, plan["n"]/self.fps; a = min(1.0, t/fi if fi else 1.0, (d-t)/fo if fo else 1.0)
        return img if a >= 1 else (img.astype(np.float32)*max(0.0, a)).astype(np.uint8)
    @staticmethod
    def kf_at(ov, t):
        """Klatki kluczowe nakladki: [{t, x, y, s, r, op}] -> interpolacja z wygladzeniem."""
        kf = sorted(ov.get("kf") or [], key=lambda k: k["t"])
        if not kf: return ov.get("tf") or {}, float(ov.get("op", 1))
        def val(k, f, d): return float(k.get(f, d) if k.get(f) is not None else d)
        if t <= kf[0]["t"]: a = b = kf[0]; q = 0
        elif t >= kf[-1]["t"]: a = b = kf[-1]; q = 0
        else:
            a, b = next((a, b) for a, b in zip(kf, kf[1:]) if a["t"] <= t <= b["t"]); q = (t-a["t"])/max(1e-3, b["t"]-a["t"]); q = q*q*(3-2*q)
        tf = {f: val(a, f, d)+(val(b, f, d)-val(a, f, d))*q for f, d in (("x", 0), ("y", 0), ("s", 1), ("r", 0))}
        return tf, val(a, "op", 1)+(val(b, "op", 1)-val(a, "op", 1))*q
    @staticmethod
    def uni(ov):
        if ov.get("kf"): return True
        tf = ov.get("tf") or {}
        return bool(abs(float(tf.get("s", 1))-1) > .001 or float(tf.get("r", 0)) or float(tf.get("x", 0)) or float(tf.get("y", 0)) or abs(float(ov.get("op", 1))-1) > .001 or ov.get("ain", "auto") != "auto" or ov.get("aout", "auto") != "auto")
    def _layer(self, ov, t, dur):
        """Warstwa szablonu jako (alfa, kolor premultiplikowany) - sztuczka czarne/biale tlo."""
        H, W = self.H, self.W; a = np.zeros((H, W, 3), np.uint8); b = np.full((H, W, 3), 255, np.uint8)
        fe_tpl.draw(ov["tpl"], a, t, dur, ov.get("p"), self.c); fe_tpl.draw(ov["tpl"], b, t, dur, ov.get("p"), self.c)
        al = np.clip(1-(b.astype(np.int16)-a.astype(np.int16)).mean(2)/255.0, 0, 1).astype(np.float32); return al, a.astype(np.float32)
    def _matte(self, ov, t, dur):
        W, H = self.W, self.H; al, pm = self._layer(ov, t, dur); ys, xs = np.where(al > .03)
        if len(xs) == 0: return None
        cx, cy = (xs.min()+xs.max())/2, (ys.min()+ys.max())/2; tf, op = self.kf_at(ov, t); s = float(tf.get("s", 1)); r = float(tf.get("r", 0)); dx = float(tf.get("x", 0))*W; dy = float(tf.get("y", 0))*H; ad = max(.05, float(ov.get("ad", .4)))
        for style, f in ((ov.get("ain", "auto"), ease(t/ad)), (ov.get("aout", "auto"), ease((dur-t)/ad))):
            if f >= 1 or style == "auto": continue
            if style == "fade": op *= f
            elif style == "pop": s *= .6+.4*f; op *= f
            elif style == "slide_up": dy += (1-f)*H*.08; op *= f
            elif style == "slide_left": dx -= (1-f)*W*.1; op *= f
            elif style == "slide_right": dx += (1-f)*W*.1; op *= f
        M = cv2.getRotationMatrix2D((float(cx), float(cy)), -r, s); M[0, 2] += dx; M[1, 2] += dy
        al2 = cv2.warpAffine(al, M, (W, H)); pm2 = cv2.warpAffine(pm, M, (W, H)); ys, xs = np.where(al2 > .03)
        bb = [float(xs.min()/W), float(ys.min()/H), float((xs.max()+1)/W), float((ys.max()+1)/H)] if len(xs) else None
        return al2, pm2, op, bb
    def ov_bbox(self, ov, T):
        t = T-ov["t0"]
        if ov["kind"] != "graphic" or not (0 <= t < float(ov["dur"])): return None
        m = self._matte(ov, t, float(ov["dur"])); return m[3] if m else None
    def draw_ov(self, img, ov, T):
        W, H = self.W, self.H; t = T-ov["t0"]; dur = float(ov["dur"])
        if ov["kind"] == "graphic":
            if not self.uni(ov): fe_tpl.draw(ov["tpl"], img, t, dur, ov.get("p"), self.c); return
            m = self._matte(ov, t, dur)
            if m: al2, pm2, op, _ = m; img[:] = np.clip(img.astype(np.float32)*(1-al2[..., None]*op)+pm2*op, 0, 255).astype(np.uint8)
            return
        if ov.get("media") not in self.P["media"]: return
        av = animated(ov, "", dict(x=ov.get("x", .5), y=ov.get("y", .3), w=ov.get("w", .5), h=ov.get("h", .3), op=ov.get("op", 1)), t)
        a = min(ease(t/.25), ease((dur-t)/.25))*float(av["op"]); fit = ov.get("fit", "cover"); kw = dict(loop=bool(ov.get("loop", True)), src_in=float(ov.get("src_in", 0)))
        if fit == "cover":
            fr = self.ov_frame(("ov", ov["id"]), ov["media"], T, ov["t0"], **kw)
            over(img, np.concatenate([fr[..., ::-1], np.full(fr.shape[:2]+(1,), 255, np.uint8)], 2), 0, 0, a); return
        w, h = max(2, int(W*float(av["w"]))), max(2, int(H*float(av["h"]))); x, y = int(W*float(av["x"])), int(H*float(av["y"])); sc = .75+.25*back(t/.35)
        bw, bh = max(2, int(W*float(ov.get("w", .5)))), max(2, int(H*float(ov.get("h", .3))))   # dekodowanie w stalym rozmiarze, skalowanie gdy w/h animowane
        sub = self.ov_frame(("ov", ov["id"]), ov["media"], T, ov["t0"], size=(bw, bh), **kw)
        if (bw, bh) != (w, h): sub = cv2.resize(sub, (w, h))
        msk = Image.new("L", (w, h), 0); ImageDraw_rr(msk, int(min(w, h)*.05))
        rgba = np.concatenate([sub[..., ::-1], np.array(msk)[..., None]], 2)
        sh = fe_tpl.rr_sprite(w, h, int(min(w, h)*.05), (0, 0, 0), 150, None, 0, 14)
        sp = cv2.resize(sh, (int(sh.shape[1]*sc), int(sh.shape[0]*sc))); over(img, sp, x-sp.shape[1]//2, y-sp.shape[0]//2, a*.8)
        rg = cv2.resize(rgba, (max(2, int(rgba.shape[1]*sc)), max(2, int(rgba.shape[0]*sc)))); over(img, rg, x-rg.shape[1]//2, y-rg.shape[0]//2, a)
    def frame(self, n, compose=True, graphics=True):
        W, H, fps = self.W, self.H, self.fps; T = n/fps; act = [p for p in self.tl["plans"] if p["start"] <= n < p["start"]+p["n"]]; act.sort(key=lambda p: p["start"])
        if not compose:
            for p in act:
                if p["kind"] != "gfx": self.clip_frame(p, n-p["start"])
            return None
        imgs = [self.clip_img(p, n-p["start"], T) for p in act]
        if not imgs: img = np.zeros((H, W, 3), np.uint8)
        elif len(imgs) == 1: img = imgs[0]
        else: b = act[1]; img = transition(b["tt"], imgs[0], imgs[1], (n-b["start"])/max(1, b["ov"]))
        for ov in self.tl["overlays"]:   # posortowane wg sciezki (V2 pod V3...)
            if ov["kind"] == "media" and ov["t0"] <= T < ov["t0"]+ov["dur"]: self.draw_ov(img, ov, T)
        if self.cfg["kmode"] != "behind":
            for k in self.keys:
                if k["t0"] <= T <= k["t1"]+EXIT: draw_key(img, k, T, self.cfg, W, H)
        if self.cfg["capc"]["on"]: draw_caps(img, T, self.cx, W, H, self.last_mask)
        if graphics: self.draw_graphics(img, T)
        return img
    def draw_graphics(self, img, T):
        for ov in self.tl["overlays"]:
            if ov["kind"] == "graphic" and ov["t0"] <= T < ov["t0"]+ov["dur"]: self.draw_ov(img, ov, T)

from PIL import ImageDraw
def ImageDraw_rr(msk, r): ImageDraw.Draw(msk).rounded_rectangle((0, 0, msk.size[0]-1, msk.size[1]-1), r, fill=255)

def run_graph(inputs, fc, tail, tmpbase):
    """ffmpeg z grafem filtrow. Probuje po kolei: inline (najbardziej przenosne), -/filter_complex (ffmpeg >= 7), -filter_complex_script (ffmpeg < 8)."""
    base = ["ffmpeg", "-y"]+inputs; path = tmpbase+".fc.txt"; open(path, "w", encoding="utf-8").write(fc); tries = []
    if len(fc) < 20000: tries.append(base+["-filter_complex", fc]+tail)
    tries += [base+["-/filter_complex", path]+tail, base+["-filter_complex_script", path]+tail]; last = None
    try:
        for cmd in tries:
            try: run(cmd); return
            except subprocess.CalledProcessError as e:
                last = e; err = (e.stderr or b"").decode("utf-8", "ignore")
                if any(k in err for k in ("Unrecognized option", "Option not found", "Error splitting the argument list")): continue
                raise
        raise last
    finally:
        try: os.remove(path)
        except OSError: pass

# ------------------------------------------------------------------ SFX i audio
def make_sfx():
    d = os.path.join(MODELS, "sfx"); os.makedirs(d, exist_ok=True); sr = 44100; rng = np.random.RandomState(3)
    def save(name, x):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            x = np.clip(x/max(1e-6, np.abs(x).max())*.8, -1, 1); w = wave.open(p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x*32767).astype(np.int16).tobytes()); w.close()
        return p
    n = int(sr*.55); x = rng.randn(n); a = np.linspace(.02, .45, n); y = np.zeros(n); s = 0
    for i in range(n): s += a[i]*(x[i]-s); y[i] = s
    env = np.sin(np.linspace(0, np.pi, n))**2; whoosh = save("whoosh.wav", y*env)
    n = int(sr*.18); tt = np.arange(n)/sr; pop = save("pop.wav", np.sin(2*np.pi*(700+900*np.exp(-tt*30))*tt)*np.exp(-tt*22))
    return whoosh, pop

def atempo(sp):
    out = []
    while sp > 2.0: out.append("atempo=2.0"); sp /= 2.0
    while sp < .5: out.append("atempo=0.5"); sp /= .5
    out.append(f"atempo={sp:.4f}"); return ",".join(out)

def build_audio(P, pdir, tl, fps, out_wav, rng=None, cb=None, pathfn=None, abr="192k", acodec=None):
    A = P.get("audio") or {}; media = P.get("media", {}); inputs, fc, vparts = [], [], []; total = tl["total"]/fps
    def inp(path, pre=None): inputs.extend((pre or [])+["-i", path]); return len(inputs and [x for x in inputs if x == "-i"])-1
    mi = {}; plans = tl["plans"]
    for pi, pl in enumerate(plans):
        if pl["kind"] != "video": continue
        c = pl["c"]; m = media[c["media"]]
        if not m.get("audio") or c.get("mute"): continue
        if c["media"] not in mi: mi[c["media"]] = inp(pathfn(c["media"]) if pathfn else os.path.join(pdir, m["file"]))
        k = mi[c["media"]]; prv = plans[pi-1] if pi > 0 else None; nxt = plans[pi+1] if pi+1 < len(plans) else None; vol = float(c.get("vol", 1)); sp = pl["sp"]
        # ciecia J/L: lead = dzwiek tego klipu zaczyna sie wczesniej (J), tail = trwa dluzej pod nastepnym klipem (L)
        lead = 0.0 if pl["ov"] or not prv else float(c.get("lead") or 0)-float((prv["c"].get("tail") or 0) if prv["kind"] == "video" else 0)
        tail = 0.0 if (nxt and nxt["ov"]) else float(c.get("tail") or 0)-float((nxt["c"].get("lead") or 0) if nxt and nxt["kind"] == "video" else 0)
        vsegs = [sg for sg in pl["segs"] if sg["kind"] == "vid"]; venv = ((c.get("anim") or {}).get("vol") or [])
        for sg in vsegs:
            s0, d0, off = sg["s"], sg["d"], sg["off"]/fps; first, last = sg is vsegs[0], sg is vsegs[-1]
            ld = clamp(lead, -(d0/sp-.05), s0/sp) if first else 0.0
            tl_ = clamp(tail, -(d0/sp-ld-.05), max(0.0, (m["dur"]-s0-d0)/sp)) if last else 0.0
            s1, d1 = s0-ld*sp, d0+(ld+tl_)*sp
            ch = f"[{k}:a]atrim=start={s1:.4f}:duration={d1:.4f},asetpts=PTS-STARTPTS"
            if abs(sp-1) > .01: ch += ","+atempo(sp)
            dd = d1/sp
            if first and pl["ov"]: ch += f",afade=t=in:st=0:d={pl['ov']/fps:.3f}"
            elif first and c.get("fin"): ch += f",afade=t=in:st=0:d={float(c['fin']):.3f}"
            elif first and abs(ld) > .01: ch += ",afade=t=in:st=0:d=0.04"
            if last and nxt and nxt["ov"]: ch += f",afade=t=out:st={max(0, dd-nxt['ov']/fps):.3f}:d={nxt['ov']/fps:.3f}"
            elif last and c.get("fout"): fo = min(float(c["fout"]), dd); ch += f",afade=t=out:st={max(0, dd-fo):.3f}:d={fo:.3f}"
            elif last and abs(tl_) > .01: ch += f",afade=t=out:st={max(0, dd-.04):.3f}:d=0.04"
            vf = f"volume=volume='{vol_expr([[q[0], q[1]] for q in venv], off-ld)}':eval=frame" if venv else f"volume={vol}"
            ms = max(0, int((pl["start"]/fps+off-ld)*1000)); lab = f"v{len(vparts)}"; fc.append(f"{ch},{vf},adelay={ms}|{ms}[{lab}]"); vparts.append(lab)
    dn = {"light": ",afftdn=nr=6:nf=-50", "strong": ",afftdn=nr=14:nf=-40"}.get(A.get("denoise", "light"), "")
    dn += {"clear": ",equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3500:t=q:w=1:g=3", "warm": ",equalizer=f=150:t=q:w=1:g=3,equalizer=f=6500:t=q:w=1:g=-2",
           "deess": ",equalizer=f=6500:t=q:w=2:g=-5"}.get(A.get("eq", "none"), "")
    if vparts:
        fc.append("".join(f"[{l}]" for l in vparts)+f"amix=inputs={len(vparts)}:normalize=0:dropout_transition=0,highpass=f=80{dn},acompressor=threshold=-18dB:ratio=3:attack=5:release=120[voice]")
    # SFX
    sfx = []
    if A.get("sfx", True):
        whoosh, pop = make_sfx(); sv = float(A.get("sfx_vol", .5))
        for pl in tl["plans"]:
            if pl["ov"]: sfx.append((whoosh, pl["start"]/fps))
        for ov in tl["overlays"]:
            if ov["kind"] == "graphic" and ov.get("tpl") in ("popup", "sticker", "stat", "cta", "lower3", "pills", "checklist", "compare", "quote"): sfx.append((pop, ov["t0"]))
    sl = []
    for path, t in sfx[:40]:
        k = inp(path); ms = int(max(0, t)*1000); lab = f"s{len(sl)}"; fc.append(f"[{k}:a]volume={float(A.get('sfx_vol', .5))},adelay={ms}|{ms}[{lab}]"); sl.append(lab)
    if sl: fc.append("".join(f"[{l}]" for l in sl)+f"amix=inputs={len(sl)}:normalize=0[sfxb]")
    # muzyka
    ml = []
    for mu in P.get("music", []):
        m = media.get(mu.get("media"))
        if not m: continue
        k = inp(os.path.join(pdir, m["file"]), ["-stream_loop", "-1"]); t0 = float(mu.get("t0", 0)); dur = float(mu.get("dur") or max(.1, total-t0)); ms = int(t0*1000); lab = f"m{len(ml)}"
        si, fi, fo = float(mu.get("src_in") or 0), float(mu.get("fi", .4) or 0), float(mu.get("fo", 1.5) or 0)
        menv = (mu.get("anim") or {}).get("vol"); mv = f"volume=volume='{vol_expr(menv)}':eval=frame" if menv else f"volume={float(mu.get('vol', .18))}"
        fc.append(f"[{k}:a]atrim=start={si:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,{mv}" + (f",afade=t=in:d={fi:.3f}" if fi else "") + (f",afade=t=out:st={max(0, dur-fo):.3f}:d={fo:.3f}" if fo else "") + f",adelay={ms}|{ms}[{lab}]"); ml.append(lab)
    if ml: fc.append("".join(f"[{l}]" for l in ml)+(f"amix=inputs={len(ml)}:normalize=0[musb]" if len(ml) > 1 else "anull[musb]"))
    final = []
    if vparts:
        if ml and A.get("duck", True): fc.append("[voice]asplit=2[v1][v2]"); fc.append("[musb][v1]sidechaincompress=threshold=0.04:ratio=10:attack=20:release=300[mduck]"); final += ["v2", "mduck"]
        else: final += ["voice"]+(["musb"] if ml else [])
    elif ml: final.append("musb")
    if sl: final.append("sfxb")
    if not final: return None
    fc.append("".join(f"[{l}]" for l in final)+f"amix=inputs={len(final)}:normalize=0:duration=longest[mix]")
    tail = "[mix]"+(f"atrim=start={rng[0]:.3f}:end={rng[1]:.3f},asetpts=PTS-STARTPTS," if rng else "")+("loudnorm=I=-14:TP=-1.5:LRA=11," if A.get("norm", True) else "")+f"atrim=duration={total:.3f}[aout]"
    fc.append(tail); run_graph(inputs, ";\n".join(fc), ["-map", "[aout]"]+(acodec or ["-c:a", "aac", "-b:a", abr])+[out_wav], out_wav); return out_wav

# ------------------------------------------------------------------ eksport
# ------------------------------------------------------------------ kodowanie sprzetowe (NVENC / QSV / AMF) z powrotem do libx264
_HW = None
def hw_encoders():
    """Wykrywa dzialajace kodery GPU (test na mini klipie, wynik zapamietany). -> {'h264': 'h264_nvenc', 'h265': 'hevc_nvenc'}"""
    global _HW
    if _HW is not None: return _HW
    _HW = {}
    try: out = run(["ffmpeg", "-hide_banner", "-encoders"]).stdout.decode("utf-8", "ignore")
    except Exception: return _HW
    for codec, pre in (("h264", "h264"), ("h265", "hevc")):
        for v in ("nvenc", "qsv", "amf"):
            name = f"{pre}_{v}"
            if name not in out: continue
            try: run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x320:d=0.2", "-c:v", name, "-f", "null", "-"], timeout=20); _HW[codec] = name; break
            except Exception: pass
    return _HW
def encoder_args(codec, crf, preview, accel="auto"):
    """-> (argumenty kodera, nazwa) ; GPU tylko dla eksportu koncowego, gdy accel != cpu."""
    if codec == "prores": return ["prores_ks", "-profile:v", "2", "-pix_fmt", "yuv422p10le"], "prores_ks"
    hw = None if preview or accel == "cpu" else hw_encoders().get(codec)
    tag = ["-tag:v", "hvc1"] if codec == "h265" else []
    if hw and hw.endswith("nvenc"): return [hw, "-preset", "p5", "-rc", "vbr", "-cq", str(crf+3), "-b:v", "0", "-pix_fmt", "yuv420p"]+tag, hw
    if hw and hw.endswith("qsv"): return [hw, "-global_quality", str(crf+3), "-pix_fmt", "nv12"]+tag, hw
    if hw and hw.endswith("amf"): return [hw, "-rc", "cqp", "-qp_i", str(crf+1), "-qp_p", str(crf+3), "-pix_fmt", "yuv420p"]+tag, hw
    return (["libx265"]+tag if codec == "h265" else ["libx264"])+["-preset", "ultrafast" if preview else "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"], "x264"

def render_range(P, pdir, W, H, fps, preview, a, b, path, enc, progress=None, cancel=None):
    """Renderuje klatki [a, b) do pliku wideo (bez dzwieku). progress(n_zrobionych). -> notatki"""
    R = Renderer(P, pdir, W, H, fps, True, False, preview); R.seek(a)
    elog = open(path+".log", "w"); ff = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v"]+enc+[path], stdin=subprocess.PIPE, stderr=elog, creationflags=NOWIN)
    def fftail():
        try: elog.flush(); return open(path+".log", errors="ignore").read()[-400:]
        except Exception: return ""
    try:
        for n in range(a, b):
            if cancel and cancel(): ff.kill(); raise RuntimeError("anulowano")
            ff.stdin.write(R.frame(n).tobytes())
            if progress and (n-a) % 3 == 0: progress(n-a+1)
        ff.stdin.close(); ff.wait()
        if ff.returncode: raise RuntimeError("Kodowanie wideo nie powiodło się: "+fftail())
    except (BrokenPipeError, OSError) as e:
        if isinstance(e, BrokenPipeError) or ff.poll() is not None: raise RuntimeError("ffmpeg przerwał kodowanie: "+fftail())
        raise
    finally:
        try: ff.kill()
        except Exception: pass
        try: elog.close(); os.remove(path+".log")
        except Exception: pass
    if progress: progress(b-a)
    return sorted(R.notes)

def plan_workers(P, frames, preview, pdir=""):
    if preview or (P.get("export") or {}).get("parallel") is False or frames < 450: return 1   # krotki film: start procesow (~2-3 s) zjadlby zysk
    k = max(1, min(4, (os.cpu_count() or 2)//2))
    used = {c.get("media") for c in P.get("seq", []) if c.get("media")}
    if any(not (fe_seg.mask_meta(pdir, mid) or {}).get("done") for mid in used if (P["media"].get(mid) or {}).get("kind") == "video") and (P.get("look") or {}).get("bg", {}).get("mode", "none") != "none":
        k = min(k, 2)   # maska liczona w locie w kazdym procesie = duzo pamieci
    return max(1, min(k, frames//225))   # od 450 klatek (15 s przy 30 kl./s) co najmniej 2 procesy

def render_parallel(P, pdir, W, H, fps, preview, a, b, vtmp, enc, workers, cb, cancel):
    """Dzieli zakres na fragmenty renderowane w osobnych procesach (fe_worker), skleja je bez ponownego kodowania."""
    import fe_worker, shutil
    n = b-a; cuts = [a+n*i//workers for i in range(workers+1)]; ext = os.path.splitext(vtmp)[1]; tmpd = vtmp+".chunks"; os.makedirs(tmpd, exist_ok=True)
    jobs, procs = [], []
    try:
        for i in range(workers):
            jp = os.path.join(tmpd, f"job{i}.json"); part = os.path.join(tmpd, f"part{i}{ext}")
            json.dump(dict(P=P, pdir=pdir, W=W, H=H, fps=fps, preview=preview, a=cuts[i], b=cuts[i+1], path=part, enc=enc), open(jp, "w", encoding="utf-8"))
            jobs.append((jp, part)); procs.append(subprocess.Popen(fe_worker.command(jp), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=NOWIN))
        t0, notes = time.time(), set()
        while True:
            if cancel and cancel(): raise RuntimeError("anulowano")
            d, fin = 0, 0
            for i, (jp, part) in enumerate(jobs):
                if os.path.exists(jp+".done"):
                    r = json.load(open(jp+".done", encoding="utf-8")); fin += 1; d += cuts[i+1]-cuts[i]
                    if not r["ok"]: raise RuntimeError(f"Render fragmentu {i+1}/{workers}: {r['error']}")
                    notes.update(r.get("notes") or [])
                else:
                    try: d += int(open(jp+".prog").read() or 0)
                    except (OSError, ValueError): pass
                    if procs[i].poll() is not None and not os.path.exists(jp+".done"): raise RuntimeError(f"Proces renderu {i+1} zakończył się nieoczekiwanie (kod {procs[i].returncode}).")
            el = time.time()-t0
            if d: cb(.9*d/n, f"Klatka {d}/{n} · {workers} procesy · ETA {int(el/d*(n-d))} s")
            if fin == workers: break
            time.sleep(.4)
        lst = os.path.join(tmpd, "list.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for _, part in jobs: f.write("file '"+part.replace("\\", "/").replace("'", "'\\''")+"'\n")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vtmp])
        return sorted(notes)
    finally:
        for jp, _ in jobs:
            try: open(jp+".stop", "w").close()
            except OSError: pass
        for pr in procs:
            try: pr.wait(timeout=8)
            except Exception: kill_tree(pr)
        shutil.rmtree(tmpd, ignore_errors=True)

def kill_tree(pr):
    try:
        if os.name == "nt": subprocess.run(["taskkill", "/T", "/F", "/PID", str(pr.pid)], capture_output=True, creationflags=NOWIN)
        else: pr.kill()
    except Exception: pass

def render(P, pdir, out_path, preset="reels", preview=False, rng=None, cb=None, cancel=None, pw=None):
    cb = cb or (lambda *a: None); ex = export_spec(P, preset)
    if preview: W, H = canvas_wh(P, pw or 540); fps, crf, codec = 24, (30 if (pw or 540) <= 400 else 26), "h264"
    else: W, H, fps, crf, codec = ex["w"], ex["h"], ex.get("fps", 30), ex.get("crf", 18), ex.get("codec", "h264")
    if codec == "audio":   # eksport samego dzwieku
        tl = build(P, fps)
        if tl["total"] < 2: raise RuntimeError("Oś czasu jest pusta.")
        cb(.2, "Miksuję dźwięk…"); ac = ["-c:a", "libmp3lame", "-b:a", "256k"] if out_path.endswith(".mp3") else ["-c:a", "pcm_s16le"]
        if not build_audio(P, pdir, tl, fps, out_path, rng, None, None, acodec=ac): raise RuntimeError("Projekt nie ma dźwięku.")
        cb(1, "Gotowe"); return dict(note="")
    tl = build(P, fps); N = tl["total"]
    if N < 2: raise RuntimeError("Oś czasu jest pusta.")
    a, b = (int(rng[0]*fps), int(rng[1]*fps)) if rng else (0, N); b = min(b, N); vtmp = out_path+".v"+(".mov" if codec == "prores" else ".mp4")
    if b-a < 2: raise RuntimeError("Zakres eksportu jest pusty.")
    accel = (P.get("export") or {}).get("accel", "auto"); enc, ename = encoder_args(codec, crf, preview, accel); workers = plan_workers(P, b-a, preview, pdir); t0 = time.time()
    def go(enc):
        if workers > 1: return render_parallel(P, pdir, W, H, fps, preview, a, b, vtmp, enc, workers, cb, cancel)
        def prog(d):
            el = time.time()-t0; cb(.9*d/(b-a), f"Klatka {d}/{b-a} · ETA {int(el/max(1, d)*(b-a-d))} s")
        return render_range(P, pdir, W, H, fps, preview, a, b, vtmp, enc, prog, cancel)
    notes = set()
    try: notes.update(go(enc))
    except RuntimeError as e:
        if ename in ("x264", "prores_ks") or str(e) == "anulowano": raise
        notes.add(f"Koder GPU ({ename}) zawiódł, użyto CPU."); _HW.pop(codec, None); enc, ename = encoder_args(codec, crf, preview, "cpu"); notes.update(go(enc))
    if ename not in ("x264", "prores_ks"): notes.add(f"Kodowanie GPU: {ename}.")
    if workers > 1: notes.add(f"Render równoległy: {workers} procesy, {int(time.time()-t0)} s.")
    cb(.92, "Miksuję dźwięk…"); aud = out_path+".a.m4a"
    try: ap = build_audio(P, pdir, tl, fps, aud, (a/fps, b/fps) if rng else None, None, Renderer(P, pdir, W, H, fps, True, False, preview).mpath, "96k" if preview else "192k")
    except subprocess.CalledProcessError as e:
        if preview: ap = None; notes.add("Podgląd bez dźwięku (błąd miksu: "+(e.stderr or b"").decode("utf-8", "ignore")[-120:].replace("\n", " ")+")")
        else: raise RuntimeError("Błąd miksu dźwięku: "+(e.stderr or b"").decode("utf-8", "ignore")[-300:])
    if ap: run(["ffmpeg", "-y", "-i", vtmp, "-i", ap, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest", out_path]); os.remove(ap)
    else: os.replace(vtmp, out_path)
    if os.path.exists(vtmp): os.remove(vtmp)
    cb(1, "Gotowe"); return dict(note=" ".join(sorted(notes)))

def preview_frame(P, pdir, T, mask_view=False, before=False, W=540):
    W, H = canvas_wh(P, W); R = Renderer(P, pdir, W, H, 30, False, no_look=before); n = int(round(T*30)); n = max(0, min(n, max(0, R.tl["total"]-1)))
    if mask_view:
        act = [p for p in R.tl["plans"] if p["start"] <= n < p["start"]+p["n"] and p["kind"] == "video"]
        if not act: raise RuntimeError("Brak klipu w tym miejscu.")
        pl = act[-1]; fr, ts, _ = R.clip_frame(pl, n-pl["start"]); m = R.window_mask(pl, ts, fr); img = cv2.cvtColor((m*255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    else: img = R.frame(n)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88]); return buf.tobytes(), " ".join(sorted(R.notes))

def scope_png(P, pdir, T, W=540):
    W, H = canvas_wh(P, W); R = Renderer(P, pdir, W, H, 30, False); n = max(0, min(int(round(T*30)), max(0, R.tl["total"]-1)))
    ok, buf = cv2.imencode(".png", scopes(R.frame(n, graphics=False))); return buf.tobytes()

def tpl_frame(P, pdir, T, ovid, cache, W=640):
    """Pojedyncza klatka do edytora grafik: baza (bez grafik) z cache + szybkie rysowanie grafik. -> (jpeg, bbox wybranej nakladki)."""
    import hashlib
    W, H = canvas_wh(P, W); n = max(0, int(round(T*30))); Pb = {**P, "over": [o for o in P.get("over", []) if o["kind"] != "graphic"]}
    key = (hashlib.md5(json.dumps(Pb, sort_keys=True).encode()).hexdigest(), n, W); R = Renderer(P, pdir, W, H, 30, False)
    base = cache.get(key)
    if base is None:
        base = R.frame(min(n, max(0, R.tl["total"]-1)), graphics=False)
        if len(cache) > 10: cache.pop(next(iter(cache)))
        cache[key] = base
    img = base.copy(); R.draw_graphics(img, n/30); bb = None
    ov = next((o for o in P.get("over", []) if o.get("id") == ovid), None)
    if ov: bb = R.ov_bbox(ov, n/30)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90]); return buf.tobytes(), bb

def cover_png(P, pdir, T):
    W, H = canvas_wh(P); R = Renderer(P, pdir, W, H, 30, False); n = max(0, min(int(round(T*30)), max(0, R.tl["total"]-1)))
    ok, buf = cv2.imencode(".png", R.frame(n)); return buf.tobytes()

# ------------------------------------------------------------------ transkrypcja i slownik
def apply_dict(words, pairs):
    for w in words:
        for a, b in pairs:
            if a and w["w"].lower().strip(".,!?;:") == a.lower().strip(): w["w"] = re.sub(re.escape(a.strip()), b, w["w"], flags=re.I)
    # frazy wielowyrazowe
    i = 0
    while i < len(words):
        for a, b in pairs:
            parts = a.lower().split()
            if len(parts) > 1 and i+len(parts) <= len(words) and [x["w"].lower().strip(".,!?;:") for x in words[i:i+len(parts)]] == parts:
                words[i]["w"] = b; words[i]["e"] = words[i+len(parts)-1]["e"]; del words[i+1:i+len(parts)]
        i += 1
    return words
def transcribe(src, size="small", lang="pl", pairs=None, cb=None):
    cb = cb or (lambda *a: None)
    if not fe_models.is_ready(fe_models.entry("whisper-"+size)): raise RuntimeError(f"Model Whisper '{size}' nie jest pobrany. Otwórz menu Modele i pobierz go.")
    from faster_whisper import WhisperModel
    tmp = tempfile.mktemp(suffix=".wav"); run(["ffmpeg","-y","-i",src,"-vn","-ac","1","-ar","16000",tmp]); cb(.03, "Ładuję model…")
    m = WhisperModel(fe_models.whisper_dir(size), device="cpu", compute_type="int8"); cb(.08, "Transkrybuję…")
    segs, info = m.transcribe(tmp, language=None if lang == "auto" else lang, word_timestamps=True, vad_filter=True); words = []
    for sg in segs:
        for w in (sg.words or []):
            t = w.word.strip()
            if t: words.append(dict(w=t, s=round(w.start, 3), e=round(w.end, 3), key=False, cut=False))
        if info.duration: cb(min(.98, .08+.9*sg.end/info.duration), f"Transkrybuję… {len(words)} słów")
    os.remove(tmp); return apply_dict(words, pairs or [])

def srt(P, fps=30, vtt=False):
    tl = build(P, fps); cfg = make_cfg(P); ch = build_chunks(tl["words"], cfg)
    ts = lambda t: "%02d:%02d:%02d%s%03d" % (int(t//3600), int(t//60) % 60, int(t) % 60, "." if vtt else ",", int(round((t % 1)*1000)) % 1000)
    body = "\n".join(f"{i}\n{ts(c['t0'])} --> {ts(c['t1'])}\n"+" ".join(w["w"] for w in c["words"])+"\n" for i, c in enumerate(ch, 1))
    return ("WEBVTT\n\n" if vtt else "")+body

# ------------------------------------------------------------------ beat muzyki (ciecie do rytmu)
def beats(path, max_s=600):
    """Wykrywa uderzenia (onset energii niskich tonow + autokorelacja tempa). -> dict(bpm, beats=[s...])"""
    sr = 11025; raw = run(["ffmpeg", "-v", "error", "-i", path, "-t", str(max_s), "-ac", "1", "-ar", str(sr), "-af", "lowpass=f=200", "-f", "s16le", "-"]).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32)/32768
    if len(x) < sr*2: return dict(bpm=0, beats=[])
    hop = 256; n = len(x)//hop; e = np.sqrt((x[:n*hop].reshape(n, hop)**2).mean(1)); fps = sr/hop
    on = np.maximum(0, np.diff(np.log1p(e*100), prepend=0)); on -= np.convolve(on, np.ones(int(fps*.5))/int(fps*.5), "same"); on = np.maximum(on, 0)
    ac = np.correlate(on, on, "full")[len(on)-1:]; lo, hi = int(fps*60/180), int(fps*60/70)
    if hi >= len(ac): return dict(bpm=0, beats=[])
    lag = lo+int(np.argmax(ac[lo:hi])); y0, y1, y2 = ac[lag-1], ac[lag], ac[lag+1]; den = y0-2*y1+y2
    per = (lag+(.5*(y0-y2)/den if den else 0))/fps   # interpolacja paraboliczna szczytu (dokladniejsze tempo)
    best, ph, pf = -1, 0, per*fps   # faza: przesuniecie siatki (okres ulamkowy, bez dryfu) z najwieksza energia onsetow
    for p0 in range(int(pf)+1):
        idx = np.round(p0+np.arange(0, (len(on)-p0)/pf)*pf).astype(int); idx = idx[idx < len(on)]
        sc = on[idx].sum()
        if sc > best: best, ph = sc, p0
    out, t = [], (ph/fps) % per
    if t-per > -3/fps: t = max(0.0, t-per)   # uderzenie na samym poczatku
    while t < n/fps:   # siatka tempa doklejona do najblizszego lokalnego maksimum
        i = int(t*fps); a, b = max(0, i-3), min(len(on), i+4); j = a+int(np.argmax(on[a:b])) if b > a else i; out.append(round(j/fps, 3)); t += per
    return dict(bpm=round(60/per, 1), beats=out)
def snap_cuts_to_beats(P, beat_times, music_t0=0.0, max_shift=.3, fps=30):
    """Przesuwa koniec klipow (trim) tak, by ciecia wypadaly na najblizszym beacie. -> liczba zmienionych ciec"""
    bt = np.array([b+music_t0 for b in beat_times]); tl = build(P, fps); changed = 0
    if not len(bt): return 0
    for pl in tl["plans"][:-1]:
        c = pl["c"]; end = (pl["start"]+pl["n"])/fps; j = int(np.argmin(np.abs(bt-end))); d = bt[j]-end
        if abs(d) < 1/fps or abs(d) > max_shift: continue
        if c.get("kind") == "gfx" or (P["media"].get(c.get("media")) or {}).get("kind") == "image": c["dur"] = round(float(c.get("dur", 3))+d, 3); changed += 1; continue
        m = P["media"][c["media"]]; tr = list(c.get("trim") or [0, m["dur"]]); ne = tr[1]+d*float(c.get("speed", 1))
        if tr[0]+.3 < ne <= m["dur"]: c["trim"] = [tr[0], round(ne, 3)]; changed += 1
    return changed

# ------------------------------------------------------------------ podglad na zywo: arkusz klatek grafiki (przegladarka sklada je na proxy)
def gfx_sheet(P, pdir, ovid=None, clip=None, W=270, fps=12):
    """Klatki jednej grafiki (nakladka: RGBA z alfa wyliczona z tla czarnego i bialego; plansza: nieprzezroczysta).
    -> (webp bytes, dict(n, cols, fps, w, h))"""
    W, H = canvas_wh(P, W); R = Renderer(P, pdir, W, H, fps, False, True)
    if ovid is not None:
        ov = next((o for o in R.tl["overlays"] if o.get("id") == ovid), None)
        if ov is None: raise ValueError("Brak nakładki.")
        n = max(1, int(round(float(ov["dur"])*fps))); frames = []
        for i in range(n):
            T = float(ov["t0"])+i/fps; b = np.zeros((H, W, 3), np.uint8); w = np.full((H, W, 3), 255, np.uint8)
            R.draw_ov(b, ov, T); R.draw_ov(w, ov, T)
            a = 255-np.clip(w.astype(np.int16)-b.astype(np.int16), 0, 255).max(2).astype(np.uint8)   # alfa z roznicy
            af = np.maximum(a, 1)[..., None].astype(np.float32)/255; col = np.clip(b.astype(np.float32)/af, 0, 255).astype(np.uint8)
            frames.append(np.dstack([col, a]))
    else:
        pl = next((p for p in R.tl["plans"] if p["idx"] == int(clip)), None)
        if pl is None or pl["kind"] != "gfx": raise ValueError("Brak planszy.")
        n = max(1, int(round(pl["n"]))); frames = [np.dstack([R.clip_img(pl, i, (pl["start"]+i)/fps), np.full((H, W), 255, np.uint8)]) for i in range(n)]
    cols = max(1, min(len(frames), 4096//W)); rows = (len(frames)+cols-1)//cols
    sheet = np.zeros((rows*H, cols*W, 4), np.uint8)
    for k, f in enumerate(frames): r, c = divmod(k, cols); sheet[r*H:(r+1)*H, c*W:(c+1)*W] = f
    ok, buf = cv2.imencode(".webp", sheet, [cv2.IMWRITE_WEBP_QUALITY, 82])
    return buf.tobytes(), dict(n=len(frames), cols=cols, fps=fps, w=W, h=H)
