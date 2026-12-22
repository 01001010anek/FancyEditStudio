# FancyEdit Studio 3.1

Lokalny edytor pionowych wideo (Reels, TikTok, Shorts) działający jako osobna aplikacja na Windows. Najmocniejsze strony programu to **wycinanie osoby z tła na całym klipie**, zmiana tła i color grading, **napisy z transkrypcji** ze słowami-kluczami za głową, **szablony motion graphics** edytowane bezpośrednio na klatce, wiele klipów z przejściami, marka (logo, kolory, fonty) i eksport do kilku formatów naraz.

Opcjonalnie podłączysz też **Claude Code**. Montujesz wtedy poleceniami w stylu „wytnij yyy i powtórki, zaznacz słowa-klucze, dodaj CTA na końcu”, a zmiany pojawiają się od razu w oknie edytora.

Edytor działa w całości na Twoim komputerze. Internet jest potrzebny tylko do pobrania modeli i, jeśli tego chcesz, do korzystania z Claude.

![Edytor](docs/editor.png)

## Co nowego w 3.1

- **Podgląd na żywo.** Grafiki, napisy, b-roll, ruch i przybliżona korekta kolorów są widoczne od razu, bez czekania na render. Dokładny obraz z maską i tłem daje tryb **Render**, który liczy się w tle.
- **Wiele ścieżek nakładek** (V2–V6). Wyższa przykrywa niższą, a nakładkę przeciągasz między ścieżkami.
- **Klatki kluczowe parametrów** (przycisk ◆ przy suwaku): transformacja, kolor i głośność klipu, położenie i krycie b-rollu, głośność muzyki.
- **Cięcia J/L**, czyli dźwięk klipu przed obrazem albo pod następnym klipem.
- **Auto-reframe po twarzy**: **Media → Zrób pion 9:16** wykrywa twarz i płynnie prowadzi za nią kadr.
- **Montaż do rytmu**: wykrywanie tempa muzyki, markery co takt i dosuwanie cięć do beatu.
- **Szybszy eksport**: kodowanie na karcie graficznej (NVENC, QSV, AMF) i render równoległy filmów od ok. 15 s.
- **Prostszy układ**: pięć zakładek (wycinanie osoby jest w zakładce Kolor), a Projekty, Modele, Marka i Pomoc w menu **☰**.

## Co nowego w 3.0

- **Claude Code w programie.** Prawy panel ma nową zakładkę **Claude**: piszesz polecenie, a Claude wykonuje je narzędziami edytora (transkrypt, cięcia, napisy, look, grafiki, oś czasu). Przed każdą zmianą widzi projekt i może sprawdzić efekt na renderowanej klatce.
- **Serwer MCP wbudowany w aplikację** (`http://127.0.0.1:8765/mcp`). Dzięki niemu FancyEdit podłączysz też do własnego terminala Claude Code.
- **Synchronizacja na żywo.** Zmiany od Claude (albo z zadań w tle) wczytują się do otwartego okna. Każdą cofniesz `Ctrl+Z`. Nieaktualne okno nie nadpisze już cudzych zmian, bo zapis wykrywa konflikt wersji.
- **Bezpieczny zapis.** Projekt zapisuje się atomowo, więc awaria w trakcie zapisu nie psuje pliku. Co około 1,5 minuty pracy powstaje automatyczna kopia (12 ostatnich), którą przywrócisz w **☰ → Projekty**. Tam też zduplikujesz projekt.
- **Podstawy „jak w DaVinci Resolve”:**
  - kolor: koła barw (lift / gamma / gain z kolorem cieni i świateł), cienie i światła, obrót barw, **skopy** (histogram RGB i waveform), osobna **korekta każdego klipu** z kopiuj/wklej;
  - klip: **transformacja** (pozycja, skala, obrót, odbicie), **pojawianie się z czerni i znikanie** (obraz i dźwięk), **stabilizacja**;
  - grafiki: **klatki kluczowe** ruchu (pozycja, skala, obrót, krycie z płynnym przejściem); b-roll: krycie;
  - oś czasu: **markery** (`M`) i **punkty In/Out** (`I`/`O`) dla zakresu eksportu;
  - dźwięk: **korektor głosu** (klarowny, ciepły, de-esser), muzyka z przycięciem w pliku, długością i własnym wejściem/wyjściem;
  - eksport: **ProRes 422 (.mov)**, **własny format** (rozdzielczość, 24–60 kl./s, jakość, H.264/H.265/ProRes) i **sam dźwięk MP3/WAV**.
