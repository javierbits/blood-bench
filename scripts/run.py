#!/usr/bin/env python3
"""Run the Blood / Rust / C benchmark suite and verify cross-language checksums."""
import argparse, json, os, statistics, subprocess, sys, time, socket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ["blood", "rust", "c"]

# name, argv (without binary), primary metric field(s), checksum fields
BENCHES = [
    ("parse_int", ["parse_int", "data/ints.txt", "5"], ["ns"], ["sum"]),
    ("json", ["json", "data/json.json", "10"], ["parse_ns", "write_ns"], ["out_len", "fnv"]),
    ("sort", ["sort", "5000000", "3"], ["ns"], ["hash"]),
    ("csv", ["csv", "data/csv.csv", "3"], ["ns"], ["stations", "sum_min", "sum_max", "sum_sum", "sum_count"]),
    ("http", ["http", "18080", "100000"], ["ns"], ["ok"]),
]


def binary(lang, build_dir):
    if build_dir:
        return {
            "blood": os.path.join(ROOT, "blood", "bench"),
            "rust": os.path.join(ROOT, "rust", "target", "release", "bench"),
            "c": os.path.join(ROOT, "c", "bench"),
        }[lang]
    return {
        "blood": os.path.join(ROOT, "blood", "bench"),
        "rust": os.path.join(ROOT, "rust", "target", "release", "bench"),
        "c": os.path.join(ROOT, "c", "bench"),
    }[lang]


def parse_line(line):
    out = {}
    for tok in line.strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            try:
                out[k] = int(v)
            except ValueError:
                out[k] = v
    return out


def run_once(path, args, pin_client=0):
    t0 = time.perf_counter()
    cmd = [path] + args
    if pin_client and os.path.exists("/usr/bin/taskset"):
        cmd = ["taskset", "-c", str(pin_client)] + cmd
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
    wall = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"{path} {args} exited {p.returncode}: {p.stderr[:500]}")
    lines = [l for l in p.stdout.strip().splitlines() if l.strip()]
    if len(lines) != 1:
        raise RuntimeError(f"{path} {args} printed {len(lines)} lines: {p.stdout[:300]}")
    d = parse_line(lines[0])
    d["_wall_s"] = wall
    return d


def wait_port(port, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--out", default="results/results.json")
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-http", action="store_true")
    ap.add_argument("--pin-client", type=int, default=0)
    ap.add_argument("--pin-server", type=int, default=0)
    args = ap.parse_args()

    selected = [b for b in BENCHES if not args.only or b[0] in args.only.split(",")]
    if args.skip_http:
        selected = [b for b in selected if b[0] != "http"]

    server = None
    if any(b[0] == "http" for b in selected):
        srv = [binary("c", True), "http_server", "18080"]
        if args.pin_server and os.path.exists("/usr/bin/taskset"):
            srv = ["taskset", "-c", str(args.pin_server)] + srv
        server = subprocess.Popen(
            srv,
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        if not wait_port(18080):
            server.kill()
            raise RuntimeError("benchmark server failed to start")

    results = {}
    try:
        for name, argv, metrics, checks in selected:
            print(f"== {name}", flush=True)
            per_lang = {l: [] for l in LANGS}
            for r in range(args.runs):
                for lang in LANGS:
                    d = run_once(binary(lang, True), argv, args.pin_client)
                    per_lang[lang].append(d)
                    mstr = " ".join(f"{m}={d.get(m)}" for m in metrics)
                    print(f"  run {r+1} {lang:5s} {mstr} wall={d['_wall_s']:.3f}s", flush=True)

            # verify checksums identical across all languages and runs
            ref = None
            for lang in LANGS:
                for d in per_lang[lang]:
                    cur = tuple(d.get(c) for c in checks)
                    if ref is None:
                        ref = cur
                    elif cur != ref:
                        raise RuntimeError(f"{name}: checksum mismatch for {lang}: {cur} != {ref}")

            summary = {}
            for lang in LANGS:
                ds = per_lang[lang]
                entry = {"checks": {c: ds[0].get(c) for c in checks}, "runs": ds}
                for m in metrics:
                    vals = [d[m] for d in ds]
                    entry[m] = {
                        "min": min(vals),
                        "median": statistics.median(vals),
                        "mean": statistics.mean(vals),
                    }
                summary[lang] = entry
            results[name] = summary
            for lang in LANGS:
                s = summary[lang]
                parts = " ".join(
                    f"{m} min={s[m]['min']/1e6:.2f}ms med={s[m]['median']/1e6:.2f}ms"
                    for m in metrics
                )
                print(f"  {lang:5s} {parts}", flush=True)
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=3)
            except subprocess.TimeoutExpired:
                server.kill()

    out_path = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
