# FancyEdit Studio: notatki dla Claude Code

Desktopowy edytor wideo (Flask na 127.0.0.1 + okno pywebview), budowany do `.exe` przez PyInstaller w GitHub Actions (`.github/workflows/build.yml`).

## Architektura
- `app.py`: trasy HTTP, kolejka zadań (`submit`/`run_job`), zapis projektu `jsave(pid, P, origin)` (atomowy, zwiększa `rev`, robi kopie w `backups/`). Zmiany z wątków zadań zapisuj przez `modify()`.
- Projekt to jeden plik `project.json` w `%USERPROFILE%\FancyEditStudio\projects\<pid>\`. Pola: `seq` (klipy), `over` (nakładki), `media`, `cap`, `key`, `look`, `audio`, `mask`, `music`, `rev`.
- `fe_render.build()` zamienia projekt na plan osi czasu; `Renderer.frame(n)` składa klatkę; `render()` przesyła klatki do ffmpeg.
- `fe_tpl.TEMPLATES`: szablon = funkcja `fn(img, t, dur, p, c)` + lista `params` (UI i MCP budują się z niej automatycznie).
- `fe_mcp.py`: narzędzia MCP rejestrowane dekoratorem `@tool`; zmiany przez `with edit(a) as (pid, P):`, który zapisuje z `origin="claude"`. Błędy dla modelu zgłaszaj przez `ToolError`.
- `fe_claude.py`: zakładka Claude uruchamia `claude -p --output-format stream-json` z `--strict-mcp-config`.
- Frontend (`static/app.js`, `static/app2.js`): globalny stan `S`, `touch()` zapisuje i odświeża plan. Zmiany z zewnątrz wczytuje `syncExternal()`/`applyExternal()` (z `snap()`, więc działa Ctrl+Z).

## Konwencje
- Interfejs i komunikaty po polsku. Kod jest zwarty (wiele instrukcji w linii); trzymaj się istniejącego stylu.
- Nowa funkcja edytora = pole w projekcie + obsługa w `fe_render`/`fe_core` + kontrolka w `app2.js` + (jeśli ma sens) narzędzie w `fe_mcp.py`.
- Nie dodawaj ciężkich zależności bez potrzeby. Modele ML ładuj leniwie (import w funkcji).

## Testy
`python tests/smoke.py` (wymaga flask, numpy, opencv, pillow, requests; z ffmpeg w PATH testuje też import i eksport). Używa tymczasowego katalogu domowego.
