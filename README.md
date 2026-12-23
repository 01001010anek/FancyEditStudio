# FancyEdit Studio 4

Edytor wideo na Windows do filmów, w których ktoś mówi: Reels, TikTok, Shorts, YouTube. Montujesz, skreślając słowa w tekście. Napisy, grafiki i zmianę tła widzisz od razu w podglądzie, a plik po eksporcie wygląda tak samo.

[![Film o FancyEdit Studio 4](docs/promo.webp)](docs/promo.mp4)

[Obejrzyj film z dźwiękiem (MP4, 18 s)](docs/promo.mp4). Ekrany programu nagrano klatka po klatce, a całość zmontowano i wyeksportowano w FancyEdit.

## Co potrafi

**Montaż po słowach.** Program przepisuje mowę (Whisper, na Twoim komputerze). Zaznaczasz słowa, naciskasz Delete i znikają z filmu razem z obrazem. Skreślone zostają w tekście, więc jednym kliknięciem je przywrócisz. „Yyy”, powtórzone zdania i pauzy znajduje sam. Zamiast przepisywania możesz wkleić własny tekst albo SRT.

![Montaż po słowach](docs/tekst.png)

**Zmiana tła bez green screena.** Przełącznik „Wytnij osobę z tła” działa od razu, bez liczenia masek. Tło możesz rozmyć, zamienić na kolor albo na inne nagranie, a tekst schować za osobą.

![Osoba wycięta z tła, tekst za nią](docs/tlo.png)

| | |
|---|---|
| **Automontaż** | pauzy, „yyy”, powtórki, napisy, kadr za twarzą i zbliżenia w jednym kroku, z listą tego, co zrobił |
| **Oś czasu** | dowolna liczba warstw obrazu i dźwięku, główna ścieżka bez dziur, przyciąganie, klatki kluczowe, tempo 0,25–8×, stopklatka, znaczniki, cięcia do rytmu |
| **Napisy** | 8 stylów ze słowem podświetlanym w chwili, gdy pada, wielkie słowa na ekranie, eksport SRT |
| **Grafiki** | 21 animowanych szablonów: tytuły, podpisy, liczniki, wykresy, listy, rozmowy, wezwania do działania |
| **Obraz** | 17 przejść, 14 efektów, korekta kolorów, LUT `.cube`, green screen, tryby łączenia warstw |
| **Dźwięk** | odszumianie, barwa głosu, muzyka cichnąca pod głosem, −14 LUFS, 12 efektów i 2 podkłady w zestawie, nagrywanie głosu |
| **Eksport** | 9:16, 4:5, 1:1 i 16:9 naraz, do 4K; H.264, H.265, ProRes 422, ProRes 4444 z przezroczystością, GIF, MP3, WAV |

## Instalacja

1. W zakładce **Actions** wybierz najnowszy zielony przebieg **build-exe** i pobierz `FancyEditStudio-win` z sekcji **Artifacts**.
2. Rozpakuj ZIP i uruchom `FancyEditStudio.exe`. ffmpeg jest w środku.

Potrzebny jest Windows 10 albo 11 z Microsoft Edge (WebView2). Internet przydaje się raz, do pobrania modelu mowy (zalecany ma 484 MB).

## Pierwszy film

1. Upuść nagranie na okno. Od razu ląduje na osi.
2. **Tekst → Przepisz mowę**, potem skreśl to, co zbędne. Albo kliknij **Automontaż**.
3. **Napisy**: wybierz styl. **Grafiki**: dodaj tytuł.
4. **Eksportuj**: zaznacz formaty. Pliki trafią do `Wideo\FancyEdit`.

Projekty z wersji 3 są na dole ekranu startowego. Otwierają się jako kopie, oryginały zostają nietknięte. Przenoszą się klipy, cięcia, słowa i muzyka. Dawne grafiki zamieniają się w zwykły tekst, a kolory i tło trzeba ustawić od nowa.

## Skróty

`Spacja` odtwarzanie · `S` przetnij · `Q` / `W` utnij do głowicy z lewej / z prawej · `Delete` usuń · `Ctrl+Z` / `Ctrl+Y` cofnij / ponów · `Ctrl+C` `V` `D` kopiuj, wklej, powiel · `←` `→` klatka (z Shift sekunda) · `↑` `↓` cięcia · `M` znacznik · `T` tekst · `Shift+Z` cały film · `Ctrl+E` eksport

## Claude (opcjonalnie)

Z zainstalowanym i zalogowanym [Claude Code](https://claude.com/claude-code) możesz pisać polecenia w zakładce **Claude**: „wytnij powtórki i dodaj tytuł”. Zmiany widać na żywo i cofa je `Ctrl+Z`. Claude dostaje wyłącznie 30 narzędzi edytora.

Własny terminal podłączysz, gdy program jest otwarty:

```bash
claude mcp add --transport http fancyedit http://127.0.0.1:8765/mcp
```

Bez Claude nic nie opuszcza komputera. Z Claude do Anthropic trafia to, co odczyta narzędziami: tekst, ustawienia i pojedyncze klatki. Pliki wideo nie są wysyłane.

## Gdy coś nie działa

- **Pusty ekran albo komunikat o oknie:** zaktualizuj Microsoft Edge i uruchom program ponownie. Bez WebView2 program otwiera się w oknie Edge.
- **Log:** `%USERPROFILE%\FancyEditStudio\log.txt`.
- **Wcześniejsza wersja projektu:** menu **⋯ → Wcześniejsze wersje**.
- **Podgląd się tnie:** zmień „Auto” pod podglądem na niższą jakość. Eksport zawsze liczy pełną.
- **Claude nie odpowiada:** wpisz `claude` w terminalu i zaloguj się przez `/login`.

## Ograniczenia

- Wycinanie osoby jest szybkie, ale nie idealne: cienkie włosy i szybki ruch mogą mieć nierówną krawędź.
- Powtórki i „yyy” to podpowiedzi, przejrzyj je przed eksportem.
- Nie ma montażu wielokamerowego, śledzenia obiektów, HDR ani wtyczek.

## Z kodu

Python 3.10–3.13 i ffmpeg w PATH: `run.bat` (Windows) albo `./run.sh`. Budowanie `.exe`: `build_exe.bat`.

```bash
node --test tests/model.test.mjs   # oś czasu
python tests/server.py             # serwer
node tests/e2e.mjs                 # cała ścieżka w przeglądarce (playwright)
node tests/window.mjs dist/FancyEditStudio/FancyEditStudio.exe   # gotowy program na Windows
```

## Licencje

mediabunny (MPL-2.0), MediaPipe (Apache-2.0), faster-whisper (MIT), ikony Lucide (ISC), czcionki OFL; pełne teksty są w `static/vendor` i `static/fonts`. ffmpeg w paczce `.exe` jest na GPL. Dźwięki z `static/sfx` powstały w `tools/make_sfx.py`.

Nagrania w filmie i na zrzutach: [Intel IoT DevKit sample-videos](https://github.com/intel-iot-devkit/sample-videos), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), przycięte i ze zmienionym tłem. Osoba z nagrania nie jest związana z programem.
