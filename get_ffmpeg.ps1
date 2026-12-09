$ErrorActionPreference = "Stop"
if (!(Test-Path ffmpeg.zip)) {
  Invoke-WebRequest "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile ffmpeg.zip
}
Expand-Archive -Force ffmpeg.zip ffmpeg_tmp
$bin = (Get-ChildItem ffmpeg_tmp -Directory | Select-Object -First 1).FullName + "\bin"
Copy-Item "$bin\ffmpeg.exe", "$bin\ffprobe.exe" "dist\FancyEditStudio"
Remove-Item -Recurse -Force ffmpeg_tmp
if (!(Test-Path "dist\FancyEditStudio\ffmpeg.exe")) { throw "ffmpeg.exe nie został skopiowany" }
