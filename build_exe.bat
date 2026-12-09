@echo off
REM Buduje dist\FancyEditStudio\FancyEditStudio.exe (Windows 10/11, Python 3.10-3.12 w PATH)
cd /d %~dp0
python -m venv .buildvenv || exit /b 1
call .buildvenv\Scripts\activate.bat
pip install -q -r requirements.txt pyinstaller || exit /b 1
pyinstaller --noconfirm --windowed --name FancyEditStudio ^
  --add-data "static;static" --add-data "assets;assets" ^
  --collect-all rembg --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-all webview --collect-all pymatting ^
  app.py || exit /b 1
if not exist ffmpeg.zip powershell -Command "Invoke-WebRequest https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip -OutFile ffmpeg.zip"
powershell -Command "Expand-Archive -Force ffmpeg.zip ffmpeg_tmp; Copy-Item ffmpeg_tmp\*\bin\ffmpeg.exe,ffmpeg_tmp\*\bin\ffprobe.exe dist\FancyEditStudio\"
rmdir /s /q ffmpeg_tmp
echo Gotowe: dist\FancyEditStudio\FancyEditStudio.exe
