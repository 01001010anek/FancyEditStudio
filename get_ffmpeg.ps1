$ErrorActionPreference = "Stop"
$urls = @(
 "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n7.1-latest-win64-gpl-7.1.zip",
 "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n7.0-latest-win64-gpl-7.0.zip",
 "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip")
if (!(Test-Path ffmpeg.zip)) {
  foreach ($u in $urls) { try { Invoke-WebRequest $u -OutFile ffmpeg.zip; if ((Get-Item ffmpeg.zip).Length -gt 1000000) { break } } catch { Write-Host "pomijam $u" } }
}
Expand-Archive -Force ffmpeg.zip ffmpeg_tmp
$bin = (Get-ChildItem ffmpeg_tmp -Directory | Select-Object -First 1).FullName + "\bin"
Copy-Item "$bin\ffmpeg.exe", "$bin\ffprobe.exe" "dist\FancyEditStudio"
Remove-Item -Recurse -Force ffmpeg_tmp
if (!(Test-Path "dist\FancyEditStudio\ffmpeg.exe")) { throw "ffmpeg.exe nie został skopiowany" }
