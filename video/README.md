# Benchmark comparison video

`out/blood-vs-rust-vs-c.mp4` — 51.2 s, 1920×1080, 30 fps, H.264 + AAC. Eight slides
(intro, five workload slides, build-time/size, verdict), 4 bars each at 150 BPM.

| Slide | Time | Content |
|---|---|---|
| Intro | 0.0–6.4 s | Logos, title, methodology chips |
| 01 Parse int | 6.4–12.8 s | 5M decimal ints — bars + GB/s |
| 02 JSON | 12.8–19.2 s | DOM parse (solid) + serialize (hatched) |
| 03 Sort | 19.2–25.6 s | 5M u64, 16-bit LSD radix |
| 04 CSV aggregate | 25.6–32.0 s | 10M rows, 154 stations |
| 05 HTTP | 32.0–38.4 s | 100k keep-alive GETs (tie) |
| 06 Build + size | 38.4–44.8 s | clean build time + binary size |
| Verdict | 44.8–51.2 s | C fastest overall, per-language wins |

Language colors: Blood `#dc1f3a` (from `docs/assets/blood.svg`), Rust `#f74c00`
(rust-lang.org brand orange), C `#659ad2` (ISO C hexagon blue). Logos: Blood drop
from the repo favicon, Rust gear-R from the installed Rust docs (recolored), C
hexagon hand-drawn.

## Pipeline

Everything is deterministic and reproducible:

```
src/make_timeline.py   results/*.json -> render/timeline.json (numbers, slide bounds)
src/make_music.py      numpy synthesis -> audio/music.wav (150 BPM, Dm-Bb-Gm-A, 32 bars)
src/capture.mjs        Playwright headless Chromium, 6 workers -> out/frames/*.jpg (1536 frames)
src/build.sh           runs all of the above, muxes with ffmpeg, writes poster + contact sheet
render/index.html      canvas shell
render/scenes.js       window.drawFrame(t) — every pixel is a function of t
render/assets/         blood.svg, rust.svg, c.svg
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

`src/make_music.py` synthesizes the full track from scratch with numpy (no samples):

- 150 BPM, 32 bars = 51.2 s; one 4-bar block per slide (6.4 s)
- D minor with harmonic-minor V: Dm – Bb – Gm – A
- Four-on-the-floor kick, snare/clap on 2 and 4, 16th hats, sidechained pad,
  16th-note saw bass with octave/fifth pattern, ping-pong dotted-eighth arp, saw/square
  lead (two alternating 4-bar phrases, anthemic third phrase for the verdict)
- Riser into and impact + crash on every slide boundary; big impact at 0:00, 0:06.4 and
  0:44.8; final hit at 0:50.4
- Master: 28 Hz highpass, tanh drive, RMS −13 dBFS, AAC encoded at −1.5 dB headroom
  (integrated loudness ≈ −12.5 LUFS, peak ≈ −2.5 dBFS after mux)

## Visual style

Dark cyberpunk: near-black sky, synthwave perspective grid on a magenta/cyan horizon,
beat-synced horizon glow, stars, rotating ring, scanlines, vignette, glitch bars + flash
on slide entry, neon glow bars that grow on beats with count-up values, `FASTEST` badges
that pop in after the bars land.

## QA

- `ffprobe`: 1536 frames, 30/1 fps, 51.200 s, 1920×1080 h264 + aac stereo.
- `ffmpeg ebur128`: −12.5 LUFS integrated, LRA 2.5, no 0 dB samples after mux.
- Contact sheet `out/sheet.jpg` and per-slide previews reviewed; no clipped text.
- Numbers in `render/timeline.json` are generated from `results/results.json` and
  `results/build.json`, so the video cannot drift from the measured data.
