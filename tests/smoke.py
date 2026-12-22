"""Test dymny FancyEdit Studio: API, serwer MCP, szablony, przejscia, (z ffmpeg) import, napisy i eksport.
Uruchom:  python tests/smoke.py      (uzywa tymczasowego katalogu domowego, nie rusza Twoich projektow)"""
import os, sys, json, tempfile, shutil, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="fe_smoke_"); os.environ["USERPROFILE"] = os.environ["HOME"] = TMP
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import app as A, fe_tpl, fe_core, fe_render as R

c = A.app.test_client(); H = {"Host": "127.0.0.1:8765"}; ok = 0
def check(cond, what):
    global ok
    if not cond: print("FAIL:", what); sys.exit(1)
    ok += 1; print("ok  ", what)
def mcp(method, params=None, i=[0]):
    i[0] += 1; r = c.post("/mcp", json=dict(jsonrpc="2.0", id=i[0], method=method, params=params or {}), headers=H); assert r.status_code == 200, r.data; return r.get_json()
def tool(name, **args):
    r = mcp("tools/call", dict(name=name, arguments=args))["result"]
    if r.get("isError"): raise AssertionError(f"{name}: {r['content'][0]['text']}")
    t = next((x["text"] for x in r["content"] if x["type"] == "text"), "")
    try: return json.loads(t), r
    except ValueError: return t, r

# --- ochrona serwera
check(c.get("/api/info", headers={"Host": "evil.example:8765"}).status_code == 403, "obcy Host odrzucony")
check(c.post("/api/project", json={}, headers={**H, "Origin": "http://evil.example"}).status_code == 403, "obcy Origin odrzucony")
info = c.get("/api/info", headers=H).get_json(); check(info["version"] == A.VERSION and info["mcp_url"].endswith("/mcp"), "info + adres MCP")

# --- projekt i wersjonowanie
P = c.post("/api/project", json=dict(name="Smoke"), headers=H).get_json(); pid = P["id"]
r = c.post(f"/api/project/{pid}", json=P, headers=H).get_json(); check(r.get("rev", 0) >= 2, "zapis zwraca rev")
P["rev"] = r["rev"]

