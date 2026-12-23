"""Przeniesienie projektów z wersji 2-3 (oś główna + nakładki) do modelu v4. Pliki zostają na miejscu, stary projekt się nie zmienia."""
import os, json, uuid
from fe_media import kind_of

def _dir(user): return os.path.join(user, "projects")
def _load(user, pid):
    with open(os.path.join(_dir(user), os.path.basename(pid), "project.json"), encoding="utf-8") as f: return json.load(f)
def found(user):
    out = []
    if not os.path.isdir(_dir(user)): return out
    for pid in os.listdir(_dir(user)):
        try: P = _load(user, pid)
        except (OSError, ValueError): continue
        if P.get("seq"): out.append(dict(id=pid, name=P.get("name") or "Projekt", clips=len(P["seq"]), t=os.path.getmtime(os.path.join(_dir(user), pid, "project.json"))))
    return sorted(out, key=lambda p: -p["t"])
def _text(p): return " ".join(str(v) for k, v in (p or {}).items() if isinstance(v, str) and v.strip() and k not in ("font", "logo", "icon", "style", "anim") and not v.startswith(("#", "brand:")))[:160]
def convert(user, pid, probe):
    O = _load(user, pid); d = os.path.join(_dir(user), os.path.basename(pid)); u = lambda: uuid.uuid4().hex[:8]; files, media, clips = {}, {}, []
    for mid, m in (O.get("media") or {}).items():
        p = os.path.join(d, m.get("file") or "")
        if not os.path.isfile(p) or not kind_of(p): continue
        files[mid] = p; media[mid] = dict(id=mid, kind=m["kind"], name=m.get("name") or mid, dur=m.get("dur") or 3, w=m.get("w"), h=m.get("h"), audio=m.get("audio"), pending=True)
        if m.get("words"): media[mid]["words"] = [dict(w=w["w"], s=w["s"], e=w["e"], **({"key": True} if w.get("key") else {})) for w in m["words"]]
    t = 0.0
    for c in O.get("seq") or []:
        tf = c.get("tf") or {}; base = dict(track="v1", x=tf.get("x", 0), y=tf.get("y", 0), s=tf.get("s", 1), r=tf.get("r", 0))
        if c.get("kind") == "gfx": clips.append(dict(base, id=u(), kind="text", text=_text(c.get("p")) or "Plansza", size=.1, t=round(t, 3), dur=float(c.get("dur") or 2))); t += float(c.get("dur") or 2); continue
        m = media.get(c.get("media"))
        if not m: continue
        if m["kind"] == "image": clips.append(dict(base, id=u(), kind="image", media=m["id"], t=round(t, 3), dur=float(c.get("dur") or 3))); t += float(c.get("dur") or 3); continue
        a, b = c.get("trim") or [0, m["dur"]]; sp = float(c.get("speed") or 1); segs = [[a, b]]
        for w in (O["media"][m["id"]].get("words") or []):   # w v3 słowa miały flagę cut; w v4 cięcie to po prostu cięcie na osi
            if w.get("cut"): segs = [x for s, e in segs for x in ([[s, e]] if w["e"] <= s or w["s"] >= e else [[s, w["s"]], [w["e"], e]]) if x[1]-x[0] > .05]
        for s, e in segs: clips.append(dict(base, id=u(), kind="video", media=m["id"], t=round(t, 3), dur=round((e-s)/sp, 3), speed=sp, vol=0 if c.get("mute") else float(c.get("vol", 1)), **{"in": round(s, 3)})); t += (e-s)/sp
    tracks = [dict(id="v1", kind="v"), dict(id="v2", kind="v"), dict(id="v3", kind="v"), dict(id="a1", kind="a")]
    for o in O.get("over") or []:
        if o.get("kind") == "media" and o.get("media") in media:
            k = media[o["media"]]["kind"]; full = o.get("fit") == "cover"; c = dict(id=u(), kind=k, media=o["media"], track="v2", t=o["t0"], dur=o["dur"], x=0 if full else o.get("x", .5)-.5, y=0 if full else o.get("y", .3)-.5, s=1 if full else o.get("w", .5), radius=0 if full else .05)
            if k == "video": c.update({"in": o.get("src_in", 0), "speed": 1, "vol": 0})
            clips.append(c)
        elif o.get("kind") == "graphic" and _text(o.get("p")): clips.append(dict(id=u(), kind="text", text=_text(o.get("p")), track="v3", t=o["t0"], dur=o["dur"], size=.06, box="solid", y=-.2))
    for mu in O.get("music") or []:
        if mu.get("media") in media: clips.append(dict(id=u(), kind="audio", media=mu["media"], music=True, track="a1", t=mu.get("t0", 0), dur=round(float(mu.get("dur") or max(1, t-mu.get("t0", 0))), 3), speed=1, vol=mu.get("vol", .18), loop=True, fi=mu.get("fi", .4), fo=mu.get("fo", 1.5), **{"in": mu.get("src_in") or 0}))
    if not clips: raise ValueError("W tym projekcie nie ma klipów, które da się przenieść (brak plików źródłowych).")
    return dict(v=4, name=O.get("name") or "Projekt", canvas=O.get("canvas") or "9:16", fps=30, bg="#000000", magnet=True, media=media, tracks=tracks, clips=clips, captions=dict(on=bool((O.get("cap") or {}).get("on", True))), audio=dict(duck=True, duckTo=.35, norm=True), markers=[dict(t=m["t"], label=m.get("label") or "") for m in O.get("markers") or []]), files
