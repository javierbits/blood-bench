#!/usr/bin/env python3
"""Prepare the background music for the benchmark video.

Source: Kulakovka — Cyberpunk Music (Pixabay Content License), trimmed to the video
length with a short fade-in/out and gain-matched to ~-15 LUFS background level.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
SRC = os.path.join(VIDEO, "music", "kulakovka-cyberpunk-music-624631.mp3")
DUR = 51.2
GAIN_DB = -3.5          # source integrated loudness -11.1 LUFS -> ~-15 LUFS, true peak ~-1.5 dBFS


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(VIDEO, "audio", "music.wav")
    if not os.path.exists(SRC):
        raise SystemExit(f"missing {SRC}; run video/src/get_music.sh first")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    af = (
        f"atrim=0:{DUR},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.30,"
        f"afade=t=out:st={DUR - 2.2:.2f}:d=2.2,"
        f"volume={GAIN_DB}dB,apad=whole_dur={DUR}"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", SRC, "-t", f"{DUR}", "-af", af,
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", out,
    ]
    subprocess.run(cmd, check=True)
    print(f"music {out}: {DUR:.2f}s from {os.path.basename(SRC)} ({GAIN_DB:+.1f} dB)")


if __name__ == "__main__":
    main()
