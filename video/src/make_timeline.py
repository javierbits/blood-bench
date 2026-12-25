#!/usr/bin/env python3
"""Build video/render/timeline.json from the measured benchmark results."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "video", "render", "timeline.json")

FPS = 30
BPM = 150
BEAT = 60.0 / BPM
BAR = 4 * BEAT
SLIDE = 4 * BAR  # 4 bars per slide = 6.4 s

LANGS = ["blood", "rust", "c"]
VERSIONS = {"blood": "0.0.23", "rust": "1.99", "c": "clang 18.1.3"}


def per_iter(entry, key, iters):
    return entry[key]["median"] / iters


def main():
    r = json.load(open(os.path.join(RES, "results.json")))
    b = json.load(open(os.path.join(RES, "build.json")))["languages"]

    # ---- parse_int: 5 iters of 5,000,000 ints (49,443,987 bytes)
    pi = {l: per_iter(r["parse_int"][l], "ns", 5) / 1e6 for l in LANGS}  # ms
    pi_gb = {l: 49.443987 / (pi[l] / 1000.0) / 1000.0 for l in LANGS}   # GB/s
    pi_winner = min(pi, key=pi.get)

    # ---- json: 10 iters, 30,000 objects, 4,477,854 bytes in
    jp = {l: per_iter(r["json"][l], "parse_ns", 10) / 1e6 for l in LANGS}
    jw = {l: per_iter(r["json"][l], "write_ns", 10) / 1e6 for l in LANGS}
    jt = {l: jp[l] + jw[l] for l in LANGS}
    j_winner = min(jt, key=jt.get)

    # ---- sort: 3 iters of 5,000,000 u64
    so = {l: per_iter(r["sort"][l], "ns", 3) / 1e6 for l in LANGS}
    so_winner = min(so, key=so.get)

    # ---- csv: 3 iters of 10,000,000 rows (141,080,964 bytes)
    cs = {l: per_iter(r["csv"][l], "ns", 3) / 1e6 for l in LANGS}
    cs_gb = {l: 141.080964 / (cs[l] / 1000.0) / 1000.0 for l in LANGS}
    cs_winner = min(cs, key=cs.get)

    # ---- http: 100,000 requests, µs/req
    ht = {l: per_iter(r["http"][l], "ns", 100000) / 1000.0 for l in LANGS}
    ht_winner = min(ht, key=ht.get)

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
            "id": "parse_int", "start": SLIDE, "dur": SLIDE,
            "num": "01", "title": "PARSE INT", "kicker": "WORKLOAD 01 / 06",
            "sub": "5,000,000 decimal ints · 49.4 MB · 5 passes",
            "unit": "ms", "hint": "LOWER IS BETTER",
            "rows": [
                row("blood", pi["blood"], f"{pi['blood']:.1f}", f"{pi_gb['blood']:.2f} GB/s"),
                row("rust", pi["rust"], f"{pi['rust']:.1f}", f"{pi_gb['rust']:.2f} GB/s"),
                row("c", pi["c"], f"{pi['c']:.1f}", f"{pi_gb['c']:.2f} GB/s"),
            ],
            "winner": pi_winner,
            "winnerNote": f"+{(min(v for k, v in pi.items() if k != pi_winner) / pi[pi_winner] - 1) * 100:.1f}% vs runner-up",
            "checksum": "sum=12498670388785185",
            "note": "scalar digit loops · no SIMD",
        },
        {
            "id": "json", "start": 2 * SLIDE, "dur": SLIDE,
            "num": "02", "title": "JSON", "kicker": "WORKLOAD 02 / 06",
            "sub": "30,000 objects · 4.48 MB DOM · parse + serialize",
            "unit": "ms", "hint": "LOWER IS BETTER",
            "rows": [
                {"lang": l, "parse": round(jp[l], 4), "write": round(jw[l], 4),
                 "parseLabel": f"{jp[l]:.2f}", "writeLabel": f"{jw[l]:.2f}",
                 "totalLabel": f"{jt[l]:.2f}", "ver": VERSIONS[l]} for l in LANGS
            ],
            "winner": j_winner,
            "winnerNote": f"total {jt['rust'] / jt[j_winner]:.1f}× Rust · {jt['blood'] / jt[j_winner]:.1f}× Blood",
            "checksum": "out_len=4477853 · fnv=5791834730328797935",
            "note": "Blood std.json · Rust sonic-rs · C yyjson",
        },
        {
            "id": "sort", "start": 3 * SLIDE, "dur": SLIDE,
            "num": "03", "title": "SORT", "kicker": "WORKLOAD 03 / 06",
            "sub": "5,000,000 random u64 · 16-bit LSD radix · 4 passes",
            "unit": "ms", "hint": "LOWER IS BETTER",
            "rows": [
                row("blood", so["blood"], f"{so['blood']:.1f}", f"{5.0 / (so['blood'] / 1000.0):.1f}M elem/s"),
                row("rust", so["rust"], f"{so['rust']:.1f}", f"{5.0 / (so['rust'] / 1000.0):.1f}M elem/s"),
                row("c", so["c"], f"{so['c']:.1f}", f"{5.0 / (so['c'] / 1000.0):.1f}M elem/s"),
            ],
            "winner": so_winner,
            "winnerNote": f"+{(min(v for k, v in so.items() if k != so_winner) / so[so_winner] - 1) * 100:.1f}% vs runner-up",
            "checksum": "hash=8108364653899506316",
            "note": "same radix sort algorithm in all three",
        },
        {
            "id": "csv", "start": 4 * SLIDE, "dur": SLIDE,
            "num": "04", "title": "CSV AGGREGATE", "kicker": "WORKLOAD 04 / 06",
            "sub": "10,000,000 rows · 141 MB · 154 stations · 1BRC-style",
            "unit": "ms", "hint": "LOWER IS BETTER",
            "rows": [
                row("blood", cs["blood"], f"{cs['blood']:.1f}", f"{cs_gb['blood']:.2f} GB/s"),
                row("rust", cs["rust"], f"{cs['rust']:.1f}", f"{cs_gb['rust']:.2f} GB/s"),
                row("c", cs["c"], f"{cs['c']:.1f}", f"{cs_gb['c']:.2f} GB/s"),
            ],
            "winner": cs_winner,
            "winnerNote": f"+{(min(v for k, v in cs.items() if k != cs_winner) / cs[cs_winner] - 1) * 100:.1f}% vs Rust · {cs['blood'] / cs[cs_winner]:.2f}× Blood",
            "checksum": "stations=154 · sum_count=10000000",
            "note": "hash-map aggregate: Blood std.Map · Rust HashMap+fast hash · C open addressing",
        },
        {
            "id": "http", "start": 5 * SLIDE, "dur": SLIDE,
            "num": "05", "title": "HTTP REQUESTS", "kicker": "WORKLOAD 05 / 06",
            "sub": "100,000 keep-alive GETs · loopback · one connection",
            "unit": "µs", "hint": "LOWER IS BETTER",
            "rows": [
                row("blood", ht["blood"], f"{ht['blood']:.2f}", f"{1e6 / ht['blood'] / 1000:.1f}k req/s"),
                row("rust", ht["rust"], f"{ht['rust']:.2f}", f"{1e6 / ht['rust'] / 1000:.1f}k req/s"),
                row("c", ht["c"], f"{ht['c']:.2f}", f"{1e6 / ht['c'] / 1000:.1f}k req/s"),
            ],
            "winner": ht_winner,
            "winnerNote": "all within 0.6% · syscall-bound",
            "checksum": "ok=100000",
            "note": "raw sockets · syscall-bound · server shared across clients",
            "tie": True,
        },
        {
            "id": "build", "start": 6 * SLIDE, "dur": SLIDE,
            "num": "06", "title": "BUILD TIME + SIZE", "kicker": "WORKLOAD 06 / 06",
            "sub": "clean release build · median of 5 · full benchmark suite",
            "hint": "LOWER IS BETTER",
            "buildRows": [
                row("blood", bt["blood"], f"{bt['blood']:.2f} s", ""),
                row("rust", bt["rust"], f"{bt['rust']:.2f} s", ""),
                row("c", bt["c"], f"{bt['c']:.2f} s", ""),
            ],
            "sizeRows": [
                row("blood", bsz["blood"], f"{bsz['blood']:.0f} KB", ""),
                row("rust", bsz["rust"], f"{bsz['rust']:.0f} KB", ""),
                row("c", bsz["c"], f"{bsz['c']:.0f} KB", ""),
            ],
            "buildWinner": bt_winner,
            "sizeWinner": bsz_winner,
            "checksum": f"incremental: Blood {incr['blood']:.2f}s · Rust {incr['rust']:.2f}s · C {incr['c']:.2f}s",
            "note": "cold cache: Blood fresh store · Rust cargo clean · C single clang call",
        },
        {
            "id": "verdict", "start": 7 * SLIDE, "dur": SLIDE,
            "data": {
                "parse_int": {"winner": pi_winner, "vals": {l: round(pi[l], 1) for l in LANGS}},
                "json": {"winner": j_winner, "vals": {l: round(jt[l], 2) for l in LANGS}},
                "sort": {"winner": so_winner, "vals": {l: round(so[l], 1) for l in LANGS}},
                "csv": {"winner": cs_winner, "vals": {l: round(cs[l], 1) for l in LANGS}},
                "http": {"winner": ht_winner, "vals": {l: round(ht[l], 2) for l in LANGS}},
                "build": {"winner": bt_winner, "vals": {l: round(bt[l], 2) for l in LANGS}},
                "size": {"winner": bsz_winner, "vals": {l: round(bsz[l], 0) for l in LANGS}},
            },
        },
    ]

    tl = {
        "fps": FPS, "width": 1920, "height": 1080,
        "duration": round(len(slides) * SLIDE, 3),
        "bpm": BPM, "beat": round(BEAT, 4), "bar": round(BAR, 4), "slide": round(SLIDE, 4),
        "slides": slides,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(tl, f, indent=1)
    print(f"wrote {OUT}: {tl['duration']}s, {len(slides)} slides")
    for s in slides:
        if s["id"] == "verdict":
            continue
        if s["id"] == "intro":
            print("  intro", s["start"])
            continue
        if s["id"] == "build":
            print(f"  {s['id']:9s} start={s['start']:.1f} build={[ (r['lang'], r['label']) for r in s['buildRows'] ]} size={[ (r['lang'], r['label']) for r in s['sizeRows'] ]}")
        elif s["id"] == "json":
            print(f"  {s['id']:9s} start={s['start']:.1f} " + " ".join(f"{r['lang']}={r['parseLabel']}+{r['writeLabel']}" for r in s["rows"]) + f" winner={s['winner']} {s['winnerNote']}")
        else:
            print(f"  {s['id']:9s} start={s['start']:.1f} " + " ".join(f"{r['lang']}={r['label']}" for r in s["rows"]) + f" winner={s['winner']} {s['winnerNote']}")


if __name__ == "__main__":
    main()
