"""Biblioteka szablonow motion graphics. fn(img, t, dur, p, c) rysuje na klatce BGR.
c = dict(W,H,brand={colors},logos={id: RGBA np}, media={id: BGR})"""
import math, re
import numpy as np, cv2
from PIL import Image, ImageDraw
from fe_core import (ease, back, clamp, hexrgb, over, text_sprite, fit_lines, font)

def col(c, v, d="#ffffff"):
    if isinstance(v, str) and v.startswith("brand:"): v = c["brand"]["colors"].get(v[6:], d)
    return hexrgb(v or d)
def vis(t, dur, a=.3, b=.25): return min(ease(t/a), ease((dur-t)/b))
def txt(img, c, s, cx, cy, size, color, anchor="c", stroke=0, alpha=1, scale=1, fontname=None, maxw=None, shadow=0, scol=(0,0,0)):
    fontname = fontname or c.get("font") or None
    if maxw:
        sz, lines = fit_lines(s, maxw, size, None, fontname, 3); s = "\n".join(lines); size = sz
    spr = text_sprite(s, size, color, stroke, scol, 0, fontname, shadow)
    if abs(scale-1) > .01: spr = cv2.resize(spr, (max(2, int(spr.shape[1]*scale)), max(2, int(spr.shape[0]*scale))))
    h, w = spr.shape[:2]; x = int(cx-w/2) if anchor == "c" else int(cx) if anchor == "l" else int(cx-w)
    over(img, spr, x, int(cy-h/2), alpha); return w, h

_RR = {}
def rr_sprite(w, h, r, fill, alpha=255, outline=None, ow=0, shadow=0):
    k = (w, h, r, fill, alpha, outline, ow, shadow)
    if k in _RR: return _RR[k]
    pad = shadow*2; im = Image.new("RGBA", (w+pad*2, h+pad*2), (0,0,0,0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad+w-1, pad+h-1), r, fill=tuple(fill)+(alpha,), outline=tuple(outline)+(255,) if outline else None, width=ow)
    a = np.array(im)
    if shadow:
        m = cv2.GaussianBlur(a[..., 3].astype(np.float32)/255, (0,0), shadow*.6); m = cv2.warpAffine(m, np.float32([[1,0,0],[0,1,shadow*.5]]), (a.shape[1], a.shape[0]))
        base = np.dstack([np.zeros(a.shape[:2]+(3,), np.uint8), (m*130).astype(np.uint8)])
        a = np.array(Image.alpha_composite(Image.fromarray(base, "RGBA"), im))
    if len(_RR) > 300: _RR.clear()
    _RR[k] = a; return a
def rrect(img, x0, y0, x1, y1, r, fill, alpha=255, a=1.0, outline=None, ow=0, shadow=0, scale=1):
    w, h = int(x1-x0), int(y1-y0)
    if w < 2 or h < 2: return
    s = rr_sprite(w, h, int(r), tuple(fill), alpha, tuple(outline) if outline else None, ow, int(shadow))
    if abs(scale-1) > .01: s = cv2.resize(s, (max(2, int(s.shape[1]*scale)), max(2, int(s.shape[0]*scale))))
    over(img, s, int((x0+x1)/2-s.shape[1]/2), int((y0+y1)/2-s.shape[0]/2), a)
def glass(img, x0, y0, x1, y1, r, tint, a=1.0, strength=.55):
    H, W = img.shape[:2]; x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
    if x1-x0 < 4 or y1-y0 < 4 or a <= 0: return
    msk = Image.new("L", (x1-x0, y1-y0), 0); ImageDraw.Draw(msk).rounded_rectangle((0, 0, x1-x0-1, y1-y0-1), int(r), fill=255)
    m = np.asarray(msk, np.float32)[..., None]/255*a; roi = img[y0:y1, x0:x1]
    g = cv2.GaussianBlur(roi, (0,0), max(5, W*.014)).astype(np.float32)*(1-strength*.3)+np.array(tint[::-1], np.float32)*strength*.35+255*.1
    img[y0:y1, x0:x1] = (roi*(1-m)+g*m).astype(np.uint8)
    ov = Image.new("RGBA", (x1-x0, y1-y0), (0,0,0,0)); ImageDraw.Draw(ov).rounded_rectangle((1,1,x1-x0-2,y1-y0-2), int(r), outline=(255,255,255,150), width=max(2, int(W*.003)))
    over(img, np.array(ov), x0, y0, a)
def logo(img, c, lid, cx, cy, hfrac, alpha=1):
    l = c["logos"].get(lid)
    if l is None: return 0
    h = int(c["H"]*hfrac); w = int(l.shape[1]*h/l.shape[0]); s = cv2.resize(l, (max(2, w), max(2, h)), interpolation=cv2.INTER_AREA)
    over(img, s, int(cx-w/2), int(cy-h/2), alpha); return w
def grad_bg(img, c1, c2):
    H = img.shape[0]; t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img[:] = (np.array(c1[::-1], np.float32)*(1-t)+np.array(c2[::-1], np.float32)*t).astype(np.uint8)
def lines_of(s): return [l.strip() for l in (s or "").split("\n") if l.strip()]