- **Napisy z tłem pod aktywnym słowem** (styl „karaoke”, w zakładce Napisy → Wygląd napisów).
- **Ken Burns**, czyli powolny zoom na zdjęciach i klipach wideo (w inspektorze klipu).
- **4 nowe szablony**: Cytat, Lista z odhaczaniem, Odliczanie 3‑2‑1, Porównanie A vs B (razem 21).
- **Ochrona serwera lokalnego.** Zapytania z obcych stron i ataki DNS rebinding są odrzucane (sprawdzanie `Host` i `Origin`).
- **Test dymny w CI.** Przed spakowaniem `.exe` GitHub Actions sprawdza API, serwer MCP, wszystkie szablony i przejścia, import, napisy oraz eksport MP4 z dźwiękiem.

## Co potrafi

| Obszar | Funkcje |
|---|---|
| **Osoba** | Wycięcie osoby na całym klipie jednym kliknięciem (maska zapisana na dysku i używana przez resztę funkcji), silniki U²-Net / IS-Net / Robust Video Matting / GrabCut, krawędź, miękkość, pędzel poprawek |
| **Kolor i look** | Tło: oryginał, rozmycie, kolor, gradient, obraz, wideo; cień, kontur, światło krawędziowe; korekta osobno dla osoby i tła oraz dla każdego klipu; koła barw lift/gamma/gain, cienie/światła, obrót barw, temperatura, winieta, ziarno; skopy (histogram RGB, waveform); LUT `.cube`; presety |
| **Napisy** | Transkrypcja Whisper albo wklejony tekst, edycja słowa (**klik + E**), słowa-klucze za głową (**K**), wycinanie słów (**X**), „yyy/eee”, powtórki, słownik poprawek, strefy bezpieczne, omijanie twarzy, tło pod aktywnym słowem |
| **Grafiki** | 21 szablonów: pop-up, lower third, CTA z logo, statystyki, wykresy, porównanie, tierlista, kroki, lista z odhaczaniem, cytat, odliczanie, plansze, naklejki… Każdy ma skalę, obrót, przezroczystość, animację wejścia i wyjścia oraz font |
| **Edytor klatki** | Przeciągasz, skalujesz i obracasz grafikę na pojedynczej klatce, z liniami pomocniczymi i przyciąganiem |
| **Oś czasu** | Wiele klipów, podział, trim, przejścia (12), nakładki b-roll z kryciem, zoom, Ken Burns, freeze frame, prędkość, reframe, transformacja, fade z czerni/do czerni, stabilizacja, markery, In/Out |
| **Animacja** | Klatki kluczowe grafik (pozycja, skala, obrót, krycie) z płynnym przejściem, animacje wejścia i wyjścia |
| **Dźwięk** | Odszumianie (domyślnie lekkie), korektor głosu, normalizacja −14 LUFS, głośność i fade per klip, muzyka z duckingiem, przycięciem i fade, whoosh/pop przy przejściach i grafikach |
| **Eksport** | Kilka formatów naraz (1080×1920, 720×1280, kwadrat, 4:5, 16:9, H.265, ProRes 422, własny format, MP3, WAV), zakres In/Out, SRT/VTT, okładka PNG. Pliki trafiają do folderu `Wideo\FancyEdit` |
| **Marka** | Paleta kolorów, dowolna liczba logo (SVG z edycją kolorów), własne fonty |
| **Claude Code** | Opcjonalny asystent w programie i serwer MCP z 41 narzędziami |
| **Interfejs** | Motyw ciemny i jasny, przewodnik przy pierwszym uruchomieniu, instrukcja w programie, automatyczne kopie zapasowe |

![Edytor klatki](docs/frame-editor.png)

## Claude Code (opcjonalnie)