# --- MCP
init = mcp("initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="smoke", version="1")))
check(init["result"]["protocolVersion"] == "2025-06-18" and "tools" in init["result"]["capabilities"], "MCP initialize")
check(c.post("/mcp", json=dict(jsonrpc="2.0", method="notifications/initialized"), headers=H).status_code == 202, "MCP notyfikacja -> 202")
tools = [t["name"] for t in mcp("tools/list")["result"]["tools"]]; check(len(tools) >= 25 and "render_frame" in tools, f"MCP tools/list ({len(tools)} narzędzi)")
tool("open_project", project_id=pid)
tool("add_clip", template="title", params=dict(title="Test FancyEdit"), duration=1.5)
for tid in fe_tpl.TEMPLATES:
    if not fe_tpl.TEMPLATES[tid].get("full"): tool("add_graphic", template=tid, start=0.2, duration=1.2)
check(len(A.jload(pid)["over"]) == sum(1 for t in fe_tpl.TEMPLATES.values() if not t.get("full")), "add_graphic dla każdego szablonu")
st, _ = tool("get_status"); check(st["active_project"] == pid, "get_status widzi projekt")
_, raw = tool("render_frame", time=0.9); check(raw["content"][0]["type"] == "image" and len(raw["content"][0]["data"]) > 1000, "render_frame zwraca obraz")
bad = mcp("tools/call", dict(name="add_graphic", arguments=dict(template="nie_ma", start=0)))["result"]; check(bad.get("isError"), "błąd narzędzia -> isError")

# --- konflikt: okno z nieaktualnym rev nie nadpisuje zmian Claude
r = c.post(f"/api/project/{pid}", json=P, headers=H).get_json(); check(r.get("conflict") and r["project"]["over"], "konflikt wykryty i zwrócony projekt Claude")
rv = c.get(f"/api/rev/{pid}", headers=H).get_json(); check(rv["origin"] == "claude", "/api/rev zgłasza zmianę Claude")

# --- szablony i przejscia bezposrednio
ctx = dict(W=540, H=960, brand=R.load_brand(), logos={}, media={})
for tid, T in fe_tpl.TEMPLATES.items():
    for f in (.1, .5, .95):
        img = np.zeros((960, 540, 3), np.uint8); fe_tpl.draw(tid, img, T["dur"]*f, T["dur"], {}, ctx)
check(True, f"wszystkie szablony ({len(fe_tpl.TEMPLATES)}) rysują się")
a, b = np.zeros((96, 54, 3), np.uint8), np.full((96, 54, 3), 255, np.uint8)
for k, _ in fe_core.TRANSITIONS:
    for p in (0, .3, .7, 1): assert fe_core.transition(k, a, b, p).shape == a.shape
check(True, "wszystkie przejścia")

# --- z ffmpeg: import, napisy z tlem, Ken Burns, eksport
if shutil.which("ffmpeg"):
    src = os.path.join(TMP, "clip.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30", "-f", "lavfi", "-i", "sine=frequency=440", "-t", "2", "-pix_fmt", "yuv420p", "-shortest", src], check=True)
    j, _ = tool("import_media", path=src); res, _ = tool("get_job", job_id=j["job_id"], wait_seconds=55); check(res["state"] == "done", "import_media przez MCP")
    mid = j["media_id"]; words = [dict(w=w, s=.2+i*.4, e=.5+i*.4, key=i == 1, cut=False) for i, w in enumerate(["To", "jest", "test", "napisów"])]
    tool("set_field", path=f"media.{mid}.words", value=words); tool("set_captions", captions=dict(box=True))
    tr, _ = tool("get_transcript"); check("tl=" in tr["text"], "get_transcript z czasem osi")
    tool("update_clip", clip=1, kenburns=.15)
    _, raw = tool("render_frame", time=2.2); check(raw["content"][0]["type"] == "image", "klatka wideo + napisy z tłem")
    tool("split_clip", time=2.6); check(len(A.jload(pid)["seq"]) == 3, "split_clip")
    tool("update_clip", clip=1, grade=dict(lift=.1, gamma=1.2, gain=1.1, hue=20, lc="#3060ff", la=.5, sh=.3), transform=dict(s=1.2, r=5, fh=True), fade_in=.3, fade_out=.3, stabilize=.5)
    tool("set_audio", settings=dict(eq="clear")); tool("add_marker", time=1.0, label="b-roll")
    ov = next(o for o in A.jload(pid)["over"] if o["kind"] == "graphic")
    tool("update_overlay", overlay_id=ov["id"], keyframes=[dict(t=0, x=-.2, s=.8), dict(t=1, x=.2, s=1.2, op=.5)])
    _, raw = tool("render_frame", time=0.7); check(raw["content"][0]["type"] == "image", "klatka z klatkami kluczowymi grafiki")
    _, raw = tool("scopes", time=2.2); check(raw["content"][0]["mimeType"] == "image/png", "skopy (histogram + waveform)")
    _, raw = tool("render_frame", time=2.2); check(raw["content"][0]["type"] == "image", "klatka: korekta per klip, transformacja, stabilizacja")
    out = os.path.join(TMP, "out.mp4"); R.render(A.jload(pid), A.pdir(pid), out, "reels720")
    check(os.path.getsize(out) > 10000 and R.ffprobe(out)["audio"], "eksport MP4 z dźwiękiem")
    for pr, ext in (("prores", ".mov"), ("mp3", ".mp3"), ("custom", ".mp4")):
        P2 = A.jload(pid); P2.setdefault("export", {})["custom"] = dict(w=480, h=854, fps=25, crf=24, codec="h265")
        o2 = os.path.join(TMP, "out_"+pr+ext); R.render(P2, A.pdir(pid), o2, pr, rng=[0, 1.5]); check(os.path.getsize(o2) > 1000, f"eksport {pr}")
    # --- 3.1: klatki kluczowe wszystkiego, J/L, obwiednie glosnosci, seek, render rownolegly, twarz
    import fe_face, numpy as np
    tool("set_keyframes", target="clip", clip=1, param="tf.s", points=[[0, 1], [1, 1.3]])
    tool("set_keyframes", target="clip", clip=1, param="grade.b", points=[[0, -.2], [1, .2]])
    tool("set_keyframes", target="clip", clip=2, param="vol", points=[[0, 0], [.5, 1]])
    tool("update_clip", clip=2, audio_lead=.3); tool("update_clip", clip=1, audio_tail=.2)
    Pk = A.jload(pid); check(Pk["seq"][1]["anim"]["tf.s"][1] == [1.0, 1.3] and Pk["seq"][2]["lead"] == .3, "set_keyframes + ciecia J/L zapisane")
    Rr = R.Renderer(Pk, A.pdir(pid), 270, 480, 24, seq=False); f1, f2 = Rr.frame(2), Rr.frame(20); check(f1.shape == (480, 270, 3) and np.abs(f1.astype(int)-f2).mean() > 1, "klatki kluczowe klipu zmieniają obraz")
    seqR = R.Renderer(Pk, A.pdir(pid), 270, 480, 24); seqR.seek(30); fa = seqR.frame(30); fb = R.Renderer(Pk, A.pdir(pid), 270, 480, 24, seq=False).frame(30)
    check(np.abs(fa.astype(int)-fb).mean() < 12, "seek = ta sama klatka co dostęp losowy")
    long = os.path.join(TMP, "long.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30", "-f", "lavfi", "-i", "sine=frequency=330", "-t", "11", "-pix_fmt", "yuv420p", "-shortest", long], check=True)
    j, _ = tool("import_media", path=long); tool("get_job", job_id=j["job_id"], wait_seconds=55)
    Pl = A.jload(pid); Pl["seq"] = [c for c in Pl["seq"] if c.get("media") == j["media_id"]] or Pl["seq"]; Pl["over"] = []; Pl.setdefault("export", {})["accel"] = "cpu"
    pw = lambda n: R.plan_workers(Pl, n, False, A.pdir(pid)); check(pw(449) == 1 and pw(450) == (2 if (os.cpu_count() or 2) >= 4 else 1), "plan_workers (podział od 15 s)")
    o3 = os.path.join(TMP, "par.mp4"); tl = R.build(Pl, 30); enc, _ = R.encoder_args("h264", 26, False, "cpu")
    R.render_parallel(Pl, A.pdir(pid), 270, 480, 30, False, 0, tl["total"], o3, enc, 2, lambda *a: None, None)
    pr = R.ffprobe(o3); check(abs(pr["dur"]-tl["total"]/30) < .3, f"render równoległy (2 procesy, {pr['dur']:.1f} s)")
    out4 = os.path.join(TMP, "jl.mp4"); R.render(A.jload(pid), A.pdir(pid), out4, "reels720", rng=[0, 3]); check(R.ffprobe(out4)["audio"], "eksport z J/L i obwiednią głośności")
    check(fe_face.smooth_path([None, .3, .3, None, .8, .8, .8, .8], 5)[0] is not None, "wygładzanie ścieżki twarzy")
    check(not fe_face._detector().empty(), "detektor twarzy dostępny (OpenCV 4.x)")
    try: fe_face.analyze(src, A.pdir(pid), mid, A.jload(pid)["media"][mid]); face = "znaleziono"
    except RuntimeError as e: face = str(e)
    check(face.startswith("Nie znaleziono twarzy") or face == "znaleziono", "analiza twarzy działa (testsrc: brak twarzy)")
    json.dump(dict(fps=5, xs=[.2]*40, ys=[.5]*40), open(fe_face.fpath(A.pdir(pid), mid), "w"))
    tool("update_clip", clip=1, reframe=dict(mode="face")); _, raw = tool("render_frame", time=.5); check(raw["content"][0]["type"] == "image", "reframe po twarzy")
    # podglad na zywo: arkusz klatek grafiki z alfa
    Pg = A.jload(pid); gov = next(o for o in Pg["over"] if o["kind"] == "graphic") if any(o["kind"] == "graphic" for o in Pg["over"]) else None
    if gov is None: tool("add_graphic", template="popup", start=.2); Pg = A.jload(pid); gov = next(o for o in Pg["over"] if o["kind"] == "graphic")
    data, meta = R.gfx_sheet(Pg, A.pdir(pid), gov["id"], None, 270); im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    check(im is not None and im.shape[2] == 4 and meta["n"] >= 1 and im[..., 3].min() < 10 and im[..., 3].max() > 200, f"arkusz grafiki z alfą ({meta['n']} klatek)")
    r = A.app.test_client().post("/api/sheet/"+pid, json=dict(project=Pg, ov=gov["id"], w=270), headers={"Host": "127.0.0.1"}); check(r.status_code == 200 and r.headers.get("X-n"), "/api/sheet")
    # rytm: syntetyczny klik 120 BPM
    beat = os.path.join(TMP, "beat.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='0.9*sin(2*PI*60*t)*exp(-30*mod(t,0.5))':s=44100:d=12", beat], check=True)
    bres = R.beats(beat); check(abs(bres["bpm"]-120) < 4 and len(bres["beats"]) > 15, f"wykrywanie beatu ({bres['bpm']} BPM)")
    jb, _ = tool("import_media", path=beat); tool("get_job", job_id=jb["job_id"], wait_seconds=55); tool("add_music", media_id=jb["media_id"])
    br, _ = tool("beat_sync", snap=True, markers=True); check(br["bpm"] > 0 and any(m.get("label") == "beat" for m in A.jload(pid).get("markers", [])), "beat_sync (markery + cięcia)")
    tool("set_keyframes", target="music", music_index=0, param="vol", points=[[0, 0], [2, .3]])
    out5 = os.path.join(TMP, "mus.mp4"); R.render(A.jload(pid), A.pdir(pid), out5, "reels720", rng=[0, 2.5]); check(R.ffprobe(out5)["audio"], "obwiednia głośności muzyki w eksporcie")
    print("   GPU:", R.hw_encoders() or "brak (CPU)")
else: print("(brak ffmpeg - pomijam import i eksport)")

print(f"\nWszystko OK ({ok} sprawdzeń).")
shutil.rmtree(TMP, ignore_errors=True)