# ------------------------------------------------------------------ szablony
def t_popup(img, t, dur, p, c):
    W, H = c["W"], c["H"]; s = p.get("text", ""); size = W*float(p.get("size", .09)); a = vis(t, dur); anim = p.get("anim", "bounce")
    cx, cy = W*float(p.get("x", .5)), H*float(p.get("y", .5)); color, sc = col(c, p.get("color")), 1
    if anim == "bounce": sc = .5+.5*back(t/.35)
    elif anim == "rise": cy += (1-ease(t/.35))*H*.05
    elif anim == "type": s = s[:int(len(s)*clamp(t/max(.3, min(dur*.7, len(s)*.06))))]
    kw = dict(stroke=max(3, int(size/14)), scol=col(c, p.get("stroke"), "#000000"), maxw=W*.88, shadow=4)
    if anim == "glitch" and t < .5:
        for dx, cc in ((-8, (255,0,80)), (8, (0,220,255))): txt(img, c, s, cx+dx*(1-t*2), cy, size, cc, alpha=a*.7, **kw)
    if s: txt(img, c, s, cx, cy, size, color, alpha=a, scale=sc, **kw)

def t_lower3(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); y = H*float(p.get("y", .78)); slide = (1-ease(t/.4))*W*.3
    n, r = p.get("name", ""), p.get("role", ""); fw = W*.056
    w1 = font(fw).getlength(n)+W*.1; w2 = font(W*.034).getlength(r)+W*.1; bw = max(w1, w2, W*.4); x0 = W*.06-slide
    rrect(img, x0, y, x0+bw, y+H*.085, 6, col(c, p.get("bg"), "#111111"), 235, a, shadow=10)
    cv2.rectangle(img, (int(x0), int(y)), (int(x0+W*.012), int(y+H*.085)), col(c, p.get("accent"), "#ffffff")[::-1], -1)
    txt(img, c, n, x0+W*.03, y+H*.03, fw, col(c, p.get("color"), "#ffffff"), "l", alpha=a); txt(img, c, r, x0+W*.03, y+H*.065, W*.034, (200,200,200), "l", alpha=a)
    if p.get("logo"): logo(img, c, p["logo"], x0+bw-W*.07, y+H*.0425, .06, a)

def t_cta(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .45); y = H*float(p.get("y", .86))+(1-ease(t/.45))*H*.1; bw = W*.84; x0 = (W-bw)/2
    rrect(img, x0, y-H*.045, x0+bw, y+H*.045, H*.045, col(c, p.get("bg"), "#ffffff"), 255, a, shadow=12, scale=1+.02*math.sin(t*6))
    tc = col(c, p.get("color"), "#000000"); lw = 0
    if p.get("logo"): lw = logo(img, c, p["logo"], x0+W*.1, y, .05, a)
    two = p.get("url")
    txt(img, c, p.get("text", "Obserwuj"), x0+bw*.5+(lw*.5 if lw else 0), y-(H*.012 if two else 0), W*.046, tc, alpha=a, maxw=bw*.7)
    if two: txt(img, c, p["url"], x0+bw*.5+(lw*.5 if lw else 0), y+H*.02, W*.034, col(c, p.get("accent"), "#555555"), alpha=a, maxw=bw*.7)

def t_stat(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .45); sc = .85+.15*back(t/.45); v = p.get("value", "92%"); m = re.match(r"^([^\d]*)([\d.,]+)(.*)$", v)
    if m and p.get("count", True):
        try: num = float(m.group(2).replace(",", ".")); q = ease(t/min(1.2, dur*.6)); dec = len(m.group(2).split(",")[-1]) if "," in m.group(2) else 0; v = m.group(1)+(f"{num*q:.{dec}f}" if dec else str(int(round(num*q))))+m.group(3)
        except ValueError: pass
    cy = H*float(p.get("y", .4)); bw, bh = W*.7*sc, H*.2*sc; glass(img, W/2-bw/2, cy-bh/2, W/2+bw/2, cy+bh/2, W*.05, col(c, p.get("accent"), "#5b7bff"), a)
    txt(img, c, v, W/2, cy-bh*.12, W*.17*sc, col(c, p.get("color")), alpha=a, shadow=3); txt(img, c, p.get("label", ""), W/2, cy+bh*.3, W*.042*sc, (235,235,235), alpha=a, maxw=bw*.85)

def t_bars(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .45); labs, vals = lines_of(p.get("labels")), []
    for l in lines_of(p.get("values")):
        try: vals.append(float(l.replace(",", ".")))
        except ValueError: vals.append(0)
    n = min(len(labs), len(vals))
    if not n: return
    cy = H*float(p.get("y", .45)); bw, bh = W*.82, H*.3; x0, y0 = W*.09, cy-bh/2; glass(img, x0, y0, x0+bw, y0+bh, W*.04, col(c, p.get("accent"), "#5b7bff"), a)
    txt(img, c, p.get("title", ""), W/2, y0+bh*.1, W*.04, col(c, p.get("color")), alpha=a, maxw=bw*.9); mx = max(vals) or 1; slot = bw*.86/n
    for i in range(n):
        q = ease((t-.2-i*.12)/.6); h = bh*.5*vals[i]/mx*q; bx = x0+bw*.07+slot*i+slot*.15
        cv2.rectangle(img, (int(bx), int(y0+bh*.8-h)), (int(bx+slot*.7), int(y0+bh*.8)), col(c, p.get("accent"), "#ffffff")[::-1] if i == vals.index(mx) else (240,240,240), -1)
        txt(img, c, labs[i], bx+slot*.35, y0+bh*.9, W*.026, (235,235,235), alpha=a, maxw=slot*.95); txt(img, c, f"{vals[i]:g}", bx+slot*.35, y0+bh*.8-h-H*.014, W*.028, col(c, p.get("color")), alpha=a*q)