Program w pełni działa bez Claude. Integracja włącza się sama, gdy na komputerze jest zainstalowany i zalogowany [Claude Code](https://claude.com/claude-code).

### W programie: zakładka „Claude”

1. Zainstaluj Claude Code, otwórz terminal, wpisz `claude` i zaloguj się (`/login`).
2. Uruchom FancyEdit, otwórz projekt i w prawym panelu wybierz **Claude**.
3. Napisz polecenie albo kliknij gotowe: „Wytnij yyy, powtórki i przejęzyczenia”, „Zaznacz słowa-klucze”, „Popraw błędy transkrypcji”, „Dodaj grafiki do treści”, „Plansza i CTA”.
4. Claude pracuje w tle, a w czacie widać każdy krok (wywołane narzędzia). Zmiany od razu pojawiają się w edytorze i cofniesz je `Ctrl+Z`. Rozmowa jest zapamiętywana dla każdego projektu osobno; przycisk **Nowa** zaczyna ją od początku.

Pod spodem program uruchamia `claude -p` w trybie headless z dostępem **wyłącznie** do narzędzi FancyEdit (`--strict-mcp-config --allowedTools mcp__fancyedit`). Model wybierzesz z listy: domyślny, Opus, Sonnet albo Haiku.

### We własnym terminalu

Gdy FancyEdit jest otwarty, w terminalu wpisz raz:

```bash
claude mcp add --transport http fancyedit http://127.0.0.1:8765/mcp
```

Dokładny adres (port może być inny, jeśli 8765 jest zajęty) pokazuje zakładka Claude → „Podłącz własny terminal”; zapisuje się też w `%USERPROFILE%\FancyEditStudio\port.txt`. Potem w Claude Code możesz napisać np. „otwórz w FancyEdit ostatni projekt, zaimportuj `D:\nagrania\vlog.mp4`, przetranskrybuj i zrób z tego reel”.

### Narzędzia MCP

| Grupa | Narzędzia |
|---|---|
| Stan i projekty | `get_status`, `list_projects`, `open_project`, `create_project`, `get_project`, `get_field`, `set_field` |
| Media i zadania | `import_media`, `models`, `download_model`, `transcribe`, `compute_mask`, `get_job`, `list_jobs` |
| Transkrypt | `get_transcript` (z czasem na osi), `edit_words`, `cut_range`, `mark_fillers` |
| Wygląd | `set_captions`, `set_look`, `set_audio`, `add_music`, `get_brand` |
| Grafiki | `list_templates`, `add_graphic`, `update_overlay`, `remove_overlay`, `add_broll` |
| Oś czasu | `add_clip`, `update_clip` (także korekta klipu, transformacja, fade, stabilizacja), `remove_clip`, `move_clip`, `split_clip`, `add_marker`, `set_keyframes`, `auto_reframe`, `beat_sync` |
| Podgląd i eksport | `render_frame` (zwraca obraz klatki), `scopes` (histogram i waveform), `export_video`, `export_subtitles` |

### Prywatność i koszty

Bez Claude nic nie opuszcza komputera. Z Claude do Anthropic trafia to, co Claude odczyta narzędziami: tekst transkryptu, ustawienia projektu i klatki z `render_frame`. Pliki wideo nie są wysyłane. Zużycie liczy się w Twoim planie Claude albo na koncie API. Krótkie polecenia na modelu Haiku kosztują ułamki centa.

## Pobierz (.exe dla Windows)

Program buduje się automatycznie w **GitHub Actions**:

1. Otwórz zakładkę **Actions** tego repozytorium i wybierz najnowszy zielony przebieg **build-exe**.
2. Na dole strony, w sekcji **Artifacts**, pobierz `FancyEditStudio-win`.
3. Rozpakuj ZIP i uruchom `FancyEditStudio\FancyEditStudio.exe`. ffmpeg jest dołączony.
4. Nie ma przebiegu? Kliknij **Run workflow** w zakładce Actions. Przy tagu `v*` (np. `v3.1`) plik trafia też do **Releases**.

Wymagania: Windows 10/11 i Microsoft Edge WebView2 (jest w systemie; bez niego aplikacja otworzy się w przeglądarce). Claude Code jest opcjonalny.

## Szybki start

1. **☰ → Modele**: pobierz Whisper „small” (transkrypcja) i Robust Video Matting albo U²-Net (wycinanie osoby). Pobieranie ma pasek postępu, pauzę i wznawianie.
2. **Importuj** nagranie.
3. **Kolor**: wybierz preset albo ustaw własne tło i kolory.
4. **Kolor → Wycinanie osoby → Wytnij osobę na całym klipie**, jeśli zmieniasz tło albo chcesz napisy za głową (liczy się raz).
5. **Napisy → Transkrybuj**; kliknij słowo i naciśnij **E**, żeby je poprawić, a **K** robi z niego słowo-klucz.
6. **Grafiki**: dodaj pop-up albo CTA, zaznacz go na osi i ustaw na podglądzie.
7. Opcjonalnie: **Claude** → „Wytnij yyy, powtórki i przejęzyczenia”.
8. Sprawdź całość w trybie **Render**, potem **Eksport**.

Pełna instrukcja i przewodnik są w programie: **☰ → Pomoc i instrukcja**.

## Skróty

`Spacja` odtwarzanie · `M` marker · `I` / `O` początek/koniec zakresu eksportu · `S` podziel klip · `D` duplikuj · `Del` usuń · `K` słowo-klucz · `X` wytnij słowo · `E` edytuj słowo · `Ctrl+Z` / `Ctrl+Shift+Z` cofnij/ponów (także zmiany od Claude) · `←` `→` klatka (Shift = 1 s) · `↑` `↓` poprzednie/następne cięcie · `Alt+strzałki` przesuwanie grafiki · `Ctrl+kółko` zoom osi · `Ctrl+Enter` wysyła polecenie do Claude

## Modele

| Model | Rozmiar | Do czego |
|---|---|---|
| Whisper tiny / base / small / medium | 75 MB – 1,5 GB | transkrypcja (dla polskiego zalecany *small*) |
| U²-Net (człowiek) | ok. 176 MB | dokładna maska, wolniejsza |
| IS-Net | ok. 170 MB | dokładna maska, cięższy model |
| Robust Video Matting | ok. 15 MB | szybka maska stabilna w czasie |

Modele trafiają do `%USERPROFILE%\FancyEditStudio\models`. Mają własne licencje (według autorów: U²-Net i IS-Net Apache-2.0, Whisper MIT, RVM GPL-3.0), więc sprawdź je przed użyciem komercyjnym.

## Uruchomienie z kodu

Python 3.10–3.12 i ffmpeg w PATH (obsługiwane ffmpeg 6, 7 i 8):

```bash
git clone <adres-repozytorium>
cd FancyEditStudio
./run.sh        # Windows: run.bat
```

Skrypt tworzy `.venv`, instaluje `requirements.txt` i otwiera okno (pywebview) albo kartę przeglądarki.

Test dymny (używa tymczasowego katalogu domowego, więc nie rusza Twoich projektów):

```bash
python tests/smoke.py
```

## Budowanie .exe

Lokalnie na Windows: `build_exe.bat` → `dist\FancyEditStudio\FancyEditStudio.exe`.
W chmurze: workflow `.github/workflows/build.yml` buduje program, uruchamia test dymny na gotowym ffmpeg, pakuje ZIP i przy tagu `v*` publikuje wydanie z notatkami.

## Rozwiązywanie problemów

- **Log:** `%USERPROFILE%\FancyEditStudio\log.txt`. Przy błędzie startu pojawia się okno z komunikatem.
- **Zepsuty albo przypadkowo zmieniony projekt:** **☰ → Projekty → Kopie zapasowe → Przywróć**.
- **Claude: „Not logged in”:** w terminalu wpisz `claude`, wykonaj `/login` i spróbuj ponownie.
- **Claude: „Nie znaleziono Claude Code”:** zainstaluj Claude Code i uruchom FancyEdit ponownie. Program szuka polecenia `claude` w PATH oraz w `%USERPROFILE%\.local\bin` i `%APPDATA%\npm`.
- **Terminal nie widzi serwera MCP:** FancyEdit musi być uruchomiony; sprawdź port w `port.txt` i dodaj serwer jeszcze raz z właściwym adresem.
- **Błąd miksu dźwięku / filter_complex:** obsłużony dla ffmpeg 6–8; jeśli się powtarza, wklej komunikat z okna Zadania.
- **Podgląd bez dźwięku:** podgląd pokaże notatkę z powodem, a eksport zgłosi pełny błąd.
- **Modele się nie pobierają:** sprawdź internet i uprawnienia do folderu modeli; pobieranie można wznowić.
- **Wolne wycinanie osoby:** policz maskę raz (zakładka Osoba), wybierz Robust Video Matting albo niższą jakość maski. Zadania działają równolegle.

## Ograniczenia

- Podgląd to lekka wersja (360p/540p) z szybką maską, dopóki nie policzysz pełnej maski.
- Kompozycja klatek jest liczona w Pythonie (OpenCV/NumPy), więc eksport długich filmów trwa. Kodowanie jest szybkie, a wąskim gardłem jest rysowanie efektów.
- Przekształcenia grafik (skala, obrót, animacje) działają na warstwie szablonu, więc efekty typu szkło (rozmycie tła pod kartą) są wtedy przybliżone.
- Auto słowa-klucze, wykrywanie powtórek i omijanie twarzy to heurystyki i mogą się mylić (zawsze można cofnąć). Claude też może się pomylić: przejrzyj zmiany przed eksportem.
- Brak prawdziwego 3D. Przyspieszenie GPU wymaga `onnxruntime-directml` albo CUDA i nie jest przetestowane.

## Porównanie z DaVinci Resolve

FancyEdit ma podstawy montażu, koloru i dźwięku, jakich oczekuje się od edytora wideo, ale nie zastępuje pełnego Resolve. Czego świadomie nie ma:

- **Wielu dowolnych ścieżek wideo i audio.** Jest główna oś (klipy jeden po drugim) oraz warstwa nakładek, napisów i muzyki.
- **Fusion i kompozycji na węzłach**, maskowania z trackingiem, Power Windows.
- **Fairlight**: miksera wielościeżkowego, automatyki głośności, wtyczek VST.
- **Multicam, cięcia L/J, montażu trzypunktowego, odtwarzania wstecz i speed rampów.**
- **Kolorystyki na węzłach, krzywych Bézier, HDR, RAW** i zarządzania kolorem (ACES).

Program jest nastawiony na szybkie pionowe filmy z gadającą głową. W tym zakresie jego mocną stroną jest automatyka: wycinanie osoby, napisy z transkrypcji, gotowe grafiki i Claude.

## Plan rozwoju

Kierunki na kolejne wersje, od największego zysku:

1. **Szybszy render:** równoległe renderowanie fragmentów osi (multiprocessing, sklejanie przez `concat`), cache warstw szablonów między klatkami i kodowanie sprzętowe (NVENC/QSV/AMF) z automatycznym powrotem do libx264.
2. **Podgląd w czasie rzeczywistym:** rysowanie napisów i grafik w przeglądarce (Canvas/WebGL) na proxy, bez czekania na render 360p.
3. **Wiele ścieżek wideo i audio** z obwiedniami głośności, cięciami L/J i cięciem muzyki do beatu.
4. **Klatki kluczowe dla wszystkiego:** b-roll, transformacja klipu, korekta kolorów i głośność (dziś mają je grafiki).
5. **Auto-reframe po twarzy:** śledzenie twarzy zamiast środka maski i konwersja 16:9 → 9:16 jednym kliknięciem.
6. **Claude: tryb planu.** Claude proponuje montaż jako listę zmian do zatwierdzenia, zanim cokolwiek zmieni; do tego gotowe „przepisy” na typowe formaty (tutorial, opinia, lista top 5).
7. **Biblioteka szablonów jako pliki:** szablony w osobnych modułach z podglądem miniatur, żeby dało się je dodawać bez zmian w kodzie.
8. **Instalator i automatyczne aktualizacje** (MSIX albo Inno Setup, sprawdzanie nowych wydań na GitHubie).

## Struktura

```
app.py            serwer lokalny, okno aplikacji, zapis projektu (rev, kopie), kolejka zadań
fe_render.py      oś czasu, render, audio, eksport
fe_core.py        kolory, look, napisy, przejścia
fe_tpl.py         szablony grafik
fe_seg.py         wycinanie osoby i cache maski
fe_models.py      menedżer modeli
fe_mcp.py         serwer MCP dla Claude Code (narzędzia edytora)
fe_claude.py      asystent w programie (uruchamia claude -p)
tests/smoke.py    test dymny (lokalnie i w CI)
static/           interfejs (HTML/CSS/JS)
assets/           font Poppins (OFL)
```
