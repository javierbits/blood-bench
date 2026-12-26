#!/usr/bin/env bash
# Render the Blood vs Rust vs C vs C# AOT vs ASM comparison video end to end.
set -euo pipefail
cd "$(dirname "$0")/.."

./src/get_music.sh
python3 src/make_timeline.py
python3 src/make_music.py audio/music.wav
node src/capture.mjs

OUT=out/blood-vs-rust-vs-c-vs-csharp-vs-asm.mp4
FPS=30
ffmpeg -y -hide_banner -loglevel error \
  -framerate "$FPS" -i out/frames/f_%05d.jpg \
  -i audio/music.wav \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -profile:v high -level 4.1 \
  -x264-params keyint=60:min-keyint=30 \
  -c:a aac -b:a 192k -ar 48000 \
  -shortest -movflags +faststart \
  "$OUT"

# poster + contact sheet
ffmpeg -y -hide_banner -loglevel error -ss 4.6 -i "$OUT" -frames:v 1 out/poster.png
ffmpeg -y -hide_banner -loglevel error -i "$OUT" \
  -vf "fps=1/3.2,scale=480:-1,tile=4x4:padding=6:margin=6:color=0x05060c" \
  -frames:v 1 out/sheet.jpg

ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate,channels -of default=nw=1 "$OUT"
echo "built $OUT"