def t_line(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .45); vals = []
    for l in lines_of(p.get("values")):
        try: vals.append(float(l.replace(",", ".")))
        except ValueError: pass
    if len(vals) < 2: return
    cy = H*float(p.get("y", .45)); bw, bh = W*.82, H*.28; x0, y0 = W*.09, cy-bh/2; glass(img, x0, y0, x0+bw, y0+bh, W*.04, col(c, p.get("accent"), "#5b7bff"), a)
    txt(img, c, p.get("title", ""), W/2, y0+bh*.1, W*.04, col(c, p.get("color")), alpha=a, maxw=bw*.9)
    lo, hi = min(vals), max(vals); pts = [(x0+bw*.08+bw*.84*i/(len(vals)-1), y0+bh*.85-bh*.6*(v-lo)/((hi-lo) or 1)) for i, v in enumerate(vals)]
    k = ease((t-.2)/min(1.5, dur*.6))*(len(pts)-1); acc = col(c, p.get("accent"), "#ffffff")[::-1]
    for i in range(len(pts)-1):
        f = clamp(k-i)
        if f > 0: cv2.line(img, (int(pts[i][0]), int(pts[i][1])), (int(pts[i][0]+(pts[i+1][0]-pts[i][0])*f), int(pts[i][1]+(pts[i+1][1]-pts[i][1])*f)), acc, max(3, int(W*.008)), cv2.LINE_AA)
    for i, (x, y) in enumerate(pts):
        if k >= i: cv2.circle(img, (int(x), int(y)), int(W*.014), (255,255,255), -1, cv2.LINE_AA)

TIER = {"S": "#ff7f7f", "A": "#ffbf7f", "B": "#ffdf7f", "C": "#bfff7f", "D": "#7fbfff", "E": "#bf7fff"}
def t_tier(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); rows = []
    for l in lines_of(p.get("rows")):
        if ":" in l: k, v = l.split(":", 1); rows.append((k.strip(), [x.strip() for x in v.split(",") if x.strip()]))
    if not rows: return
    cmap = dict(TIER); 
    for kv in (p.get("colors") or "").split(","):
        if ":" in kv: k, v = kv.split(":", 1); cmap[k.strip()] = v.strip()
    y0, y1 = H*float(p.get("y0", .5)), H*float(p.get("y1", .95)); rh = (y1-y0)/len(rows); x0, x1 = W*.04, W*.96; lw = W*.13
    total = sum(len(r[1]) for r in rows) or 1; seen = 0; mf, mt = (p.get("morph_from") or "").strip().lower(), p.get("morph_to", ""); mp = clamp((t-dur*.72)/(dur*.2)) if mf else 0
    for ri, (k, items) in enumerate(rows):
        ry = y0+ri*rh; q = ease((t-ri*.12)/.35)
        rrect(img, x0, ry+2, x1, ry+rh-2, 6, (28,28,32), 235, a*q); rrect(img, x0, ry+2, x0+lw, ry+rh-2, 6, hexrgb(cmap.get(k, "#cccccc")), 255, a*q)
        txt(img, c, k, x0+lw/2, ry+rh/2, min(rh*.6, W*.08), (20,20,20), alpha=a*q); cx = x0+lw+W*.015
        for it in items:
            pr = ease((t-.5-seen/total*(dur*.5))/.3); seen += 1; ismorph = mf and it.lower() == mf; label = it
            if ismorph and mp > 0: label = mt if mp > .5 else it
            sz = min(rh*.34, W*.042); w = font(sz).getlength(label)+W*.04
            if cx+w > x1-W*.01: break
            fillc = col(c, p.get("accent"), "#ffffff") if (ismorph and mp > 0) else (245,245,245)
            sc = (1+.25*math.sin(math.pi*mp) if ismorph else 1)*(.6+.4*back(pr))
            rrect(img, cx, ry+rh*.18, cx+w, ry+rh*.82, rh*.2, fillc, 255, a*pr, scale=sc, shadow=3); txt(img, c, label, cx+w/2, ry+rh/2, sz, (20,20,20), alpha=a*pr, scale=sc); cx += w+W*.012

