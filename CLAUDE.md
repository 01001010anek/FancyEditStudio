# FancyEdit Studio: notatki dla Claude Code

Desktopowy edytor wideo 4.x: Flask na 127.0.0.1 + okno pywebview (WebView2), budowany do `.exe` przez PyInstaller w GitHub Actions (`.github/workflows/build.yml`).

## Architektura
- **Jeden silnik obrazu, w oknie** (`static/js`): ten sam kod rysuje podgląd i eksport. Python nie składa klatek.
- `app.py`: trasy HTTP, zadania (`/api/jobs`), SSE (`/api/events`), zapis projektu z kontrolą `rev` (409 przy konflikcie), kopie, start okna. `fe_media.py`: ffmpeg (przygotowanie plików, PCM, miniatury, cisza, rytm, `Export`). `fe_speech.py`: Whisper. `fe_v3.py`: import projektów z wersji 3. `fe_claude.py`: `claude -p` dla zakładki Claude. `fe_mcp.py`: `/mcp`.
- Projekt: `%USERPROFILE%\FancyEditStudio\projects4\<pid>\project.json`: `tracks`, `clips`, `media`, `captions`, `audio`, `canvas`, `fps`, `rev`. Główna ścieżka to `v1` (`M.MAIN`): klipy bez dziur, `pack()` zsuwa resztę i nakładki.
- `model.js`: czyste funkcje na projekcie (cięcia, zsuwanie, słowa, klatki kluczowe, kadr). Bez DOM, testowane w node.
- `store.js`: stan `S`, `commit(P => ...)` = zmiana z cofaniem i zapisem, `live()`/`endLive()` = przeciąganie, `patch()` = zmiana bez cofania. Zdarzenia przez `on`/`emit`.
- `engine.js` składa klatkę: `prepare(P, t)` ładuje klatki dokładnie, `tick` w odtwarzaniu, `render` rysuje. `gl.js`: shadery (przejścia `TRANS`, efekty `FX`). `media.js`: dekodowanie (mediabunny + WebCodecs). `vision.js`: osoba i twarz (MediaPipe). `gfx.js`: szablony `TEMPLATES`, style napisów `CAPS`, animacje tekstu `TANIM` (canvas 2D). `audio.js`: miks i zegar odtwarzania.
- UI: `app.js` (ekran startowy, powłoka, skróty), `panels.js` (lewy panel), `stage.js` (podgląd), `inspector.js` (prawy panel), `timeline.js` (oś na canvas), `dialogs.js`, `export.js`, `actions.js` (operacje wspólne dla UI i Claude), `ui.js` (kontrolki; `data-t` to identyfikatory dla testów).
- Narzędzia Claude: opisy w `static/tools.json`, wykonanie w `static/js/tools.js`. Serwer przekazuje wywołanie do otwartego okna przez SSE; dodaj w obu miejscach.

## Konwencje
- Interfejs i komunikaty po polsku, krótko, bez wykrzykników. Kod zwarty (wiele instrukcji w linii); trzymaj się istniejącego stylu.
- Nowa funkcja = pole klipu + obsługa w `engine.js`/`audio.js` + kontrolka w `inspector.js` + (jeśli ma sens) narzędzie.
- Nic nie ładuj z sieci: biblioteki i czcionki są w `static/vendor` i `static/fonts`. Bez kroku budowania JS.
- Każda zmiana użytkownika idzie przez `commit`, żeby działało Ctrl+Z.

## Testy
`node --test tests/model.test.mjs`, `python tests/server.py`, `node tests/e2e.mjs` (części równolegle; jedna: `E2E_DIR=<katalog> node tests/e2e.mjs montaz`), na Windows także `node tests/window.mjs <exe>`. Wymagają ffmpeg w PATH; e2e także Playwrighta. Używają tymczasowych katalogów domowych.
