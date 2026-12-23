"""Media: ffprobe, przygotowanie plików do montażu, dźwięk PCM, miniatury, cisza, rytm, kodery."""
import os, json, math, subprocess, threading, hashlib, time
import numpy as np

NOWIN = 0x08000000 if os.name == "nt" else 0
SR = 48000   # cały dźwięk w edytorze: 48 kHz, stereo, s16le bez nagłówka
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".ts", ".3gp", ".wmv"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".svg"}
AUD_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma"}

def kind_of(name):
    e = os.path.splitext(name)[1].lower()
    return "image" if e in IMG_EXT else "audio" if e in AUD_EXT else "video" if e in VIDEO_EXT else None
def run(cmd, **kw): return subprocess.run(cmd, check=True, capture_output=True, stdin=subprocess.DEVNULL, creationflags=NOWIN, **kw)
def err_text(e):
    s = getattr(e, "stderr", b"") or b""; s = s.decode("utf-8", "ignore") if isinstance(s, bytes) else s
    return s.strip()[-400:] or str(e)

def _fps(s):
    try: a, b = (s or "0/1").split("/"); return float(a)/float(b) if float(b) else 0.0
    except ValueError: return 0.0
def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout); fm = j.get("format", {})
    v = next((s for s in j["streams"] if s["codec_type"] == "video" and not (s.get("disposition") or {}).get("attached_pic")), None); a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None); r = 0
    if v:
        for sd in v.get("side_data_list") or []: r = int(sd.get("rotation") or r)
        r = r or int((v.get("tags") or {}).get("rotate") or 0)
    w, h = (int(v["width"]), int(v["height"])) if v else (0, 0)
    sar = _fps(((v or {}).get("sample_aspect_ratio") or "1:1").replace(":", "/")) or 1
    if abs(sar-1) > .01: w = int(round(w*sar/2)*2)
    if abs(r) % 180 == 90: w, h = h, w
    fps = _fps((v or {}).get("avg_frame_rate")) or _fps((v or {}).get("r_frame_rate"))
    return dict(w=w, h=h, dur=round(float(fm.get("duration") or (v or a or {}).get("duration") or 0), 3), fps=round(fps, 3), audio=bool(a), video=bool(v), codec=(v or {}).get("codec_name", ""), pix=(v or {}).get("pix_fmt", ""),
                rot=r, sar=sar, trc=(v or {}).get("color_transfer", ""), start=float((v or {}).get("start_time") or 0), fmt=fm.get("format_name", ""))
def key_gap(path):
    """Największa przerwa między klatkami kluczowymi w pierwszych 40 s (długi GOP = powolne przewijanie)."""
    try:
        out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-read_intervals", "%+40", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", path], timeout=60).stdout.decode().splitlines()
        rows = [(float(x.split(",")[0]), "K" in x.split(",")[1]) for x in out if x.split(",")[0] not in ("", "N/A")]
    except Exception: return 99
    ks = [t for t, k in rows if k]; last = rows[-1][0] if rows else 0
    return max([b-a for a, b in zip(ks, ks[1:]+[last])] or [99])
def direct_ok(path, i, limit):
    """Czy przeglądarka może czytać oryginał bez przygotowania."""
    return (i["codec"] == "h264" and i["pix"] in ("yuv420p", "yuvj420p") and not i["rot"] and abs(i["sar"]-1) < .01 and max(i["w"], i["h"]) <= limit and abs(i["start"]) < .03
            and ("mp4" in i["fmt"] or "mov" in i["fmt"]) and i["trc"] not in ("smpte2084", "arib-std-b67") and key_gap(path) <= 2.6)

_FL = None
def has_filter(n):
    global _FL
    if _FL is None:
        try: _FL = run(["ffmpeg", "-hide_banner", "-filters"]).stdout.decode("utf-8", "ignore")
        except Exception: _FL = ""
    return f" {n} " in _FL

def ff_progress(cmd, dur, cb=None, cancel=None):
    """Uruchamia ffmpeg z paskiem postępu (cb 0-1). Rzuca RuntimeError z końcówką logu."""
    p = subprocess.Popen(cmd[:1]+["-hide_banner", "-nostats", "-v", "error", "-progress", "pipe:1"]+cmd[1:], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    err = []; th = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True); th.start()
    try:
        for raw in p.stdout:
            if cancel and cancel(): p.kill(); raise RuntimeError("anulowano")
            if raw.startswith(b"out_time_us=") and dur and cb:
                try: cb(min(1, int(raw[12:])/1e6/dur))
                except ValueError: pass
        p.wait(); th.join(5)
        if p.returncode: raise RuntimeError("ffmpeg: "+((err or [b""])[0].decode("utf-8", "ignore").strip()[-400:] or f"kod {p.returncode}"))
    finally:
        if p.poll() is None: p.kill()

