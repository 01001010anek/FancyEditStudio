"""Menedzer modeli: pobieranie z postepem, pauza/wznawianie/anulowanie (HTTP Range)."""
import os, threading, time, shutil
import requests
from fe_core import MODELS

WH = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]
GH = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/"
CATALOG = [
 dict(id="whisper-tiny", group="Transkrypcja", name="Whisper tiny", note="najszybszy, słabsza jakość", repo="Systran/faster-whisper-tiny", approx=75),
 dict(id="whisper-base", group="Transkrypcja", name="Whisper base", note="szybki, przeciętna jakość", repo="Systran/faster-whisper-base", approx=145),
 dict(id="whisper-small", group="Transkrypcja", name="Whisper small", note="zalecany (polski)", repo="Systran/faster-whisper-small", approx=484),
 dict(id="whisper-medium", group="Transkrypcja", name="Whisper medium", note="najdokładniejszy, wolny", repo="Systran/faster-whisper-medium", approx=1530),
 dict(id="u2net_human_seg", group="Wycinanie osoby", name="U²-Net (człowiek)", note="dobre krawędzie, ok. 0,3–1 s/klatkę na CPU", url=GH+"u2net_human_seg.onnx", file="u2net_human_seg.onnx", sub="u2net", approx=176),
 dict(id="isnet-general-use", group="Wycinanie osoby", name="IS-Net (ogólny)", note="dokładniejszy, cięższy", url=GH+"isnet-general-use.onnx", file="isnet-general-use.onnx", sub="u2net", approx=170),
 dict(id="rvm", group="Wycinanie osoby", name="Robust Video Matting", note="stabilny w czasie, szybki", url="https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx", file="rvm_mobilenetv3_fp32.onnx", sub="rvm", approx=15),
]
ST = {m["id"]: dict(state="none", done=0, total=0, speed=0.0, err="", flag=None) for m in CATALOG}
def entry(mid): return next(m for m in CATALOG if m["id"] == mid)

def targets(m):
    if "repo" in m:
        d = os.path.join(MODELS, "whisper", m["id"].split("-")[1])
        return [(f"https://huggingface.co/{m['repo']}/resolve/main/{f}", os.path.join(d, f)) for f in WH]
    d = os.path.join(MODELS, m["sub"]); return [(m["url"], os.path.join(d, m["file"]))]

def is_ready(m): return all(os.path.exists(p) for _, p in targets(m))
def whisper_dir(size): return os.path.join(MODELS, "whisper", size)
def onnx_path(mid): m = entry(mid); return targets(m)[0][1]

def status():
    out = []
    for m in CATALOG:
        s = ST[m["id"]]; st = s["state"]
        if st in ("none", "ready", "error") and is_ready(m): st = "ready"
        elif st == "ready": st = "none"
        parts = sum(os.path.getsize(p+".part") for _, p in targets(m) if os.path.exists(p+".part"))
        out.append(dict(id=m["id"], group=m["group"], name=m["name"], note=m["note"], approx=m["approx"], state=st, done=s["done"] if st == "downloading" else parts, total=s["total"], speed=s["speed"], err=s["err"], paused_bytes=parts))
    return out

def _run(m):
    s = ST[m["id"]]; s.update(state="downloading", err="", flag=None, speed=0.0)
    try:
        tg = targets(m); sizes = []
        for url, path in tg:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            r = requests.head(url, allow_redirects=True, timeout=30); r.raise_for_status()
            sizes.append(int(r.headers.get("Content-Length") or r.headers.get("X-Linked-Size") or 0))
        s["total"] = sum(sizes) or m["approx"]*1024*1024; base = 0
        for (url, path), sz in zip(tg, sizes):
            if os.path.exists(path): base += os.path.getsize(path); s["done"] = base; continue
            part = path+".part"; have = os.path.getsize(part) if os.path.exists(part) else 0
            with requests.get(url, headers={"Range": f"bytes={have}-"} if have else {}, stream=True, timeout=30, allow_redirects=True) as r:
                if r.status_code == 416: have = sz
                else:
                    r.raise_for_status()
                    if have and r.status_code != 206: have = 0
                    t0, b0 = time.time(), have
                    with open(part, "ab" if have else "wb") as f:
                        for ch in r.iter_content(1 << 18):
                            if s["flag"]: break
                            f.write(ch); have += len(ch); s["done"] = base+have
                            dt = time.time()-t0
                            if dt > .5: s["speed"] = (have-b0)/dt
            if s["flag"] == "pause": s["state"] = "paused"; return
            if s["flag"] == "cancel":
                for _, p in tg:
                    if os.path.exists(p+".part"): os.remove(p+".part")
                s.update(state="none", done=0); return
            os.replace(part, path); base += os.path.getsize(path)
        s.update(state="ready", done=s["total"], speed=0.0)
    except Exception as e:
        s.update(state="error", err=f"{type(e).__name__}: {e}"[:240], speed=0.0)

def start(mid):
    s = ST[mid]
    if s["state"] == "downloading": return
    threading.Thread(target=_run, args=(entry(mid),), daemon=True).start()
def pause(mid):
    if ST[mid]["state"] == "downloading": ST[mid]["flag"] = "pause"
def cancel(mid):
    s = ST[mid]
    if s["state"] == "downloading": s["flag"] = "cancel"
    else:
        for _, p in targets(entry(mid)):
            if os.path.exists(p+".part"): os.remove(p+".part")
        s.update(state="none", done=0)
def delete(mid):
    for _, p in targets(entry(mid)):
        for q in (p, p+".part"):
            if os.path.exists(q): os.remove(q)
    ST[mid].update(state="none", done=0, err="")
def best_whisper():
    for sz in ("small", "medium", "base", "tiny"):
        if is_ready(entry("whisper-"+sz)): return sz
