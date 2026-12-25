#!/usr/bin/env bash
# Render the Blood vs Rust vs C comparison video end to end.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 src/make_timeline.py
python3 src/make_music.py audio/music.wav
node src/capture.mjs

FPS=30
ffmpeg -y -hide_banner -loglevel error \
  -framerate "$FPS" -i out/frames/f_%05d.jpg \
  -i audio/music.wav \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -profile:v high -level 4.1 \
  -x264-params keyint=60:min-keyint=30 \
  -af "volume=-1.5dB" -c:a aac -b:a 192k -ar 48000 \
  -shortest -movflags +faststart \
  out/blood-vs-rust-vs-c.mp4

# poster + contact sheet
ffmpeg -y -hide_banner -loglevel error -ss 4.6 -i out/blood-vs-rust-vs-c.mp4 -frames:v 1 out/poster.png
ffmpeg -y -hide_banner -loglevel error -i out/blood-vs-rust-vs-c.mp4 \
  -vf "fps=1/3.2,scale=480:-1,tile=4x4:padding=6:margin=6:color=0x05060c" \
  -frames:v 1 out/sheet.jpg

ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate,channels -of default=nw=1 out/blood-vs-rust-vs-c.mp4
echo "built out/blood-vs-rust-vs-c.mp4"
