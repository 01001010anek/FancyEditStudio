# FancyEdit Studio: notatki dla Claude Code

Desktopowy edytor wideo (Flask na 127.0.0.1 + okno pywebview), budowany do `.exe` przez PyInstaller w GitHub Actions (`.github/workflows/build.yml`).

## Architektura
- `app.py`: trasy HTTP, kolejka zadań (`submit`/`run_job`), zapis projektu `jsave(pid, P, origin)` (atomowy, zwiększa `rev`, robi kopie w `backups/`). Zmiany z wątków zadań zapisuj przez `modify()`.
- Projekt to jeden plik `project.json` w `%USERPROFILE%\FancyEditStudio\projects\<pid>\`. Pola: `seq` (klipy), `over` (nakładki), `media`, `cap`, `key`, `look`, `audio`, `mask`, `music`, `rev`.
- `fe_render.build()` zamienia projekt na plan osi czasu; `Renderer.frame(n)` składa klatkę; `render()` przesyła klatki do ffmpeg.
- Eksport od ok. 15 s dzieli się na fragmenty (`plan_workers`, `render_parallel`); każdy renderuje osobny proces `fe_worker.py` (w `.exe`: `--render-chunk`). `Renderer.seek(n)` ustawia start fragmentu.
- Klatki kluczowe: `obj["anim"]["tf.x"] = [[t, v], ...]`, liczone w `fe_core.animated()` i tak samo w `animObj()` w `app3.js`; zmieniaj oba miejsca razem.
- `fe_face.py`: ścieżka twarzy do auto-reframe (kaskada Haar). Wymaga OpenCV 4.x, bo wersja 5 usunęła `CascadeClassifier`.
- `fe_tpl.TEMPLATES`: szablon = funkcja `fn(img, t, dur, p, c)` + lista `params` (UI i MCP budują się z niej automatycznie).
- `fe_mcp.py`: narzędzia MCP rejestrowane dekoratorem `@tool`; zmiany przez `with edit(a) as (pid, P):`, który zapisuje z `origin="claude"`. Błędy dla modelu zgłaszaj przez `ToolError`.
- `fe_claude.py`: zakładka Claude uruchamia `claude -p --output-format stream-json` z `--strict-mcp-config`.
- Frontend (`static/app.js`, `static/app2.js`, `static/app3.js`; ten ostatni nadpisuje część funkcji z dwóch pierwszych: podgląd na żywo, oś czasu, panele): globalny stan `S`, `touch()` zapisuje i odświeża plan. Zmiany z zewnątrz wczytuje `syncExternal()`/`applyExternal()` (z `snap()`, więc działa Ctrl+Z).

## Konwencje
- Interfejs i komunikaty po polsku. Kod jest zwarty (wiele instrukcji w linii); trzymaj się istniejącego stylu.
- Nowa funkcja edytora = pole w projekcie + obsługa w `fe_render`/`fe_core` + kontrolka w `app3.js`/`app2.js` + (jeśli ma sens) narzędzie w `fe_mcp.py`.
- Nie dodawaj ciężkich zależności bez potrzeby. Modele ML ładuj leniwie (import w funkcji).

## Testy
`python tests/smoke.py` (wymaga flask, numpy, opencv, pillow, requests; z ffmpeg w PATH testuje też import i eksport). Używa tymczasowego katalogu domowego.
