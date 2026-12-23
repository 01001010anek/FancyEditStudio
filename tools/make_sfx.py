"""Syntetyzuje wbudowane efekty dźwiękowe i podkłady (static/sfx). Wszystko liczone tutaj, bez cudzych nagrań. Uruchom: python tools/make_sfx.py"""
import json, os, subprocess, wave
import numpy as np
SR = 48000; OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "sfx"); R = np.random.default_rng(4)
T = lambda d: np.arange(int(d*SR))/SR
def bp(x, f0, f1=None, q=1.2):   # filtr pasmowy (state variable) z płynną częstotliwością
    f = np.geomspace(f0, f1 or f0, len(x)); lo = ba = 0.0; y = np.empty(len(x)); g = 2*np.sin(np.pi*np.minimum(f, SR/7)/SR); d = 1/q
    for i in range(len(x)): lo += g[i]*ba; hi = x[i]-lo-d*ba; ba += g[i]*hi; y[i] = ba
    return y
def env(t, a, d): return np.minimum(1, t/a)*np.exp(-np.maximum(0, t-a)/d)
def sweep(t, f0, f1, k): return np.sin(2*np.pi*np.cumsum(f1+(f0-f1)*np.exp(-t/k))/SR)
noise = lambda t: R.standard_normal(len(t))
def whoosh(d, f0, f1, peak=.5): t = T(d); e = np.where(t < d*peak, (t/(d*peak))**2, np.exp(-(t-d*peak)/(d*.13))); return bp(noise(t), f0, f1, 1.4)*e
def pan(x, a=-.7, b=.7): p = np.linspace(a, b, len(x)); return np.stack([x*np.sqrt((1-p)/2), x*np.sqrt((1+p)/2)], 1)
def pop(): t = T(.16); return sweep(t, 900, 260, .018)*env(t, .002, .03)
def click(): t = T(.06); return (bp(noise(t), 3200, q=2)*.8+np.sin(2*np.pi*1900*t)*.4)*env(t, .0005, .006)
def riser(): t = T(2.2); e = (t/2.2)**2.2*np.minimum(1, (2.2-t)/.03); return bp(noise(t), 300, 5200, 2)*e*.9+np.sin(2*np.pi*np.cumsum(np.geomspace(110, 880, len(t)))/SR)*e*.25
def hit(): t = T(1.4); return sweep(t, 150, 42, .05)*env(t, .002, .32)+bp(noise(t), 1800, 200)*env(t, .001, .05)*.5
def drop(): t = T(1.6); return np.sin(2*np.pi*np.cumsum(np.geomspace(130, 30, len(t)))/SR)*env(t, .01, .5)
def ding(): t = T(1.5); return sum(a*np.sin(2*np.pi*f*t)*np.exp(-t/d) for f, a, d in ((1318.5, .6, .45), (2637, .25, .25), (3951, .1, .12), (1975.5, .3, .35)))*np.minimum(1, t/.002)
def shutter(): t = T(.28); a = bp(noise(t), 2600, q=.9)*env(t, .0008, .012); b = np.roll(a, int(.085*SR))*.8; b[:int(.085*SR)] = 0; return a+b
def glitch(): t = T(.5); g = (np.floor(t*46)*7919 % 5 < 2.6); s = np.sign(np.sin(2*np.pi*(180+140*(np.floor(t*30)*31 % 7))*t))*.35+noise(t)*.25; return np.round(s*5)/5*g*np.minimum(1, (.5-t)/.02)
def typing():
    y = np.zeros(int(1.6*SR)); t0 = .02
    while t0 < 1.45: k = T(.05); c = (bp(noise(k), R.uniform(1700, 3000), q=1.5)*.9+sweep(k, 320, 180, .01)*.4)*env(k, .0006, .009)*R.uniform(.6, 1); i = int(t0*SR); y[i:i+len(c)] += c; t0 += R.uniform(.07, .16)
    return y
def splice(): t = T(.12); return (bp(noise(t), 1100, 3800, 1.1)*env(t, .012, .018))+sweep(t, 700, 200, .01)*env(t, .001, .012)*.5
FX = [("whoosh", "Świst", lambda: pan(whoosh(.62, 260, 2600))), ("swish", "Krótki świst", lambda: pan(whoosh(.3, 700, 4200, .42), .6, -.6)), ("pop", "Pyk", pop), ("click", "Klik", click), ("riser", "Narastanie", riser), ("hit", "Uderzenie", hit), ("drop", "Zjazd basu", drop), ("ding", "Dzwonek", ding), ("shutter", "Migawka", shutter), ("glitch", "Zakłócenie", glitch), ("typing", "Pisanie", typing), ("splice", "Cięcie taśmy", splice)]
# ---- podkłady: 8 taktów w pętli
def note(m): return 440*2**((m-69)/12)
def add(y, x, t0, g=1.0, p=0.0):
    i = int(round(t0*SR)); n = len(x); k = np.arange(i, i+n) % len(y); np.add.at(y[:, 0], k, x*g*np.sqrt((1-p)/2)*1.2); np.add.at(y[:, 1], k, x*g*np.sqrt((1+p)/2)*1.2)