def t_steps(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); st = lines_of(p.get("steps"))
    if not st: return
    y0, y1 = H*float(p.get("y0", .5)), H*float(p.get("y1", .94)); glass(img, W*.05, y0, W*.95, y1, W*.04, col(c, p.get("accent"), "#ffffff"), a, .7)
    txt(img, c, p.get("title", ""), W*.5, y0+H*.03, W*.045, col(c, p.get("color")), alpha=a, maxw=W*.8); top = y0+H*.065; rh = (y1-top-H*.02)/len(st)
    for i, s in enumerate(st):
        q = ease((t-.3-i*(dur*.6/len(st)))/.35); cy = top+rh*(i+.5); r = min(rh*.34, W*.045)
        cv2.circle(img, (int(W*.12), int(cy)), int(r*q), col(c, p.get("accent"), "#ffffff")[::-1], -1, cv2.LINE_AA); txt(img, c, str(i+1), W*.12, cy, r*1.1, (20,20,20), alpha=a*q)
        txt(img, c, s, W*.19, cy, min(rh*.34, W*.044), col(c, p.get("color")), "l", alpha=a*q, maxw=W*.7)

def t_title(img, t, dur, p, c):
    W, H = c["W"], c["H"]; grad_bg(img, col(c, p.get("bg1"), "#0a0a0a"), col(c, p.get("bg2"), "#1d1d22")); fade = clamp((dur-t)/.01)
    if p.get("logo"): logo(img, c, p["logo"], W/2, H*.14, .07, ease(t/.5))
    ws = (p.get("title") or "").split(); size, lines = fit_lines(" ".join(ws), W*.84, W*.12, H*.4, None, 4); k = 0; cy = H*.46-len(lines)*size*.57; tc = col(c, p.get("color"))
    for li, l in enumerate(lines):
        x = W/2-font(size).getlength(l)/2
        for w in l.split():
            q = ease((t-.1-k*.09)/.4); k += 1; ww = font(size).getlength(w+" ")
            txt(img, c, w, x+ww/2-font(size).getlength(" ")/2, cy+li*size*1.15+(1-q)*size*.5, size, tc, alpha=q, shadow=3); x += ww
    if p.get("subtitle"): txt(img, c, p["subtitle"], W/2, H*.46+len(lines)*size*.62, W*.045, col(c, p.get("accent"), "#cccccc"), alpha=ease((t-.6)/.5), maxw=W*.8)

def t_outro(img, t, dur, p, c):
    W, H = c["W"], c["H"]; grad_bg(img, col(c, p.get("bg1"), "#0a0a0a"), col(c, p.get("bg2"), "#1d1d22")); q = ease(t/.5)
    if p.get("logo"): logo(img, c, p["logo"], W/2, H*.33, .12, q)
    txt(img, c, p.get("headline", "Dzięki za oglądanie"), W/2, H*.5, W*.08, col(c, p.get("color")), alpha=q, maxw=W*.84, shadow=3)
    if p.get("url"): rrect(img, W*.12, H*.6, W*.88, H*.68, H*.04, col(c, p.get("accent"), "#ffffff"), 255, ease((t-.3)/.4), scale=1+.02*math.sin(t*5)); txt(img, c, p["url"], W/2, H*.64, W*.052, col(c, p.get("btn_text"), "#000000"), alpha=ease((t-.3)/.4), maxw=W*.7)

def t_pills(img, t, dur, p, c):
    W, H = c["W"], c["H"]; it = lines_of(p.get("items")); a = vis(t, dur, .3)
    y = H*float(p.get("y", .55)); sz = W*.045; x = W*.06; yy = y; per = max(.3, dur*.7/max(1, len(it)))
    for i, s in enumerate(it):
        q = ease((t-.15-i*per)/.35); w = font(sz).getlength(s)+W*.07
        if x+w > W*.94: x = W*.06; yy += H*.075
        rrect(img, x, yy, x+w, yy+H*.06, H*.03, col(c, p.get("bg"), "#ffffff"), 255, a*q, shadow=6, scale=.7+.3*back(q)); txt(img, c, s, x+w/2, yy+H*.03, sz, col(c, p.get("color"), "#000000"), alpha=a*q, scale=.7+.3*back(q)); x += w+W*.025

def t_counter(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur); f, to = float(p.get("from", 0) or 0), float(p.get("to", 100) or 0); v = f+(to-f)*ease(t/max(.5, dur*.8)); y = H*float(p.get("y", .45))
    txt(img, c, f"{p.get('prefix','')}{v:,.0f}{p.get('suffix','')}".replace(",", " "), W/2, y, W*.2, col(c, p.get("color")), alpha=a, shadow=4); txt(img, c, p.get("label", ""), W/2, y+H*.09, W*.045, (230,230,230), alpha=a, maxw=W*.8)

def t_ring(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur); x, y = int(W*float(p.get("x", .5))), int(H*float(p.get("y", .5))); r = int(W*float(p.get("r", .12))); k = col(c, p.get("color"), "#ffd600")[::-1]
    ov = img.copy(); cv2.ellipse(ov, (x, y), (r, r), -90, 0, int(360*ease(t/.5)), k, max(4, int(W*.008)), cv2.LINE_AA)
    pr = (t % 1.0); cv2.circle(ov, (x, y), int(r*(1+.4*pr)), k, 2, cv2.LINE_AA); cv2.addWeighted(ov, a, img, 1-a, 0, img)
    if p.get("label"): txt(img, c, p["label"], x, y+r+H*.04, W*.04, col(c, p.get("color"), "#ffd600"), alpha=a, stroke=3, maxw=W*.6)

