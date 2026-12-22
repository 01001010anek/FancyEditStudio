"""Proces roboczy renderu rownoleglego: FancyEditStudio.exe --render-chunk zadanie.json (albo python fe_worker.py zadanie.json).
Zadanie: P, pdir, W, H, fps, preview, a, b, path, enc. Postep zapisuje do <zadanie>.prog, koniec do <zadanie>.done (JSON)."""
import os, sys, json, traceback

def main(job_path):
    J = json.load(open(job_path, encoding="utf-8")); prog, done, stop = job_path+".prog", job_path+".done", job_path+".stop"
    try:
        import fe_render as R
        def progress(n):
            try: open(prog, "w").write(str(n))
            except OSError: pass
        notes = R.render_range(J["P"], J["pdir"], J["W"], J["H"], J["fps"], J["preview"], J["a"], J["b"], J["path"], J["enc"], progress, lambda: os.path.exists(stop))
        res = dict(ok=True, notes=notes)
    except Exception as e:
        res = dict(ok=False, error=f"{e}", tb=traceback.format_exc()[-800:])
    with open(done+".tmp", "w", encoding="utf-8") as f: json.dump(res, f)
    os.replace(done+".tmp", done)

def command(job_path):
    if getattr(sys, "frozen", False): return [sys.executable, "--render-chunk", job_path]
    return [sys.executable, os.path.abspath(__file__), job_path]

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); main(sys.argv[1])
