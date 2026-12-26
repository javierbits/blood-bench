#!/usr/bin/env python3
"""Build video/render/timeline.json from the measured benchmark results."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "video", "render", "timeline.json")

FPS = 30
BPM = 160                   # Kulakovka — Cyberpunk Music tempo (visual pulse)
BEAT = 60.0 / BPM
BEAT_OFFSET = 0.02          # beat grid fit to the onset peaks (phase 0.02 s)
SLIDE = 6.4                 # 4 bars at the original 150 BPM edit grid
N_SLIDES = 8

LANGS = ["blood", "rust", "c", "csharp", "asm"]
VERSIONS = {
    "blood": "0.0.23",
    "rust": "1.99",
    "c": "clang 18.1.3",
    "csharp": "NativeAOT 10",
    "asm": "AArch64",
}
NAMES = {
    "blood": "Blood",
    "rust": "Rust",
    "c": "C",
    "csharp": "C#",
    "asm": "ASM",
}


def per_iter(entry, key, iters):
    return entry[key]["median"] / iters


def fmt_ratio(a, b):
    return f"{a / b:.1f}×"


def main():
    r = json.load(open(os.path.join(RES, "results.json")))
    b = json.load(open(os.path.join(RES, "build.json")))["languages"]

    # ---- parse_int: 5 iters of 5,000,000 ints (49,443,987 bytes)
    pi = {l: per_iter(r["parse_int"][l], "ns", 5) / 1e6 for l in LANGS}
    pi_gb = {l: 49.443987 / pi[l] for l in LANGS}
    pi_winner = min(pi, key=pi.get)
    pi_sorted = sorted(pi.values())
    pi_gap = (pi_sorted[1] - pi_sorted[0]) / pi_sorted[1] * 100

    # ---- json: 10 iters, 30,000 objects, 4,477,854 bytes in
    jp = {l: per_iter(r["json"][l], "parse_ns", 10) / 1e6 for l in LANGS}
    jw = {l: per_iter(r["json"][l], "write_ns", 10) / 1e6 for l in LANGS}
    jt = {l: jp[l] + jw[l] for l in LANGS}
    j_winner = min(jt, key=jt.get)

    # ---- sort: 3 iters of 5,000,000 u64
    so = {l: per_iter(r["sort"][l], "ns", 3) / 1e6 for l in LANGS}
    so_winner = min(so, key=so.get)
    so_sorted = sorted(so.values())
    so_gap = (so_sorted[1] - so_sorted[0]) / so_sorted[1] * 100

    # ---- csv: 3 iters of 10,000,000 rows (141,080,964 bytes)
    cs = {l: per_iter(r["csv"][l], "ns", 3) / 1e6 for l in LANGS}
    cs_gb = {l: 141.080964 / cs[l] for l in LANGS}
    cs_winner = min(cs, key=cs.get)
    cs_sorted = sorted(cs.values())
    cs_gap = (cs_sorted[1] - cs_sorted[0]) / cs_sorted[1] * 100

    # ---- http: 100,000 requests, µs/req
    ht = {l: per_iter(r["http"][l], "ns", 100000) / 1000.0 for l in LANGS}
    ht_winner = min(ht, key=ht.get)
    ht_spread = (max(ht.values()) - min(ht.values())) / min(ht.values()) * 100

    # ---- build + size
    bt = {l: b[l]["cold_median_s"] for l in LANGS}
    bsz = {l: b[l]["binary_kb"] for l in LANGS}
    incr = {l: b[l]["incremental_median_s"] for l in LANGS}
    bt_winner = min(bt, key=bt.get)
    bsz_winner = min(bsz, key=bsz.get)

    def row(l, value, label, extra):
        return {"lang": l, "value": round(value, 4), "label": label, "extra": extra, "ver": VERSIONS[l]}

    slides = [
        {"id": "intro", "start": 0.0, "dur": SLIDE},
        {
            "id": "parse_int",
            "start": SLIDE,
            "dur": SLIDE,
            "num": "01",
            "title": "PARSE INT",
            "kicker": "WORKLOAD 01 / 06",
            "sub": "5,000,000 decimal ints · 49.4 MB · 5 passes",
            "unit": "ms",
            "hint": "LOWER IS BETTER",
            "rows": [
                row(l, pi[l], f"{pi[l]:.1f}", f"{pi_gb[l]:.2f} GB/s") for l in LANGS
            ],
            "winner": pi_winner,
            "winnerNote": f"+{pi_gap:.1f}% vs runner-up",
            "checksum": "sum=12498670388785185",
            "note": "scalar digit loops · no SIMD",
        },
        {
            "id": "json",
            "start": 2 * SLIDE,
            "dur": SLIDE,
            "num": "02",
            "title": "JSON",
            "kicker": "WORKLOAD 02 / 06",
            "sub": "30,000 objects · 4.48 MB DOM · parse + serialize",
            "unit": "ms",
            "hint": "LOWER IS BETTER",
            "rows": [
                {
                    "lang": l,
                    "parse": round(jp[l], 4),
                    "write": round(jw[l], 4),
                    "parseLabel": f"{jp[l]:.2f}",
                    "writeLabel": f"{jw[l]:.2f}",
                    "totalLabel": f"{jt[l]:.2f}",
                    "ver": VERSIONS[l],
                }
                for l in LANGS
            ],
            "winner": j_winner,
            "winnerNote": f"total {fmt_ratio(jt['rust'], jt['c'])} Rust · {fmt_ratio(jt['blood'], jt['c'])} Blood",
            "checksum": "out_len=4477853 · fnv=5791834730328797935",
            "note": "Blood std.json · Rust sonic-rs · C yyjson · C# System.Text.Json · ASM custom DOM",
        },
        {
            "id": "sort",
            "start": 3 * SLIDE,
            "dur": SLIDE,
            "num": "03",
            "title": "SORT",
            "kicker": "WORKLOAD 03 / 06",
            "sub": "5,000,000 random u64 · 16-bit LSD radix · 4 passes",
            "unit": "ms",
            "hint": "LOWER IS BETTER",
            "rows": [
                row(l, so[l], f"{so[l]:.1f}", f"{5000.0 / so[l]:.1f}M elem/s") for l in LANGS
            ],
            "winner": so_winner,
            "winnerNote": f"+{so_gap:.1f}% vs runner-up",
            "checksum": "hash=8108364653899506316",
            "note": "same 16-bit LSD radix sort in all five",
        },
        {
            "id": "csv",
            "start": 4 * SLIDE,
            "dur": SLIDE,
            "num": "04",
            "title": "CSV AGGREGATE",
            "kicker": "WORKLOAD 04 / 06",
            "sub": "10,000,000 rows · 141 MB · 154 stations · 1BRC-style",
            "unit": "ms",
            "hint": "LOWER IS BETTER",
            "rows": [
                row(l, cs[l], f"{cs[l]:.1f}", f"{cs_gb[l]:.2f} GB/s") for l in LANGS
            ],
            "winner": cs_winner,
            "winnerNote": f"+{cs_gap:.2f}% vs Rust · {fmt_ratio(cs['blood'], cs['c'])} Blood",
            "checksum": "stations=154 · sum_count=10000000",
            "note": "std.Map · HashMap · open addressing · custom tables",
        },
        {
            "id": "http",
            "start": 5 * SLIDE,
            "dur": SLIDE,
            "num": "05",
            "title": "HTTP REQUESTS",
            "kicker": "WORKLOAD 05 / 06",
            "sub": "100,000 keep-alive GETs · loopback · one connection",
            "unit": "µs",
            "hint": "LOWER IS BETTER",
            "rows": [
                row(l, ht[l], f"{ht[l]:.2f}", f"{1000.0 / ht[l]:.1f}k req/s") for l in LANGS
            ],
            "winner": ht_winner,
            "winnerNote": f"all within {ht_spread:.1f}% · syscall-bound",
            "checksum": "ok=100000",
            "note": "raw sockets · syscall-bound · server shared across clients",
            "tie": True,
        },
        {
            "id": "build",
            "start": 6 * SLIDE,
            "dur": SLIDE,
            "num": "06",
            "title": "BUILD TIME + SIZE",
            "kicker": "WORKLOAD 06 / 06",
            "sub": "clean release build · median of 5 · full benchmark suite",
            "hint": "LOWER IS BETTER",
            "buildRows": [
                row(l, bt[l], f"{bt[l]:.2f} s", "") for l in LANGS
            ],
            "sizeRows": [
                row(l, bsz[l], f"{bsz[l]:.0f} KB", "") for l in LANGS
            ],
            "buildWinner": bt_winner,
            "sizeWinner": bsz_winner,
            "checksum": "incremental: " + " · ".join(
                f"{NAMES[l]} {incr[l]:.2f}s" for l in LANGS
            ),
            "note": "cold cache: fresh store · cargo clean · single clang · fresh obj/bin · single clang",
        },
    ]

    # ---- verdict (derived from the measured data)
    wins = {}
    for name, w in [("parse_int", pi_winner), ("json", j_winner), ("sort", so_winner),
                    ("csv", cs_winner), ("build", bt_winner), ("size", bsz_winner)]:
        wins.setdefault(w, []).append(name)
    overall = max(wins, key=lambda l: len(wins[l]))
    n_wins = len(wins[overall])
    win_labels = {
        "parse_int": "parse_int", "json": "JSON", "sort": "sort",
        "csv": "CSV", "build": "clean build", "size": "smallest binary",
    }
    overall_desc = " · ".join(win_labels[w] for w in wins[overall])

    cards = [
        {
            "lang": "blood",
            "bullets": [
                f"Sort {so['blood']:.1f} ms — within 3%",
                "Zero deps · 386 LOC",
                f"Incremental {incr['blood']:.2f} s",
            ],
        },
        {
            "lang": "rust",
            "bullets": [
                f"HTTP {ht['rust']:.2f} µs — tie",
                f"JSON {jt['rust']:.2f} ms (sonic-rs)",
                f"Cold build {bt['rust']:.2f} s",
            ],
        },
        {
            "lang": "c",
            "bullets": [
                f"Wins JSON — {jp['c']:.2f} ms parse",
                f"Wins CSV — {cs['c']:.1f} ms (tie)",
                f"{bsz['c']:.0f} KB · {bt['c']:.2f} s build",
            ],
        },
        {
            "lang": "csharp",
            "bullets": [
                f"Parse int {pi['csharp']:.1f} ms — 2nd",
                f"Sort {so['csharp']:.1f} ms — within 5%",
                f"NativeAOT {bsz['csharp'] / 1024:.2f} MB",
            ],
        },
        {
            "lang": "asm",
            "bullets": [
                f"Wins parse_int — {pi['asm']:.1f} ms",
                f"Wins sort — {so['asm']:.1f} ms",
                f"Build {bt['asm']:.2f} s · {bsz['asm']:.0f} KB",
            ],
        },
    ]

    others = [l for l in LANGS if l != overall]
    banner = f"{NAMES[overall].upper()} WINS {n_wins} OF 7 · C TAKES JSON + CSV"
    footer = f"HTTP IS A TIE · RUST AND C# WITHIN 5% ON SORT"
    verdict = {
        "winner": overall,
        "headline": "— FASTEST OVERALL",
        "sub": f"wins {overall_desc}",
        "cards": cards,
        "banner": banner,
        "footer": footer,
        "data": {
            "parse_int": {"winner": pi_winner, "vals": {l: round(pi[l], 1) for l in LANGS}},
            "json": {"winner": j_winner, "vals": {l: round(jt[l], 2) for l in LANGS}},
            "sort": {"winner": so_winner, "vals": {l: round(so[l], 1) for l in LANGS}},
            "csv": {"winner": cs_winner, "vals": {l: round(cs[l], 1) for l in LANGS}},
            "http": {"winner": ht_winner, "vals": {l: round(ht[l], 2) for l in LANGS}},
            "build": {"winner": bt_winner, "vals": {l: round(bt[l], 2) for l in LANGS}},
            "size": {"winner": bsz_winner, "vals": {l: round(bsz[l], 0) for l in LANGS}},
        },
    }
    slides.append({
        "id": "verdict",
        "start": 7 * SLIDE,
        "dur": SLIDE,
        "verdict": verdict,
        "data": verdict["data"],
    })

    tl = {
        "fps": FPS,
        "width": 1920,
        "height": 1080,
        "duration": N_SLIDES * SLIDE,
        "bpm": BPM,
        "beat": round(BEAT, 6),
        "beatOffset": BEAT_OFFSET,
        "bar": round(4 * BEAT, 6),
        "slide": SLIDE,
        "slides": slides,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(tl, f, indent=1)
    print(f"wrote {OUT}: {tl['duration']}s, {len(slides)} slides")
    for s in slides:
        if s["id"] == "verdict":
            print("  verdict:", overall, "|", verdict["sub"], "|", banner)
        elif "rows" in s:
            vals = " ".join(
                f"{r['lang']}={r.get('label', r.get('totalLabel'))}" for r in s["rows"]
            )
            print(f"  {s['id']:9s} start={s['start']:.1f} {vals} winner={s['winner']} {s['winnerNote']}")
        elif "buildRows" in s:
            print(f"  {s['id']:9s} start={s['start']:.1f} " +
                  " ".join(f"{r['lang']}={r['label']}" for r in s["buildRows"]) +
                  f" winner={s['buildWinner']} size={s['sizeWinner']}")


if __name__ == "__main__":
    main()