def lpf(x, fc):
    n = int(SR/fc*4); k = np.exp(-2*np.pi*fc/SR*np.arange(n)); k /= k.sum(); m = 1 << int(np.ceil(np.log2(len(x)+n))); return np.fft.irfft(np.fft.rfft(x, m)*np.fft.rfft(k, m), m)[:len(x)]
def kick(): t = T(.32); return sweep(t, 140, 48, .028)*env(t, .002, .11)
def snare(): t = T(.22); return bp(noise(t), 1700, q=.7)*env(t, .001, .055)*.7+sweep(t, 260, 180, .02)*env(t, .001, .05)*.5
def hat(d=.03): t = T(.12); x = noise(t); return (x-lpf(x, 7000))*env(t, .0008, d)*.5
def keys(ms, d): t = T(d+.5); return sum((np.sin(2*np.pi*note(m)*t+1.6*np.exp(-t*5)*np.sin(2*np.pi*note(m)*2*t)))*np.exp(-t/(d*.7)) for m in ms)*np.minimum(1, t/.004)*np.minimum(1, (d+.5-t)/.1)/len(ms)
def pluck(m, d=.3): t = T(d); return (np.sin(2*np.pi*note(m)*t)+.35*np.sin(4*np.pi*note(m)*t)*np.exp(-t*20))*env(t, .003, d*.3)
def bass(m, d): t = T(d); x = np.sin(2*np.pi*note(m)*t)+.3*np.sin(4*np.pi*note(m)*t); return np.tanh(x*1.3)*np.minimum(1, t/.006)*np.minimum(1, (d-t)/.02)*np.exp(-t/(d*1.6))
def warsztat():   # spokojny, 92 BPM
    b = 60/92; y = np.zeros((int(round(32*b*SR)), 2)); ch = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 52, 55, 59), (55, 59, 62, 64)]; ro = [33, 29, 36, 31]; K, S, H = kick(), snare(), hat()
    for bar in range(8):
        c = ch[bar % 4]; t0 = bar*4*b
        for q, g in ((0, .5), (2.5, .34)): add(y, keys([m+12 for m in c], b*1.5), t0+q*b, g, -.15)
        for q in (0, 1.75, 2.5): add(y, bass(ro[bar % 4], b*.9), t0+q*b, .42)
        for q in (0, 1.5, 2.5) if bar % 2 else (0, 2.5): add(y, K, t0+q*b, .85)
        for q in (1, 3): add(y, S, t0+q*b, .4)
        for i in range(8): add(y, H, t0+(i/2+(.08 if i % 2 else 0))*b, .22 if i % 2 else .34, .25)
        for i, k in enumerate((3, 2, 1, 2, 3, 1)): add(y, pluck(c[k]+24), t0+(i*.5+.75)*b, .13, .5 if i % 2 else -.5)
    return y
def montaz():   # szybszy, 118 BPM
    b = 60/118; y = np.zeros((int(round(32*b*SR)), 2)); ro = [38, 38, 34, 36]; ch = [(62, 65, 69), (62, 65, 72), (58, 62, 65), (60, 64, 67)]; K, S, H, O = kick(), snare(), hat(.018), hat(.07)
    for bar in range(8):
        t0 = bar*4*b; c = ch[bar % 4]
        for i in range(4): add(y, K, t0+i*b, .9); add(y, O, t0+(i+.5)*b, .3, .2)
        for q in (1, 3): add(y, S, t0+q*b, .36)
        for i in range(16): add(y, H, t0+i*b/4, (.2, .08, .14, .08)[i % 4], -.25)
        for i in (.5, 1, 1.5, 2.5, 3, 3.5, 3.75): add(y, bass(ro[bar % 4], b*.42), t0+i*b, .42)
        for i in (0, .75, 1.5, 2.25, 3): add(y, keys([m+12 for m in c], b*.35), t0+i*b, .36, .1)
        for i in range(8): add(y, pluck(c[i*2 % 3]+24+(12 if i == 5 else 0), .22), t0+i*b/2, .12, .55 if i % 2 else -.55)
    return y
MU = [("bed-warsztat", "Warsztat, 92 BPM", warsztat), ("bed-montaz", "Montaż, 118 BPM", montaz)]
def save(i, x, pk):
    x = np.stack([x, x], 1) if x.ndim == 1 else x; x = x/np.abs(x).max()*pk; w = wave.open(os.path.join(OUT, i+".wav"), "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).astype("<i2").tobytes()); w.close()
    if i.startswith("bed-"): subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(OUT, i+".wav"), "-compression_level", "12", os.path.join(OUT, i+".flac")], check=True); os.remove(os.path.join(OUT, i+".wav"))   # FLAC: pętla bez przerwy, mniejszy plik
    return round(len(x)/SR, 3)
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); ix = [dict(id=i, name=n, dur=save(i, f(), .7)) for i, n, f in FX]+[dict(id=i, name=n, dur=save(i, f(), .85), music=True) for i, n, f in MU]
    json.dump(ix, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False); print(ix)
