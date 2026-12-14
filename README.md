# FancyEdit Studio 2.0
Lokalny edytor wideo (Reels/TikTok/Shorts): wycinanie osoby na całym klipie, zmiana tła i color grading, napisy z transkrypcją,
wiele klipów z przejściami, szablony motion graphics, marka (logo, kolory, fonty), eksport w wielu formatach.

## Start
- **.exe (Windows):** `build_exe.bat` albo GitHub Actions (Actions → build-exe → Run workflow → artefakt `FancyEditStudio-win`).
- **Z kodu:** Python 3.10–3.12 + ffmpeg w PATH → `run.bat` / `./run.sh`.
- Dane: `%USERPROFILE%\FancyEditStudio\` (projekty, modele, marka, log.txt).

## Pierwsze kroki
1. **Modele** (góra): pobierz Whisper (transkrypcja) i model wycinania osoby (U²-Net albo Robust Video Matting). Są paski postępu, pauza i wznawianie.
2. **Importuj** nagranie → pojawia się na osi.
3. **Osoba** → „Wytnij osobę na całym klipie” (liczy się raz, wynik jest cache’owany).
4. **Look** → preset, tło (kolor/gradient/obraz/wideo/rozmycie), cień/kontur/światło, korekta kolorów osobno dla osoby i tła, LUT .cube.
5. **Napisy** → Transkrybuj, popraw tekst, zaznacz słowa-klucze (K), wytnij słowa (X), styl, kolory, omijanie twarzy, strefy bezpieczne, słownik poprawek.
6. **Grafiki** → pop-upy, lower third, CTA z logo, statystyki, wykresy, tierlista, kroki, plansze tytułowa/końcowa, naklejki; „Reel matura” składa to jednym kliknięciem.
7. **Eksport** → wybierz formaty (można kilka naraz), zakres, SRT/VTT, okładka. Postęp w **Zadaniach**.

## Skróty
Spacja – odtwarzanie · S – podziel klip · D – duplikuj · Del – usuń · K/X – słowo-klucz/wytnij · Ctrl+Z / Ctrl+Shift+Z – cofnij/ponów · ←/→ – klatka (Shift = 1 s) · Ctrl+kółko – zoom osi.

## Marka
Menu **Marka**: paleta (zmiana koloru przekolorowuje szablony używające „kolorów marki”), dowolna liczba logo (SVG z edycją kolorów, PNG/JPG z jednolitym kolorem), własne fonty.

## Ograniczenia (uczciwie)
- Podgląd w oknie to proxy + napisy CSS; pełny wygląd pokazuje „Klatka z efektami” (auto po zatrzymaniu).
- Brak prawdziwego 3D; „naklejki” i szkło to przybliżenia 2D.
- Reframe ze śledzeniem osoby wymaga policzonej maski i jest wolniejszy; pędzel poprawek jest względem widoku bez zoomu.
- Przyspieszenie GPU: wymaga `onnxruntime-directml` (Windows) lub CUDA; domyślnie CPU.
- Heurystyki (auto słowa-klucze, powtórki, omijanie twarzy) mogą się mylić – zawsze można cofnąć.

## Gdy aplikacja się nie otwiera
- „127.0.0.1 refused to connect” oznaczało start okna przed serwerem lub błąd przy starcie. Wersja 2.0.1 najpierw uruchamia serwer, czeka aż odpowie, a przy błędzie pokazuje okno z komunikatem.
- Pełny log: `%USERPROFILE%\FancyEditStudio\log.txt`.
- Okno aplikacji wymaga Microsoft Edge WebView2 (Windows 10/11). Bez niego aplikacja otworzy się w przeglądarce pod adresem pokazanym w logu (zwykle http://127.0.0.1:8765).

## Zmiany w 2.0.2
- **Eksport:** gotowe pliki zapisują się automatycznie w `Wideo\FancyEdit` (lub `%USERPROFILE%\FancyEditStudio\exports`), a okno Zadania pokazuje ścieżkę i przycisk „Pokaż w folderze”. SRT/VTT i okładka też trafiają do tego folderu. Naprawiono błąd miksu dźwięku przy dodanej muzyce oraz dodano czytelne komunikaty błędów kodowania.
- **Podgląd z efektami:** pełny podgląd (tło, napisy, grafiki, przejścia, dźwięk) renderowany w tle z lekkich proxy i odtwarzany w oknie; odświeża się sam po zmianach.
- **Edycja słowa:** kliknij słowo w transkrypcie i naciśnij **E** (albo dwuklik) – okienko do poprawy.
- **Pomoc:** przewodnik krok po kroku przy pierwszym uruchomieniu oraz pełna instrukcja pod przyciskiem Pomoc.
