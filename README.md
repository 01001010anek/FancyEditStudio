# FancyEdit Studio

Lokalny edytor pionowych wideo (Reels, TikTok, Shorts): **wycinanie osoby z tła na całym klipie**, zmiana tła i color grading, **napisy z transkrypcją** i słowami-kluczami za głową, **szablony motion graphics** edytowane na klatce, wiele klipów z przejściami, marka (logo, kolory, fonty) i eksport do kilku formatów naraz.
Wszystko działa na Twoim komputerze. Filmy nie są nigdzie wysyłane (internet jest potrzebny tylko do pobrania modeli).

![Edytor](docs/editor.png)

## Co potrafi

| Obszar | Funkcje |
|---|---|
| **Osoba** | Wycięcie osoby na całym klipie jednym kliknięciem (maska zapisana na dysku i używana przez wszystko inne), silniki U²-Net / IS-Net / Robust Video Matting / GrabCut, krawędź, miękkość, pędzel poprawek |
| **Look** | Tło: oryginał, rozmycie, kolor, gradient, obraz, wideo; cień, kontur, światło krawędziowe; color grading osobno dla osoby i tła; LUT `.cube`; presety |
| **Napisy** | Transkrypcja Whisper lub wklejony tekst, edycja słowa (**klik + E**), słowa-klucze za głową (**K**), wycinanie słów (**X**), „yyy/eee”, powtórki, słownik poprawek, strefy bezpieczne, omijanie twarzy |
| **Grafiki** | 17 szablonów: pop-up, lower third, CTA z logo, statystyki, wykresy, tierlista, kroki, plansze, naklejki… Każdy ma skalę, obrót, przezroczystość, animację wejścia/wyjścia i font |
| **Edytor klatki** | Przeciągaj, skaluj i obracaj grafikę na pojedynczej klatce, z liniami pomocniczymi i przyciąganiem. Film renderuje się dopiero po „Odśwież podgląd” |
| **Oś czasu** | Wiele klipów, podział, trim, przejścia (12), nakładki b-roll, zoom, freeze frame, prędkość, reframe |
| **Dźwięk** | Odszumianie (domyślnie lekkie), normalizacja −14 LUFS, muzyka z duckingiem, whoosh/pop przy przejściach |
| **Eksport** | Kilka formatów naraz (1080×1920, 720×1280, kwadrat, 4:5, 16:9, H.265), zakres, SRT/VTT, okładka PNG. Pliki od razu w folderze `Wideo\FancyEdit` |
| **Marka** | Paleta kolorów, dowolna liczba logo (SVG z edycją kolorów), własne fonty |
| **Interfejs** | Motyw ciemny i jasny, główne funkcje na wierzchu, zaawansowane ustawienia schowane, przewodnik przy pierwszym uruchomieniu i instrukcja w programie |

![Edytor klatki](docs/frame-editor.png)

## Pobierz (.exe dla Windows)

Gotowy program buduje się automatycznie w **GitHub Actions**:

1. Otwórz zakładkę **Actions** tego repozytorium i wybierz najnowszy zielony przebieg **build-exe**.
2. Na dole strony, w sekcji **Artifacts**, pobierz `FancyEditStudio-win`.
3. Rozpakuj ZIP i uruchom `FancyEditStudio\FancyEditStudio.exe`. ffmpeg jest dołączony.
4. Nie ma przebiegu? Kliknij **Run workflow** w zakładce Actions. Przy tagu `v*` (np. `v2.5`) plik trafia też do **Releases**.

Wymagania: Windows 10/11 i Microsoft Edge WebView2 (jest w systemie; bez niego aplikacja otworzy się w przeglądarce).

## Szybki start

1. **Więcej → Modele**: pobierz Whisper „small” (transkrypcja) i Robust Video Matting lub U²-Net (wycinanie osoby). Pobieranie ma pasek postępu, pauzę i wznawianie.
2. **Importuj** nagranie.
3. **Osoba → Wytnij osobę na całym klipie** (liczy się raz).
4. **Look**: preset albo własne tło i kolory.
5. **Napisy → Transkrybuj**; kliknij słowo i naciśnij **E**, żeby je poprawić, **K** robi z niego słowo-klucz.
6. **Grafiki**: dodaj pop-up/CTA, zaznacz go na osi i ustaw na podglądzie.
7. **Odśwież podgląd**, a potem **Eksport**.

