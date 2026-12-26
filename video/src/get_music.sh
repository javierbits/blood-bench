#!/usr/bin/env bash
# Fetch the background track (Kulakovka — Cyberpunk Music, Pixabay Content License) if missing.
# Source page: https://pixabay.com/music/synthwave-cyberpunk-music-624631/
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p music
TRACK="music/kulakovka-cyberpunk-music-624631.mp3"
if [ ! -f "$TRACK" ]; then
  curl -fsSL -A 'Mozilla/5.0' \
    'https://cdn.pixabay.com/download/audio/2026/10/22/audio_07a03bac1a.mp3?filename=kulakovka-cyberpunk-music-624631.mp3' \
    -o "$TRACK"
fi
