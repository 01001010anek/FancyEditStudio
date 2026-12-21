"""Opcjonalny asystent: uruchamia Claude Code (CLI `claude`) w trybie headless z serwerem MCP FancyEdit.

Nic nie jest wymagane do pracy edytora. Gdy `claude` jest zainstalowany i zalogowany, zakladka "Claude"
wysyla polecenie (np. "wytnij yyy i dodaj CTA na koncu"), a Claude Code wykonuje je narzedziami z fe_mcp.py.
Rozmowa (session_id) jest pamietana per projekt w pliku claude_chat.json."""
import os, sys, json, shutil, subprocess, threading, time

NOWIN = 0x08000000 if os.name == "nt" else 0
USER = os.path.join(os.path.expanduser("~"), "FancyEditStudio")
WORK = os.path.join(USER, "claude"); os.makedirs(WORK, exist_ok=True)
CHAT_LOCK = threading.Lock()
MEMO = """# FancyEdit Studio - asystent montazu

Jestes asystentem montazysty w aplikacji FancyEdit Studio (edytor pionowych filmow: Reels, TikTok, Shorts).
Uzytkownik pisze do Ciebie z panelu w aplikacji i widzi kazda zmiane na zywo w oknie edytora.

- Pracuj wylacznie narzedziami serwera MCP `fancyedit` (mcp__fancyedit__*). Nie edytuj plikow projektu bezposrednio.
- Zacznij od `get_status` i `get_project`; przed zmianami w napisach przeczytaj `get_transcript`.
- Grafiki ustawiaj w czasie osi (tl z transkryptu). Po wiekszych zmianach sprawdz `render_frame`.
- Dlugie zadania (transkrypcja, maska, import, eksport) zwracaja job_id: czekaj przez `get_job` z wait_seconds.
- Nie eksportuj i nie usuwaj klipow bez wyraznej prosby.
- Odpowiadaj po polsku, krotko: co zmieniles i co uzytkownik moze jeszcze zrobic. Kazda zmiane mozna cofnac Ctrl+Z.
"""

def find_cli():
    p = shutil.which("claude")
    if p: return p
    home = os.path.expanduser("~")
    for c in (os.path.join(home, ".local", "bin", "claude.exe"), os.path.join(home, ".local", "bin", "claude"), os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd"),
              os.path.join(home, ".claude", "local", "claude"), "/usr/local/bin/claude", "/opt/homebrew/bin/claude"):
        if c and os.path.isfile(c): return c
    return None

_VER = {}
def status(mcp_url):
    exe = find_cli(); ver = ""
    if exe:
        if exe not in _VER:
            try: _VER[exe] = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout.strip()[:60]
            except Exception: _VER[exe] = ""
        ver = _VER[exe]
    return dict(cli=bool(exe), path=exe or "", version=ver, mcp_url=mcp_url, add_cmd=f"claude mcp add --transport http fancyedit {mcp_url}")

def _chat_path(pdir): return os.path.join(pdir, "claude_chat.json")
def chat(pdir):
    try:
        with open(_chat_path(pdir), encoding="utf-8") as f: return json.load(f)
    except Exception: return dict(session="", log=[], running=False)
def _write(pdir, c):
    with CHAT_LOCK:
        tmp = _chat_path(pdir)+".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(c, f, ensure_ascii=False)
        os.replace(tmp, _chat_path(pdir))
def reset(pdir): _write(pdir, dict(session="", log=[], running=False))

def _kill(p):
    try:
        if os.name == "nt": subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=NOWIN)
        else: p.kill()
    except Exception: pass

def _short(inp):
    try: s = json.dumps(inp, ensure_ascii=False)
    except Exception: s = str(inp)
    return s if len(s) < 160 else s[:157]+"…"

