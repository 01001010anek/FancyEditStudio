"""Test serwera bez okna: zapis projektu, konflikty, kopie, ochrona przed obcymi stronami, MCP bez okna. python tests/server.py"""
import os, sys, json, tempfile
sys.stdout.reconfigure(encoding="utf-8"); os.environ["FANCYEDIT_HOME"] = tempfile.mkdtemp(); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as A
c = A.app.test_client(); H = {"Host": "127.0.0.1:8765"}; bad = n = 0
def ok(name, v, info=""):
    global bad, n; n += 1; bad += not v; print("ok  " if v else "BŁĄD", name, info)
def r(m, u, **k): k.setdefault("headers", H); return getattr(c, m)(u, **k)
def rpc(method, params=None): return r("post", "/mcp", json=dict(jsonrpc="2.0", id=1, method=method, params=params or {})).get_json()["result"]
ok("strona startowa", r("get", "/").status_code == 200)
for f, t in (("js/app.js", "javascript"), ("vendor/vision_bundle.mjs", "javascript"), ("app.css", "text/css"), ("vendor/wasm/vision_wasm_internal.wasm", "application/wasm")): x = r("get", "/static/"+f); ok("typ pliku "+f, t in x.content_type, x.content_type); x.close()
ok("obcy Host odrzucony", c.get("/api/state", headers={"Host": "zla.example"}).status_code == 403); ok("obcy Origin odrzucony", c.post("/api/projects", json={}, headers={**H, "Origin": "https://zla.example"}).status_code == 403)
p = r("post", "/api/projects", json=dict(name="Próba żółta")).get_json(); pid = p["id"]; ok("nowy projekt", bool(pid)); g = r("get", f"/api/projects/{pid}").get_json(); ok("odczyt projektu", g["name"] == "Próba żółta", g["name"])
g["name"] = "Druga"; a = r("put", f"/api/projects/{pid}", json=g); ok("zapis", a.status_code == 200, a.get_json()); a = r("put", f"/api/projects/{pid}", json=g); ok("zapis ze starą wersją zgłasza konflikt", a.status_code == 409, a.status_code)
ok("zły identyfikator projektu odrzucony", r("get", "/api/projects/..%2f..%2fetc").status_code in (400, 404)); ok("nieistniejący projekt", r("get", "/api/projects/niema").status_code == 404)
d = r("post", f"/api/projects/{pid}/duplicate").get_json(); ok("duplikat", d.get("id") not in (None, pid)); ok("lista projektów", len(r("get", "/api/projects").get_json()) >= 2); ok("kopie zapasowe", isinstance(r("get", f"/api/projects/{pid}/backups").get_json(), list)); ok("usuwanie", r("delete", f"/api/projects/{pid}").status_code == 200 and r("get", f"/api/projects/{pid}").status_code == 404)
i = rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="t", version="1"))); ok("MCP initialize", bool(i["serverInfo"]) and "get_project" in i["instructions"]); t = rpc("tools/list")["tools"]; ok("MCP tools/list", len(t) == 30, len(t))
e = rpc("tools/call", dict(name="get_project", arguments={})); ok("MCP bez otwartego okna mówi, co zrobić", e.get("isError") and "okn" in e["content"][0]["text"].lower(), e["content"][0]["text"])
import fe_speech as F; W = lambda *a: [dict(w="x", s=s, e=e) for s, e in a]; ok("pominięta mowa między słowami znaleziona", F.gaps(W((0, 2), (5, 6)), [[2, 2.3]], 6) == [[2.2, 5]]); ok("zwykła pauza nie jest pominiętą mową", F.gaps(W((0, 2), (5, 6)), [[2.1, 4.9]], 6) == [])
print(f"\n{n-bad}/{n}"); sys.exit(bool(bad))
