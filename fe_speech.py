"""Transkrypcja Whisper: model pobiera się sam przy pierwszym użyciu (z paskiem postępu i wznawianiem)."""
import os, re, threading, time
import requests

MODELS = None   # ustawia app.py
H = "https://huggingface.co/"
CATALOG = [dict(id="tiny", name="Najszybszy", mb=75, repo="Systran/faster-whisper-tiny"), dict(id="base", name="Szybki", mb=145, repo="Systran/faster-whisper-base"), dict(id="small", name="Dokładny (zalecany)", mb=484, repo="Systran/faster-whisper-small"),
           dict(id="medium", name="Bardzo dokładny", mb=1530, repo="Systran/faster-whisper-medium"), dict(id="turbo", name="Najlepszy (large-v3-turbo)", mb=1620, repo="mobiuslabsgmbh/faster-whisper-large-v3-turbo")]
FILES = ["config.json", "tokenizer.json", "vocabulary.txt", "vocabulary.json", "preprocessor_config.json", "model.bin"]   # vocabulary.* i preprocessor są opcjonalne (404 = pomiń)
OPT = {"vocabulary.txt", "vocabulary.json", "preprocessor_config.json"}
def entry(i): return next((m for m in CATALOG if m["id"] == i), CATALOG[2])
def folder(i): return os.path.join(MODELS, "whisper", i)
def ready(i): d = folder(i); return all(os.path.exists(os.path.join(d, f)) for f in FILES if f not in OPT) and any(os.path.exists(os.path.join(d, f)) for f in ("vocabulary.txt", "vocabulary.json"))
def status(): return [dict(id=m["id"], name=m["name"], mb=m["mb"], ready=ready(m["id"])) for m in CATALOG]
def remove(i):
    import shutil; shutil.rmtree(folder(entry(i)["id"]), ignore_errors=True)
_DL = threading.Lock()
def download(i, cb, cancel):
    m = entry(i); d = folder(m["id"]); os.makedirs(d, exist_ok=True); tot = m["mb"]*1e6
    with _DL:
        for f in FILES:
            dst = os.path.join(d, f)
            if os.path.exists(dst): continue
            part = dst+".part"; have = os.path.getsize(part) if os.path.exists(part) else 0
            try:
                with requests.get(f"{H}{m['repo']}/resolve/main/{f}", headers={"Range": f"bytes={have}-"} if have else {}, stream=True, timeout=30) as r:
                    if r.status_code == 404 and f in OPT: continue
                    if r.status_code != 416:
                        r.raise_for_status(); have = have if r.status_code == 206 else 0
                        with open(part, "ab" if have else "wb") as out:
                            for ch in r.iter_content(1 << 18):
                                if cancel(): raise RuntimeError("anulowano")
                                out.write(ch); have += len(ch)
                                if f == "model.bin": cb(min(.99, have/tot), f"Pobieram model „{m['name']}” · {have/1e6:.0f} / {m['mb']} MB (tylko raz)")
            except requests.RequestException as e: raise RuntimeError(f"Nie udało się pobrać modelu mowy z huggingface.co ({type(e).__name__}). Sprawdź internet i spróbuj ponownie: pobieranie wznowi się od miejsca przerwania.")
            os.replace(part, dst)

_M = {}
def _model(i):
    from faster_whisper import WhisperModel
    if i in _M: return _M[i]
    _M.clear()
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0: _M[i] = WhisperModel(folder(i), device="cuda", compute_type="int8_float16"); return _M[i]
    except Exception: pass
    _M[i] = WhisperModel(folder(i), device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4)-1)); return _M[i]
HINT = dict(pl="Yyy, no więc, eee, zaczynamy. Yyy, tak.", en="Um, so, uh, let's start. Um, yes.")   # Whisper domyślnie wygładza mowę: gubi „yyy” i powtórzone zdania, a my chcemy je znaleźć i wyciąć
def gaps(words, quiet, dur):
    """Miejsca, w których słychać głos, a nie ma słów: [[s, e]]. quiet = zakresy ciszy."""
    out, t = [], 0.0
    for w in words+[dict(s=dur, e=dur)]:
        a, b = t, w["s"]; t = max(t, w["e"])
        if b-a > 1 and (b-a)-sum(max(0, min(b, y)-max(a, x)) for x, y in quiet) > .7:
            for x, y in quiet:   # bez ciszy i ogonków sąsiednich słów na brzegach
                if x < a+.3 and y > a: a = min(b, y-.1)
                if y > b-.3 and x < b: b = max(a, x+.1)
            out.append([round(a, 3), round(b, 3)])
    return out
def transcribe(pcm_path, size, lang, pairs, cb, cancel):
    import numpy as np
    from fe_media import run, silence
    size = entry(size)["id"]
    if not ready(size): download(size, lambda p, m: cb(p*.5, m), cancel)
    base = .5; cb(base, "Wczytuję model…"); raw = np.frombuffer(run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", pcm_path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]).stdout, np.int16).astype(np.float32)/32768
    lang = None if lang in (None, "", "auto") else lang; dur = len(raw)/16000
    def part(x, off, lo, hi, lg, prog=None):
        segs, info = _model(size).transcribe(x, language=lg, word_timestamps=True, vad_filter=True, condition_on_previous_text=False, initial_prompt=HINT.get(lg)); out = []
        for sg in segs:
            if cancel(): raise RuntimeError("anulowano")
            if prog is None and (sg.no_speech_prob > .6 or sg.avg_logprob < -1.1): continue
            for w in sg.words or []:
                t, m = w.word.strip(), off+(w.start+w.end)/2
                if t and lo <= m <= hi and w.end-w.start > .7+.12*len(t) and not re.match(r"(?i)^(y+|e+|m+|u+[mh]+|h+m+)\W*$", t): w.end = w.start+.7+.12*len(t); m = lo   # ostatnie słowo przed pominiętym zdaniem bywa rozciągnięte na całą dziurę
                if t and lo <= m <= hi: out.append(dict(w=t, s=round(max(lo, off+float(w.start)), 3), e=round(min(hi, off+float(w.end)), 3)))
            if prog: prog(sg.end/max(.1, info.duration), len(out))
        return out, info.language
    def go():
        words, lg = part(raw, 0, 0, dur, lang, lambda p, n: cb(min(.95, base+.45*p), f"Rozpoznaję mowę… {n} słów"))
        for a, b in gaps(words, silence(pcm_path, .5, .2), dur):   # drugie przejście po pominiętych fragmentach
            cb(.97, "Sprawdzam pominięte fragmenty…"); words += part(raw[int(a*16000):int(b*16000)], a, a, b, lg)[0]
        return sorted(words, key=lambda w: w["s"]), lg
    try: words, lg = go()
    except RuntimeError as e:   # np. brak bibliotek CUDA: licz na procesorze
        if str(e) == "anulowano" or not any(k in str(e).lower() for k in ("cuda", "cublas", "cudnn", "libcu")): raise
        from faster_whisper import WhisperModel
        _M[size] = WhisperModel(folder(size), device="cpu", compute_type="int8"); words, lg = go()
    for a, b in pairs or []:
        for w in words:
            c = w["w"].strip(".,!?;:")
            if a and c.lower() == a.lower().strip(): w["w"] = w["w"].replace(c, b)
    return dict(words=words, lang=lg)