Pełna instrukcja i przewodnik są w programie: **Więcej → Pomoc i instrukcja**.

## Skróty

`Spacja` odtwarzanie · `S` podziel klip · `D` duplikuj · `Del` usuń · `K` słowo-klucz · `X` wytnij słowo · `E` edytuj słowo · `Ctrl+Z` / `Ctrl+Shift+Z` cofnij/ponów · `←` `→` klatka (Shift = 1 s) · `Alt+strzałki` przesuwanie grafiki · `Ctrl+kółko` zoom osi

## Modele

| Model | Rozmiar | Do czego |
|---|---|---|
| Whisper tiny / base / small / medium | 75 MB – 1,5 GB | transkrypcja (zalecany *small* dla polskiego) |
| U²-Net (człowiek) | ok. 176 MB | dokładna maska, wolniejsza |
| IS-Net | ok. 170 MB | dokładna maska, cięższy |
| Robust Video Matting | ok. 15 MB | szybka maska stabilna w czasie |

Modele trafiają do `%USERPROFILE%\FancyEditStudio\models`. Mają własne licencje (według informacji autorów: U²-Net i IS-Net Apache-2.0, Whisper MIT, RVM GPL-3.0), więc sprawdź je przed użyciem komercyjnym.

## Uruchomienie z kodu

Python 3.10–3.12 i ffmpeg w PATH (obsługiwane ffmpeg 6, 7 i 8):

```bash
git clone <adres-repozytorium>
cd FancyEditStudio
./run.sh        # Windows: run.bat
```

Skrypt tworzy `.venv`, instaluje `requirements.txt` i otwiera okno (pywebview) lub kartę przeglądarki.

## Budowanie .exe

Lokalnie na Windows: `build_exe.bat` → `dist\FancyEditStudio\FancyEditStudio.exe`.
W chmurze: workflow `.github/workflows/build.yml` (patrz wyżej).

## Rozwiązywanie problemów

- **Log:** `%USERPROFILE%\FancyEditStudio\log.txt`. Przy błędzie startu pojawia się okno z komunikatem.
- **Błąd miksu dźwięku / filter_complex:** obsłużony dla ffmpeg 6–8; jeśli się powtarza, wklej komunikat z okna Zadania.
- **Podgląd bez dźwięku:** podgląd pokaże notatkę z powodem; eksport zgłosi pełny błąd.
- **Brak pobierania modeli:** sprawdź internet i uprawnienia do folderu modeli; pobieranie można wznowić.
- **Wycinanie osoby wolne:** policz maskę raz (zakładka Osoba), wybierz Robust Video Matting albo niższą jakość maski. Zadania działają równolegle.

## Ograniczenia

- Podgląd to lekka wersja (360p/540p) z szybką maską, jeśli pełnej maski jeszcze nie policzono.
- Przekształcenia grafik (skala, obrót, animacje) działają na warstwie szablonu, więc efekty typu szkło (rozmycie tła pod kartą) są wtedy przybliżone.
- Auto słowa-klucze, wykrywanie powtórek i omijanie twarzy to heurystyki i mogą się mylić (zawsze można cofnąć).
- Brak prawdziwego 3D, przyspieszenie GPU wymaga `onnxruntime-directml` lub CUDA i nie jest przetestowane.

## Struktura

```
app.py            serwer lokalny + okno aplikacji
fe_render.py      oś czasu, render, audio, eksport
fe_core.py        kolory, look, napisy, przejścia
fe_tpl.py         szablony grafik
fe_seg.py         wycinanie osoby i cache maski
fe_models.py      menedżer modeli
static/           interfejs (HTML/CSS/JS)
assets/           font Poppins (OFL)
```