def t_arrow(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur); x, y = W*float(p.get("x", .5)), H*float(p.get("y", .5)); ang = math.radians(float(p.get("angle", 90))); L = W*.18*ease(t/.4)+math.sin(t*7)*W*.01
    x2, y2 = x+math.cos(ang)*L, y+math.sin(ang)*L; ov = img.copy(); k = col(c, p.get("color"), "#ffd600")[::-1]; th = max(6, int(W*.014))
    cv2.arrowedLine(ov, (int(x), int(y)), (int(x2), int(y2)), k, th, cv2.LINE_AA, tipLength=.35); cv2.addWeighted(ov, a, img, 1-a, 0, img)
    if p.get("text"): txt(img, c, p["text"], x-math.cos(ang)*W*.1, y-math.sin(ang)*W*.1, W*.05, col(c, p.get("color"), "#ffd600"), alpha=a, stroke=3)

def t_sticker(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .35); s = int(W*float(p.get("size", .2)))*1; base = col(c, p.get("color"), "#e62d2d"); q = back(t/.5)
    g = np.zeros((s, s, 4), np.uint8); yy = np.linspace(1.15, .75, s)[:, None, None]; g[..., :3] = np.clip(np.array(base, np.float32)*yy, 0, 255).astype(np.uint8); g[..., 3] = 255
    m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, s-1, s-1), int(s*.24), fill=255); g[..., 3] = np.array(m)
    im = Image.fromarray(g, "RGBA"); d = ImageDraw.Draw(im); d.rounded_rectangle((int(s*.06), int(s*.04), int(s*.94), int(s*.5)), int(s*.2), fill=(255,255,255,45))
    sp = text_sprite(p.get("symbol", "?"), s*.6, (255,255,255), 0, (0,0,0), 0, None, 3); im.alpha_composite(Image.fromarray(sp, "RGBA"), (s//2-sp.shape[1]//2, s//2-sp.shape[0]//2))
    im = im.rotate(float(p.get("rot", -10))+math.sin(t*3)*3, expand=True, resample=Image.BICUBIC); arr = np.array(im)
    sh = cv2.GaussianBlur(arr[..., 3].astype(np.float32)/255, (0,0), s*.05); base_sp = np.dstack([np.zeros(arr.shape[:2]+(3,), np.uint8), (sh*120).astype(np.uint8)])
    arr = np.array(Image.alpha_composite(Image.fromarray(np.roll(base_sp, int(s*.04), 0), "RGBA"), im)); sc = max(.05, q)
    arr = cv2.resize(arr, (int(arr.shape[1]*sc), int(arr.shape[0]*sc))); over(img, arr, int(W*float(p.get("x", .8))-arr.shape[1]/2), int(H*float(p.get("y", .3))-arr.shape[0]/2), a)

def t_progress(img, t, dur, p, c):
    W, H = c["W"], c["H"]; y = int(H*float(p.get("y", .985))); h = max(4, int(H*.008)); cv2.rectangle(img, (0, y), (int(W*clamp(t/dur)), y+h), col(c, p.get("color"), "#ffffff")[::-1], -1)

def t_banner(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .35); y = H*float(p.get("y", .955)); h = H*.085; sl = (1-ease(t/.35))*h
    rrect(img, W*.03, y-h/2+sl, W*.97, y+h/2+sl, h*.2, col(c, p.get("bg"), "#000000"), 238, a, shadow=8); x = W*.05
    if p.get("step"):
        rrect(img, x, y-h*.3+sl, x+h*.6, y+h*.3+sl, h*.12, col(c, p.get("accent"), "#ffffff"), 255, a); txt(img, c, p["step"], x+h*.3, y+sl, h*.42, (0, 0, 0), alpha=a); x += h*.82
    txt(img, c, p.get("text", ""), x, y+sl, h*.44, col(c, p.get("color"), "#ffffff"), "l", alpha=a, maxw=W*.94-x)

def t_quote(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); acc = col(c, p.get("accent"), "#ffd600"); s = p.get("text", "")
    if not s.strip(): return
    sz, lines = fit_lines(s, W*.7, W*float(p.get("size", .062)), H*.3, c.get("font"), 6); th = len(lines)*sz*1.15; top = H*.075
    bh = top+th+(H*.075 if p.get("author") else H*.035); bw = W*.86; x0 = (W-bw)/2
    cy = H*float(p.get("y", .45)); y0 = cy-bh/2+(1-ease(t/.45))*H*.03
    glass(img, x0, y0, x0+bw, y0+bh, W*.045, acc, a)
    txt(img, c, "\u201d", x0+W*.1, y0+H*.045, W*.16, acc, alpha=a)
    txt(img, c, "\n".join(lines), W/2, y0+top+th/2, sz, col(c, p.get("color")), alpha=a, shadow=2)
    if p.get("author"): txt(img, c, "— "+p["author"], W/2, y0+bh-H*.035, W*.036, (225,225,225), alpha=a*ease((t-.35)/.4), maxw=bw*.8)

def t_checklist(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); it = lines_of(p.get("items"))
    if not it: return
    y0 = H*float(p.get("y", .5)); rh = H*.068; gap = rh*1.18; per = max(.35, dur*.6/len(it)); acc = col(c, p.get("accent"), "#3ddc84")
    if p.get("title"): txt(img, c, p["title"], W/2, y0-rh, W*.052, col(c, p.get("color")), alpha=a, stroke=3, maxw=W*.84, shadow=3)
    marks = []
    for i, s in enumerate(it):
        q = ease((t-.15-i*per)/.3); cy = y0+i*gap; x0 = W*.08+(1-q)*W*.06
        rrect(img, x0, cy-rh/2, W*.92, cy+rh/2, rh*.28, col(c, p.get("bg"), "#141418"), 225, a*q, shadow=6)
        bx, r = x0+rh*.55, rh*.27; k = ease((t-.4-i*per)/.25); marks.append((bx, cy, r, k, q))
        txt(img, c, s, x0+rh*1.05, cy, min(rh*.42, W*.045), col(c, p.get("color")), "l", alpha=a*q, maxw=W*.92-x0-rh*1.3)
    ov = img.copy()
    for bx, cy, r, k, q in marks:
        if q <= 0: continue
        cv2.circle(ov, (int(bx), int(cy)), int(r), acc[::-1] if k > 0 else (90, 90, 96), -1 if k > 0 else max(2, int(r*.18)), cv2.LINE_AA)
        if k > 0:
            p1, p2, p3 = np.array([bx-r*.45, cy+r*.02]), np.array([bx-r*.1, cy+r*.38]), np.array([bx+r*.5, cy-r*.35])   # ptaszek rysowany w dwoch ruchach
            pts = [p1, p1+(p2-p1)*min(1, k*2)] + ([p2+(p3-p2)*(k-.5)*2] if k > .5 else [])
            cv2.polylines(ov, [np.array(pts, np.int32)], False, (255, 255, 255), max(3, int(r*.28)), cv2.LINE_AA)
    cv2.addWeighted(ov, a, img, 1-a, 0, img)

def t_countdown(img, t, dur, p, c):
    W, H = c["W"], c["H"]; n = max(1, int(float(p.get("from", 3) or 3))); per = dur/n; k = min(n-1, int(t/per)); lt = (t-k*per)/per
    cx, cy, r = W*.5, H*float(p.get("y", .45)), W*float(p.get("size", .2)); acc = col(c, p.get("color"), "#ffffff"); a = clamp(min(t/.15, (dur-t)/.15))
    ov = img.copy(); cv2.circle(ov, (int(cx), int(cy)), int(r), (0, 0, 0), -1, cv2.LINE_AA); cv2.addWeighted(ov, .35*a, img, 1-.35*a, 0, img)
    ov = img.copy(); cv2.ellipse(ov, (int(cx), int(cy)), (int(r), int(r)), -90, 0, int(360*(1-lt)), acc[::-1], max(4, int(W*.01)), cv2.LINE_AA); cv2.addWeighted(ov, a, img, 1-a, 0, img)
    txt(img, c, str(n-k), cx, cy, r*1.15, acc, alpha=a*min(1, (1-lt)*4), scale=.6+.4*back(lt/.35), shadow=4)
    if p.get("label"): txt(img, c, p["label"], cx, cy+r+H*.045, W*.045, acc, alpha=a, stroke=3, maxw=W*.84)

def t_compare(img, t, dur, p, c):
    W, H = c["W"], c["H"]; a = vis(t, dur, .4); cy = H*float(p.get("y", .45)); bw, bh, g = W*.41, H*.19, W*.035
    for side in (0, 1):
        q = ease((t-side*.15)/.45); sl = (1-q)*W*.12*(-1 if side == 0 else 1); x0 = W/2-g/2-bw+sl if side == 0 else W/2+g/2+sl
        ac = col(c, p.get("left_color" if side == 0 else "right_color"), "#ff5a5a" if side == 0 else "#3ddc84")
        glass(img, x0, cy-bh/2, x0+bw, cy+bh/2, W*.035, ac, a*q, .8)
        txt(img, c, p.get("left_value" if side == 0 else "right_value", ""), x0+bw/2, cy-bh*.1, W*.085, ac, alpha=a*q, shadow=3, maxw=bw*.86)
        txt(img, c, p.get("left_label" if side == 0 else "right_label", ""), x0+bw/2, cy+bh*.28, W*.036, col(c, p.get("color")), alpha=a*q, maxw=bw*.86)
    q = back(clamp((t-.35)/.4)); r = W*.06*q
    if r > 2:
        ov = img.copy(); cv2.circle(ov, (int(W/2), int(cy)), int(r), col(c, p.get("accent"), "#ffffff")[::-1], -1, cv2.LINE_AA); cv2.addWeighted(ov, a, img, 1-a, 0, img)
        txt(img, c, "VS", W/2, cy, r*.85, (20, 20, 20), alpha=a)

def P_(k, label, typ="text", d="", **kw): return dict(k=k, label=label, type=typ, default=d, **kw)
Y = lambda d=.5: P_("y", "Pozycja Y", "num", d, min=0, max=1, step=.01)
TEMPLATES = {
 "popup": dict(name="Pop-up napis", cat="Napisy", dur=1.8, fn=t_popup, params=[P_("text", "Tekst", "area", "Ważne!"), P_("anim", "Animacja", "sel", "bounce", opts=["bounce", "rise", "type", "glitch"]), P_("color", "Kolor", "color", "#ffffff"), P_("stroke", "Obrys", "color", "#000000"), P_("size", "Rozmiar", "num", .09, min=.03, max=.25, step=.005), Y(.5), P_("x", "Pozycja X", "num", .5, min=0, max=1, step=.01)]),
 "lower3": dict(name="Lower third", cat="Napisy", dur=3.5, fn=t_lower3, params=[P_("name", "Imię i nazwisko", "text", "Jan Dobrzycki"), P_("role", "Funkcja", "text", "Marketing"), P_("bg", "Tło", "color", "#111111"), P_("accent", "Akcent", "color", "#ffffff"), P_("color", "Tekst", "color", "#ffffff"), P_("logo", "Logo", "logo", ""), Y(.78)]),
 "cta": dict(name="CTA / link", cat="Napisy", dur=3.0, fn=t_cta, params=[P_("text", "Tekst", "text", "Obserwuj po więcej"), P_("url", "Adres (opcja)", "text", "powe.edu.pl"), P_("logo", "Logo", "logo", ""), P_("bg", "Tło", "color", "#ffffff"), P_("color", "Tekst", "color", "#000000"), P_("accent", "Kolor adresu", "color", "#555555"), Y(.86)]),
 "stat": dict(name="Karta ze statystyką", cat="Dane", dur=3.0, fn=t_stat, params=[P_("value", "Wartość", "text", "92%"), P_("label", "Opis", "text", "zdało maturę"), P_("count", "Animuj liczbę", "bool", True), P_("accent", "Akcent", "color", "#5b7bff"), P_("color", "Kolor liczby", "color", "#ffffff"), Y(.4)]),
 "bars": dict(name="Wykres słupkowy", cat="Dane", dur=4.0, fn=t_bars, params=[P_("title", "Tytuł", "text", "Wyniki"), P_("labels", "Etykiety (linia = jedna)", "area", "A\nB\nC"), P_("values", "Wartości (linia = jedna)", "area", "40\n70\n55"), P_("accent", "Akcent", "color", "#5b7bff"), P_("color", "Tekst", "color", "#ffffff"), Y(.45)]),
 "line": dict(name="Wykres liniowy", cat="Dane", dur=4.0, fn=t_line, params=[P_("title", "Tytuł", "text", "Trend"), P_("values", "Wartości (linia = jedna)", "area", "10\n25\n20\n45\n60"), P_("accent", "Akcent", "color", "#ffffff"), P_("color", "Tekst", "color", "#ffffff"), Y(.45)]),
 "tier": dict(name="Tierlista", cat="Plansze", dur=7.0, fn=t_tier, params=[P_("rows", "Wiersze (S: a, b)", "area", "S: ekonomia\nA: matematyka\nB: biznes\nC: logistyka"), P_("morph_from", "Element → zamień", "text", ""), P_("morph_to", "…na tekst", "text", "powe.edu.pl"), P_("accent", "Kolor zamiany", "color", "#ffd600"), P_("colors", "Kolory (S:#hex,A:#hex)", "text", ""), P_("y0", "Góra panelu", "num", .5, min=0, max=1, step=.01), P_("y1", "Dół panelu", "num", .95, min=0, max=1, step=.01)]),
 "steps": dict(name="Panel „krok po kroku”", cat="Plansze", dur=6.0, fn=t_steps, params=[P_("title", "Tytuł", "text", "Krok po kroku"), P_("steps", "Kroki (linia = jeden)", "area", "Oblicz kwotę\nOdejmij prowizję\nPodaj wynik"), P_("accent", "Akcent", "color", "#ffffff"), P_("color", "Tekst", "color", "#ffffff"), P_("y0", "Góra panelu", "num", .5, min=0, max=1, step=.01), P_("y1", "Dół panelu", "num", .94, min=0, max=1, step=.01)]),
 "title": dict(name="Plansza tytułowa", cat="Plansze", dur=2.5, fn=t_title, full=True, params=[P_("title", "Tytuł", "area", "Tierlista zadań na maturze"), P_("subtitle", "Podtytuł", "text", ""), P_("bg1", "Tło góra", "color", "#0a0a0a"), P_("bg2", "Tło dół", "color", "#1d1d22"), P_("color", "Tekst", "color", "#ffffff"), P_("accent", "Podtytuł", "color", "#cccccc"), P_("logo", "Logo", "logo", "")]),
 "outro": dict(name="Plansza końcowa", cat="Plansze", dur=3.0, fn=t_outro, full=True, params=[P_("headline", "Nagłówek", "text", "Dzięki za oglądanie"), P_("url", "Adres", "text", "powe.edu.pl"), P_("logo", "Logo", "logo", ""), P_("bg1", "Tło góra", "color", "#0a0a0a"), P_("bg2", "Tło dół", "color", "#1d1d22"), P_("color", "Tekst", "color", "#ffffff"), P_("accent", "Przycisk", "color", "#ffffff"), P_("btn_text", "Tekst przycisku", "color", "#000000")]),
 "pills": dict(name="Pastylki z listą", cat="Napisy", dur=4.0, fn=t_pills, params=[P_("items", "Elementy (linia = jeden)", "area", "Matematyka\nAngielski\nPolski"), P_("bg", "Pastylka", "color", "#ffffff"), P_("color", "Tekst", "color", "#000000"), Y(.55)]),
 "counter": dict(name="Licznik", cat="Dane", dur=3.0, fn=t_counter, params=[P_("from", "Od", "num", 0), P_("to", "Do", "num", 1000), P_("prefix", "Przedrostek", "text", ""), P_("suffix", "Przyrostek", "text", " zł"), P_("label", "Opis", "text", ""), P_("color", "Kolor", "color", "#ffffff"), Y(.45)]),
 "ring": dict(name="Obwódka / wskaźnik", cat="Akcenty", dur=2.5, fn=t_ring, params=[P_("x", "X", "num", .5, min=0, max=1, step=.01), Y(.5), P_("r", "Promień", "num", .12, min=.03, max=.4, step=.01), P_("color", "Kolor", "color", "#ffd600"), P_("label", "Podpis", "text", "")]),
 "arrow": dict(name="Strzałka", cat="Akcenty", dur=2.5, fn=t_arrow, params=[P_("x", "X", "num", .5, min=0, max=1, step=.01), Y(.5), P_("angle", "Kąt (stopnie)", "num", 90, min=0, max=360, step=5), P_("color", "Kolor", "color", "#ffd600"), P_("text", "Podpis", "text", "")]),
 "sticker": dict(name="Naklejka (karta ze znakiem)", cat="Akcenty", dur=2.5, fn=t_sticker, params=[P_("symbol", "Znak", "text", "?"), P_("color", "Kolor", "color", "#e62d2d"), P_("size", "Rozmiar", "num", .2, min=.08, max=.5, step=.01), P_("rot", "Obrót", "num", -10, min=-45, max=45, step=1), P_("x", "X", "num", .8, min=0, max=1, step=.01), Y(.3)]),
 "banner": dict(name="Pasek z podpisem", cat="Napisy", dur=3.5, fn=t_banner, params=[P_("step", "Numer", "text", "1"), P_("text", "Tekst", "text", "Opis kroku"), P_("bg", "Tło", "color", "#000000"), P_("accent", "Akcent", "color", "#ffffff"), P_("color", "Tekst", "color", "#ffffff"), Y(.955)]),
 "progress": dict(name="Pasek postępu", cat="Akcenty", dur=5.0, fn=t_progress, params=[P_("color", "Kolor", "color", "#ffffff"), Y(.985)]),
 "quote": dict(name="Cytat", cat="Napisy", dur=4.0, fn=t_quote, params=[P_("text", "Cytat", "area", "Najlepszy moment na start był wczoraj. Drugi najlepszy jest dziś."), P_("author", "Autor", "text", ""), P_("accent", "Akcent", "color", "#ffd600"), P_("color", "Tekst", "color", "#ffffff"), P_("size", "Rozmiar", "num", .062, min=.03, max=.1, step=.002), Y(.45)]),
 "checklist": dict(name="Lista z odhaczaniem", cat="Plansze", dur=5.0, fn=t_checklist, params=[P_("title", "Tytuł", "text", "Co musisz mieć"), P_("items", "Punkty (linia = jeden)", "area", "Plan nauki\nArkusze z lat ubiegłych\nDużo snu"), P_("accent", "Kolor ptaszka", "color", "#3ddc84"), P_("bg", "Tło wiersza", "color", "#141418"), P_("color", "Tekst", "color", "#ffffff"), Y(.5)]),
 "countdown": dict(name="Odliczanie 3-2-1", cat="Akcenty", dur=3.0, fn=t_countdown, params=[P_("from", "Od", "num", 3, min=1, max=10, step=1), P_("label", "Podpis", "text", ""), P_("color", "Kolor", "color", "#ffffff"), P_("size", "Rozmiar", "num", .2, min=.08, max=.4, step=.01), Y(.45)]),
 "compare": dict(name="Porównanie A vs B", cat="Dane", dur=4.0, fn=t_compare, params=[P_("left_label", "Lewa: opis", "text", "Bez planu"), P_("left_value", "Lewa: wartość", "text", "42%"), P_("right_label", "Prawa: opis", "text", "Z planem"), P_("right_value", "Prawa: wartość", "text", "91%"), P_("left_color", "Lewa: kolor", "color", "#ff5a5a"), P_("right_color", "Prawa: kolor", "color", "#3ddc84"), P_("accent", "Znaczek VS", "color", "#ffffff"), P_("color", "Tekst", "color", "#ffffff"), Y(.45)]),
}
def public_templates():
    return [dict(id=k, name=v["name"], cat=v["cat"], dur=v["dur"], full=bool(v.get("full")), params=v["params"]+[dict(k="font", label="Font", type="font", default="")]) for k, v in TEMPLATES.items()]
def default_params(tid): return {q["k"]: q["default"] for q in TEMPLATES[tid]["params"]}
def draw(tid, img, t, dur, p, c):
    t_ = TEMPLATES.get(tid)
    if t_:
        c["font"] = (p or {}).get("font") or None
        t_["fn"](img, t, dur, {**default_params(tid), **(p or {})}, c)