def run(pdir, pid, text, mcp_url, model, cb, cancel):
    exe = find_cli()
    if not exe: raise RuntimeError("Nie znaleziono Claude Code (polecenie `claude`). Zainstaluj go i zaloguj sie: https://claude.com/claude-code")
    with open(os.path.join(WORK, "CLAUDE.md"), "w", encoding="utf-8") as f: f.write(MEMO)
    cfg = os.path.join(WORK, "mcp.json")
    with open(cfg, "w", encoding="utf-8") as f: json.dump({"mcpServers": {"fancyedit": {"type": "http", "url": mcp_url}}}, f)
    c = chat(pdir); c["log"].append(dict(role="user", text=text, t=time.time())); c["running"] = True; _write(pdir, c)
    prompt = f"[Projekt otwarty w oknie: {pid}]\n\n{text}"
    cmd = [exe, "-p", "--output-format", "stream-json", "--verbose", "--mcp-config", cfg, "--strict-mcp-config", "--allowedTools", "mcp__fancyedit"]
    if c.get("session"): cmd += ["--resume", c["session"]]
    if model: cmd += ["--model", model]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}   # pozwala uruchomic CLI takze z sesji Claude Code
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=WORK, env=env, creationflags=NOWIN)
    err = []; threading.Thread(target=lambda: err.append(p.stderr.read().decode("utf-8", "ignore")), daemon=True).start()
    p.stdin.write(prompt.encode("utf-8")); p.stdin.close()
    done = threading.Event()
    def watch():
        while not done.wait(.5):
            if cancel(): _kill(p); return
    threading.Thread(target=watch, daemon=True).start()
    steps, final, ok = 0, None, False
    try:
        for raw in p.stdout:
            line = raw.decode("utf-8", "ignore").strip()
            if not line.startswith("{"): continue
            try: ev = json.loads(line)
            except ValueError: continue
            typ = ev.get("type"); add = []
            if typ == "system" and ev.get("session_id"): c["session"] = ev["session_id"]
            elif typ == "assistant":
                for b in (ev.get("message") or {}).get("content") or []:
                    if b.get("type") == "text" and b.get("text", "").strip(): add.append(dict(role="assistant", text=b["text"].strip()))
                    elif b.get("type") == "tool_use" and b.get("name") != "ToolSearch":
                        steps += 1; nm = b.get("name", "").replace("mcp__fancyedit__", ""); add.append(dict(role="tool", text=f"{nm} {_short(b.get('input'))}")); cb(min(.95, .05+steps*.04), "Claude: "+nm)
            elif typ == "user":
                for b in (ev.get("message") or {}).get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                        cc = b.get("content"); t = cc if isinstance(cc, str) else " ".join(x.get("text", "") for x in cc or [] if isinstance(x, dict))
                        add.append(dict(role="error", text="Narzędzie: "+t[:300]))
            elif typ == "result":
                final = ev; ok = not ev.get("is_error"); c["session"] = ev.get("session_id") or c.get("session", "")
                if ev.get("is_error"):
                    t = str(ev.get("result") or ev.get("subtype") or "błąd")[:600]
                    if "login" in t.lower(): t += "\nZaloguj się: otwórz terminal, wpisz `claude` i wykonaj /login, potem spróbuj ponownie."
                    add.append(dict(role="error", text=t))
            if add:
                for x in add: x["t"] = time.time()
                c["log"].extend(add); _write(pdir, c)
        p.wait()
    finally:
        done.set(); c["running"] = False
        if cancel(): c["log"].append(dict(role="error", text="Przerwano.", t=time.time()))
        elif final is None:
            msg = (err[0] if err else "").strip()[-600:] or f"Claude Code zakończył się kodem {p.returncode}."
            if "resume" in " ".join(cmd) and ("No conversation" in msg or "session" in msg.lower()): c["session"] = ""; msg += " (Rozmowa wygasła - zacznij nową.)"
            c["log"].append(dict(role="error", text=msg, t=time.time()))
        _write(pdir, c)
    if cancel(): raise RuntimeError("anulowano")
    if not ok: raise RuntimeError("Claude Code zgłosił błąd - szczegóły w zakładce Claude.")
    cost = final.get("total_cost_usd")
    return dict(text=final.get("result", ""), steps=steps, cost=cost)