def make_edit_copy(src, dst, i, limit, cb=None, cancel=None):
    """Kopia do montażu: H.264 8-bit, stałe kl./s, klatka kluczowa co sekundę, HDR -> SDR. Oryginał zostaje nietknięty."""
    fps = i["fps"] if 10 <= i["fps"] <= 60 else 30; k = min(1, limit/max(i["w"], i["h"], 1)); w, h = max(2, int(i["w"]*k/2+.5)*2), max(2, int(i["h"]*k/2+.5)*2); vf = []
    if i["trc"] in ("smpte2084", "arib-std-b67") and has_filter("zscale"): vf.append("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv")
    vf += [f"fps={fps}", f"scale={w}:{h}:flags=bicubic", "setsar=1", "format=yuv420p"]; tmp = dst+".part.mp4"; g = str(max(1, int(round(fps))))
    def go(enc): ff_progress(["ffmpeg", "-y", "-i", src, "-map", "0:v:0", "-an", "-sn", "-vf", ",".join(vf)]+enc+["-g", g, "-movflags", "+faststart", tmp], i["dur"], cb, cancel)
    hw = encoders().get("h264")
    try: go(enc_args("h264", 17, hw) if hw else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-bf", "0"])
    except RuntimeError as e:
        if not hw or str(e) == "anulowano": raise
        go(["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-bf", "0"])
    os.replace(tmp, dst); return w, h

# ------------------------------------------------------------------ dźwięk
VOICE = {"light": "afftdn=nr=8:nf=-45", "strong": "afftdn=nr=18:nf=-38"}
EQ = {"clear": "highpass=f=80,equalizer=f=250:t=q:w=1:g=-2.5,equalizer=f=3500:t=q:w=1:g=3,acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2",
      "warm": "highpass=f=70,equalizer=f=160:t=q:w=1:g=3,equalizer=f=6500:t=q:w=1:g=-2,acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2",
      "phone": "highpass=f=400,lowpass=f=3200,acompressor=threshold=-20dB:ratio=4", "deep": "asetrate=48000*0.86,aresample=48000,atempo=1.1628", "high": "asetrate=48000*1.25,aresample=48000,atempo=0.8"}
def atempo(s):
    out = []
    while s > 2: out.append("atempo=2"); s /= 2
    while s < .5: out.append("atempo=0.5"); s /= .5
    return ",".join(out+[f"atempo={s:.5f}"])
_PL, _PG = {}, threading.Lock()
def pcm(src, cache, mid, speed=1.0, dn="", eq=""):
    """Ścieżka do PCM (48k stereo s16le) z opcjonalnym odszumianiem, barwą głosu i tempem bez zmiany wysokości. Liczone raz, potem z dysku."""
    key = "" if abs(speed-1) < .001 and not dn and not eq else "_"+hashlib.md5(f"{speed:.4f}|{dn}|{eq}".encode()).hexdigest()[:8]; dst = os.path.join(cache, f"a_{mid}{key}.pcm")
    with _PG: lk = _PL.setdefault(dst, threading.Lock())
    with lk:
        if os.path.exists(dst): return dst
        af = [f"aresample={SR}:async=1:first_pts=0"]+([VOICE[dn]] if dn in VOICE else [])+([EQ[eq]] if eq in EQ else [])+([atempo(speed)] if abs(speed-1) >= .001 else [])
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-map", "0:a:0", "-af", ",".join(af), "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", "-f", "s16le", dst+".part"]); os.replace(dst+".part", dst); return dst
def load_pcm(path): return np.memmap(path, np.int16, "r")[:os.path.getsize(path)//4*2].reshape(-1, 2) if os.path.getsize(path) >= 4 else np.zeros((0, 2), np.int16)
def peaks(path, per_s=50):
    """Obwiednia do rysowania i duckingu: bajty 0-255, per_s na sekundę."""
    x = load_pcm(path); bs = SR//per_s; n = len(x)//bs; out = np.zeros(n, np.uint8)
    for i in range(0, n, 4000):
        c = np.abs(x[i*bs:min(n, i+4000)*bs].astype(np.int32)).max(1).reshape(-1, bs).max(1); out[i:i+len(c)] = np.clip(np.sqrt(c/32768)*255, 0, 255)
    return out.tobytes()
def silence(path, sens=.5, min_s=.35):
    """Zakresy ciszy [[s, e]]. Próg liczony z nagrania: między szumem tła a głośnością mowy (sens 0-1: wyżej = tnie więcej)."""
    x = load_pcm(path); hop = SR//50; n = len(x)//hop
    if n < 10: return []
    db = np.empty(n, np.float32)
    for i in range(0, n, 4000): c = x[i*hop:min(n, i+4000)*hop].astype(np.float32).mean(1).reshape(-1, hop)/32768; db[i:i+len(c)] = 20*np.log10(np.sqrt((c**2).mean(1))+1e-6)
    lo, hi = np.percentile(db, 10), np.percentile(db, 90)
    if hi < -60: return [[0.0, round(n/50, 3)]]
    if hi-lo < 8: return []   # równy poziom (muzyka, szum): nie ma czego ciąć
    q = np.convolve(db, np.ones(5)/5, "same") < lo+(hi-lo)*(.15+.45*sens); out, s = [], None
    for i, v in enumerate(np.append(q, False)):
        if v and s is None: s = i
        elif not v and s is not None:
            if (i-s)/50 >= min_s: out.append([round(s/50, 3), round(i/50, 3)])
            s = None
    return out
def beats(path, max_s=600):
    """Tempo i uderzenia: energia niskich tonów + autokorelacja, siatka dosunięta do lokalnych maksimów."""
    x = load_pcm(path)[:max_s*SR].astype(np.float32).mean(1)/32768; hop = 512; n = len(x)//hop; fps = SR/hop
    if n < fps*3: return dict(bpm=0, beats=[])
    a = 1-math.exp(-2*math.pi*200/SR); k = int(3/a); ker = a*(1-a)**np.arange(k); m = 1 << int(np.ceil(np.log2(len(x)+k))); low = np.fft.irfft(np.fft.rfft(x, m)*np.fft.rfft(ker.astype(np.float32), m), m)[:n*hop]
    e = np.sqrt((low.reshape(n, hop)**2).mean(1)); on = np.maximum(0, np.diff(np.log1p(e*100), prepend=0)); w = int(fps*.5); on = np.maximum(on-np.convolve(on, np.ones(w)/w, "same"), 0)
    if on.max() <= 0: return dict(bpm=0, beats=[])
    ac = np.fft.irfft(np.abs(np.fft.rfft(on, 2*n))**2)[:n]; lo, hi = int(fps*60/180), min(n-2, int(fps*60/70)); lag = lo+int(np.argmax(ac[lo:hi])); y0, y1, y2 = ac[lag-1], ac[lag], ac[lag+1]; den = y0-2*y1+y2
    pf = lag+(.5*(y0-y2)/den if den else 0); best, ph = -1, 0
    for p in range(int(pf)+1):
        ix = np.round(np.arange(p, n, pf)).astype(int); s = on[ix[ix < n]].sum()
        if s > best: best, ph = s, p
    out, t = [], float(ph)
    while t < n: i = int(t); a0, b0 = max(0, i-3), min(n, i+4); out.append(round((a0+int(np.argmax(on[a0:b0])))/fps, 3)); t += pf
    return dict(bpm=round(60*fps/pf, 1), beats=out)

def thumbs(src, dst, dur, w, h):
    """Pasek miniatur (JPEG, wiersze po 10). -> dict(step, n, w, h)"""
    n = max(1, min(120, int(math.ceil(dur/1.0)))); step = dur/n if dur else 1; th = 72; tw = max(2, int(th*w/max(1, h)/2+.5)*2); rows = (n+9)//10
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-an", "-vf", f"fps={1/max(step, .01):.6f}:round=up,scale={tw}:{th},tile=10x{rows}", "-frames:v", "1", "-q:v", "4", dst]); return dict(step=round(step, 4), n=n, w=tw, h=th)

# ------------------------------------------------------------------ kodery
_HW, _HL = None, threading.Lock()
def encoders():
    """Działające kodery GPU, sprawdzone próbnym kodowaniem: {'h264': 'h264_nvenc', 'h265': ...}"""
    global _HW
    with _HL:
        if _HW is not None: return _HW
        hw = {}
        try: out = run(["ffmpeg", "-hide_banner", "-encoders"]).stdout.decode("utf-8", "ignore")
        except Exception: out = ""
        for codec, pre in (("h264", "h264"), ("h265", "hevc")):
            for v in ("nvenc", "qsv", "amf"):
                if f"{pre}_{v}" not in out: continue
                try: run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=640x640:d=0.2", *enc_args(codec, 20, f"{pre}_{v}"), "-f", "null", "-"], timeout=20); hw[codec] = f"{pre}_{v}"; break
                except Exception: pass
        _HW = hw; return hw
def enc_args(codec, crf, hw=None):
    tag = ["-tag:v", "hvc1"] if codec == "h265" else []
    if codec == "prores": return ["-c:v", "prores_ks", "-profile:v", "2", "-pix_fmt", "yuv422p10le"]
    if codec == "prores4444": return ["-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16"]
    if hw and hw.endswith("nvenc"): return ["-c:v", hw, "-preset", "p5", "-rc", "vbr", "-cq", str(crf+3), "-b:v", "0", "-pix_fmt", "yuv420p"]+tag
    if hw and hw.endswith("qsv"): return ["-c:v", hw, "-global_quality", str(crf+3), "-pix_fmt", "nv12"]+tag
    if hw and hw.endswith("amf"): return ["-c:v", hw, "-rc", "cqp", "-qp_i", str(crf+1), "-qp_p", str(crf+3), "-pix_fmt", "yuv420p"]+tag
    return ["-c:v", "libx265" if codec == "h265" else "libx264", "-preset", "veryfast" if codec == "h265" else "fast", "-crf", str(crf), "-pix_fmt", "yuv420p"]+tag

class Export:
    """Kodowanie eksportu: okno renderuje klatki (I420 albo RGBA) i miks PCM, tu trafiają do ffmpeg."""
    def __init__(self, spec, out, tmp):
        self.s, self.out, self.tmp = spec, out, tmp; self.pcm = tmp+".pcm"; self.log = open(tmp+".log", "wb"); self.p = None; self.n = 0; self.last = time.time(); self.lock = threading.Lock(); open(self.pcm, "wb").close()
        self.part = os.path.join(os.path.dirname(out), "."+os.path.basename(out)+".part"+os.path.splitext(out)[1])
    def audio(self, b):
        with open(self.pcm, "ab") as f: f.write(b)
    def _cmd(self, hw):
        s = self.s; codec = s["codec"]; has = os.path.getsize(self.pcm) > 0; cmd = ["ffmpeg", "-y", "-hide_banner", "-v", "error"]
        if codec in ("mp3", "wav"): return cmd+["-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", self.pcm]+self._af()+(["-c:a", "libmp3lame", "-b:a", "256k"] if codec == "mp3" else ["-c:a", "pcm_s16le"])+[self.part]
        cmd += ["-f", "rawvideo", "-pix_fmt", "rgba" if s.get("alpha") else "yuv420p"]+([] if s.get("alpha") else ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"])+["-s", f"{s['w']}x{s['h']}", "-r", str(s["fps"]), "-i", "-"]
        if codec == "gif": return cmd+["-vf", "fps=15,scale='min(540,iw)':-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", self.part]
        if has: cmd += ["-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", self.pcm, "-map", "0:v", "-map", "1:a"]+self._af()+(["-c:a", "pcm_s16le"] if codec.startswith("prores") else ["-c:a", "aac", "-b:a", "256k"])
        return cmd+enc_args(codec, int(s.get("crf", 18)), hw)+(["-movflags", "+faststart"] if not codec.startswith("prores") else [])+["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]+(["-t", f"{s['frames']/s['fps']:.4f}"] if s.get("frames") else [])+[self.part]
    def _af(self): return ["-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample={SR}"] if self.s.get("norm") else []
    def frames(self, b):
        with self.lock:
            if self.p is None:
                hw = None if self.s.get("accel") == "cpu" else encoders().get(self.s["codec"]); self.enc = hw or self.s["codec"]
                self.p = subprocess.Popen(self._cmd(hw), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.log, creationflags=NOWIN)
            try: self.p.stdin.write(b)
            except OSError: raise RuntimeError("ffmpeg przerwał kodowanie: "+self.tail())
            self.n += 1; self.last = time.time()
    def tail(self):
        try: self.p and self.p.wait(5); self.log.flush(); return open(self.tmp+".log", "rb").read()[-500:].decode("utf-8", "ignore").strip()
        except Exception: return ""
    def finish(self):
        with self.lock:
            if self.s["codec"] in ("mp3", "wav"): self.p = subprocess.Popen(self._cmd(None), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.log, creationflags=NOWIN)
            if self.p is None: raise RuntimeError("Eksport nie dostał żadnej klatki.")
            if self.p.stdin: self.p.stdin.close()
            self.p.wait()
            if self.p.returncode: t = self.tail(); self.close(); raise RuntimeError("Kodowanie nie powiodło się: "+(t or f"kod {self.p.returncode}"))
            os.replace(self.part, self.out); self.close(); return dict(path=self.out, size=os.path.getsize(self.out), encoder=getattr(self, "enc", self.s["codec"]))
    def close(self):
        try:
            if self.p and self.p.poll() is None: self.p.kill(); self.p.wait(5)
        except Exception: pass
        self.log.close()
        for f in (self.pcm, self.tmp+".log", self.part):
            try: os.remove(f)
            except OSError: pass
