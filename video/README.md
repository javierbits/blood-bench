# Benchmark comparison video

`out/blood-vs-rust-vs-c-vs-csharp-vs-asm.mp4` — 51.2 s, 1920×1080, 30 fps, H.264 + AAC.
Eight slides (intro, five workload slides, build-time/size, verdict), 5 bars each.
Background music: **Kulakovka — Cyberpunk Music** (Pixabay Content License, trimmed to the video length).

| Slide | Time | Content |
|---|---|---|
| Intro | 0.0–6.4 s | Five logos, title, methodology chips |
| 01 Parse int | 6.4–12.8 s | 5M decimal ints — bars + GB/s |
| 02 JSON | 12.8–19.2 s | DOM parse (solid) + serialize (hatched) |
| 03 Sort | 19.2–25.6 s | 5M u64, 16-bit LSD radix |
| 04 CSV aggregate | 25.6–32.0 s | 10M rows, 154 stations |
| 05 HTTP | 32.0–38.4 s | 100k keep-alive GETs (tie) |
| 06 Build + size | 38.4–44.8 s | clean build time + binary size |
| Verdict | 44.8–51.2 s | ASM fastest overall; C wins JSON + CSV |

Language colors: Blood `#dc1f3a` (from `docs/assets/blood.svg`), Rust `#f74c00`
(rust-lang.org brand orange), C `#659ad2` (ISO C hexagon blue), C# `#9b4fca`
(.NET/C# purple), ASM `#ffb020` (amber). Logos: Blood drop from the repo favicon,
Rust gear-R from the installed Rust docs (recolored), C hexagon hand-drawn, C# rounded
purple tile, ASM amber hexagon with `01 / ASM`.

## Pipeline

Everything is deterministic and reproducible:

```
src/get_music.sh       fetches video/music/kulakovka-cyberpunk-music-624631.mp3 (curl) if missing
src/make_timeline.py   results/*.json -> render/timeline.json (numbers, slide bounds, verdict)
src/make_music.py      trims/fades/gain-matches the track -> audio/music.wav
src/capture.mjs        Playwright headless Chromium, 6 workers -> out/frames/*.jpg (1536 frames)
src/build.sh           runs all of the above, muxes with ffmpeg, writes poster + contact sheet
render/index.html      canvas shell
render/scenes.js       window.drawFrame(t) — every pixel is a function of t
render/assets/         blood.svg, rust.svg, c.svg, csharp.svg, asm.svg
```

```sh
# one-shot rebuild
./src/build.sh

# quick preview of key frames (out/preview-*.png)
node src/capture.mjs --preview
```

`node_modules` is a symlink to an existing Playwright install (gitignored); on a fresh
machine run `bun install` or `npm install` in this directory.

## Music

Source: **Kulakovka — Cyberpunk Music** ("Cyberpunk electronic action music"), published on
Pixabay under the [Pixabay Content License](https://pixabay.com/service/license-summary/) —
free for commercial and non-commercial use, no attribution required, no standalone
redistribution. Track page: <https://pixabay.com/music/synthwave-cyberpunk-music-624631/>.
The MP3 (256 kbps, 2:16) lives in `music/` with `music/CREDITS.md`;
`src/get_music.sh` re-downloads it from `cdn.pixabay.com` if missing.

`src/make_music.py` then uses ffmpeg to produce `audio/music.wav` (gitignored):

- trimmed to exactly 51.2 s from the start of the track (`atrim`, `asetpts`, `apad`)
- 0.30 s fade-in, 2.2 s fade-out
- gain −3.5 dB (first 51.2 s source −11.1 LUFS → **≈ −15 LUFS integrated**, true peak ≈ −1.5 dBFS)
- 48 kHz stereo PCM s16le

The visual pulse follows the track's **160 BPM** grid (`timeline.json` `bpm: 160`,
`beat: 0.375`, `beatOffset: 0.02` — beat period/phase fitted to the onset peaks), so the
background glow and logo glow land on the beat. Slide boundaries stay on the 6.4 s edit grid.

## Visual style

Dark cyberpunk: near-black sky, synthwave perspective grid on a magenta/cyan horizon,
beat-synced horizon glow, stars, rotating ring, scanlines, vignette, glitch bars + flash
on slide entry, neon glow bars that grow on beats with count-up values, `FASTEST` badges
that pop in after the bars land.

## QA

- `ffprobe`: 1536 frames, 30/1 fps, 51.200 s, 1920×1080 h264 + aac stereo 48 kHz.
- `ffmpeg ebur128`: integrated loudness ≈ −15 LUFS, true peak ≈ −1.5 dBFS.
- Contact sheet `out/sheet.jpg` and per-slide previews reviewed; no clipped text or overlaps.
- Numbers in `render/timeline.json` (including the verdict cards/banner) are generated from
  `results/results.json` and `results/build.json`, so the video cannot drift from the measured data.
