"""Serwer MCP (Streamable HTTP, /mcp) dla Claude Code. Opisy narzędzi są w static/tools.json, a wykonuje je otwarte okno edytora (static/js/tools.js)."""
import json, time
from flask import request, jsonify, Response

PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
def register(app, ui_call, version, tools_path):
    with open(tools_path, encoding="utf-8") as f: T = json.load(f)
    names = {t["name"] for t in T["tools"]}
    def err(s): return dict(content=[dict(type="text", text=s)], isError=True)
    def call(name, args):
        if name not in names: return err(f"Nieznane narzędzie: {name}")
        need = next(t for t in T["tools"] if t["name"] == name)["inputSchema"].get("required", []); miss = [k for k in need if (args or {}).get(k) is None]
        if miss: return err("Brakuje pól: "+", ".join(miss))
        try: r = ui_call(name, args or {})
        except RuntimeError as e: return err(str(e))
        if r.get("error"): return err(r["error"])
        out = [dict(type="image", data=r["image"], mimeType="image/jpeg")] if r.get("image") else []
        return dict(content=out+[dict(type="text", text=r["text"] if isinstance(r.get("text"), str) else json.dumps(r.get("data"), ensure_ascii=False))])
    def handle(m):
        if not isinstance(m, dict): return dict(jsonrpc="2.0", id=None, error=dict(code=-32600, message="Invalid Request"))
        i, k, p = m.get("id"), m.get("method"), m.get("params") or {}
        if i is None: return None
        if k == "initialize": v = p.get("protocolVersion"); r = dict(protocolVersion=v if v in PROTOCOLS else PROTOCOLS[0], capabilities=dict(tools={}), serverInfo=dict(name="fancyedit", title="FancyEdit Studio", version=version), instructions=T["instructions"])
        elif k == "ping": r = {}
        elif k == "tools/list": r = dict(tools=T["tools"])
        elif k == "tools/call": r = call(p.get("name"), p.get("arguments"))
        else: return dict(jsonrpc="2.0", id=i, error=dict(code=-32601, message=f"Method not found: {k}"))
        return dict(jsonrpc="2.0", id=i, result=r)
    @app.route("/mcp", methods=["GET", "POST", "DELETE"])
    def mcp():
        if request.method != "POST": return Response(status=405, headers={"Allow": "POST"})
        b = request.get_json(force=True, silent=True)
        if b is None: return jsonify(jsonrpc="2.0", id=None, error=dict(code=-32700, message="Parse error")), 400
        out = [r for r in map(handle, b) if r] if isinstance(b, list) else handle(b)
        return jsonify(out) if out else Response(status=202)
