@echo off
REM Buduje dist\FancyEditStudio\FancyEditStudio.exe (Windows 10/11, Python 3.10-3.12 w PATH)
cd /d %~dp0
python -m venv .buildvenv || exit /b 1
call .buildvenv\Scripts\activate.bat
pip install -q -r requirements.txt pyinstaller || exit /b 1
pyinstaller --noconfirm --windowed --name FancyEditStudio ^
  --add-data "static;static" --add-data "assets;assets" ^
  --collect-all rembg --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-all webview --collect-all pymatting --collect-data cv2 ^
  app.py || exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File get_ffmpeg.ps1 || exit /b 1
echo Gotowe: dist\FancyEditStudio\FancyEditStudio.exe
