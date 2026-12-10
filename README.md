# FancyEdit Studio
Lokalny edytor pionowych wideo (9:16): wycinanie osoby, transkrypcja z edycją tekstu, 5 stylów, timeline.

## Start
1. Python 3.10+ i **ffmpeg** w PATH.
2. Windows: `run.bat` · macOS/Linux: `./run.sh` (pierwszy start tworzy .venv i instaluje pakiety).
3. Otworzy się okno aplikacji (pywebview) albo karta przeglądarki.
Pierwsze użycie pobiera modele Whisper i u2net_human_seg (internet). Projekty: `~/FancyEditStudio/projects/`.

## Użycie
- Upuść nagranie → **Transkrybuj** (lub „Wklej tekst”, czasy przybliżone).
- Klik = skok · dwuklik = poprawka · **K** ★ słowo-klucz (wielki napis za osobą; sąsiednie słowa = fraza) · **X** ✂ wytnij z filmu · Del usuń.
- Timeline: niebieskie uchwyty = trim, Ctrl+kółko = zoom, klik w ruler = przewijanie.
- „Klatka z efektami” = prawdziwy render klatki. „Szybki podgląd 540p” = cały film w niskiej jakości.
- Nowy styl = wpis w `STYLES` w `engine.py`.
- Dźwięk: odszumianie lekkie (domyślne), highpass, kompresor, loudnorm −14 LUFS, muzyka z duckingiem.

## Ograniczenia v1
- Brak 3D-kart z referencji (jest karta-szkło, pierścień, plusy).
- Wejście poziome kadrowane do środka.
- Maska osoby co 3. klatkę, tylko podczas słów-kluczy; bez `rembg` działa słabszy GrabCut.

## Wersja .exe (Windows)
- **Lokalnie:** uruchom `build_exe.bat` → `dist\FancyEditStudio\FancyEditStudio.exe` (ffmpeg dołączany automatycznie). Cały folder `dist\FancyEditStudio` można skopiować/spakować; instalacja Pythona nie jest potem potrzebna.
- **Bez instalowania czegokolwiek:** wrzuć ten folder na GitHub (repo) → zakładka Actions → „build-exe” → Run workflow → pobierz artefakt `FancyEditStudio-win.zip`.
- Okno wymaga Microsoft Edge WebView2 (jest w Windows 10/11). Log błędów: `%USERPROFILE%\FancyEditStudio\log.txt`.
- Modele (Whisper, wycinanie osoby) pobierają się przy pierwszym użyciu – wymagany internet.

## Nowości (v2)
- Panel „Tło i osoba”: wycięcie osoby na całym filmie (tło: kolor, gradient, obraz, rozmycie), jakość/krawędź/miękkość maski, „Pokaż maskę”.
- Presety (Studio, Spotlight, Glass UI, Kinetic, Szybki, Rozmyte tło) = styl + tło + ruch jednym kliknięciem.
- Auto słowa-klucze (heurystyka), „yyy/eee” do wycięcia, wycinanie ciszy, cofnij/ponów (Ctrl+Z), eksport SRT, fala dźwięku.
- „Przygotuj modele” pobiera Whisper i model wycinania z góry. Modele: `%USERPROFILE%\FancyEditStudio\models` (naprawa błędu WinError 3).
