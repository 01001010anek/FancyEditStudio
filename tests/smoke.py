"""Test dymny FancyEdit Studio: API, serwer MCP, szablony, przejscia, (z ffmpeg) import, napisy i eksport.
Uruchom:  python tests/smoke.py      (uzywa tymczasowego katalogu domowego, nie rusza Twoich projektow)"""
import os, sys, json, tempfile, shutil, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="fe_smoke_"); os.environ["USERPROFILE"] = os.environ["HOME"] = TMP
import numpy as np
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
info = c.get("/api/info", headers=H).get_json(); check(info["version"] == "3.0" and info["mcp_url"].endswith("/mcp"), "info + adres MCP")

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
else: print("(brak ffmpeg - pomijam import i eksport)")

print(f"\nWszystko OK ({ok} sprawdzeń).")
shutil.rmtree(TMP, ignore_errors=True)
