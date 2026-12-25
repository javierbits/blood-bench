#!/usr/bin/env python3
"""Measure clean (cold) and incremental build time + binary size for each language.

Cold = no compiler cache/artifacts for the project (Blood: fresh cache + store;
Rust: cargo clean; C: single clang invocation, nothing cached).
Incremental = touch the main source file and rebuild with caches warm.
"""
import json, os, shutil, statistics, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOOD = os.path.expanduser("~/.blood/bin/blood")
ENV = dict(os.environ)
ENV["PATH"] = os.path.expanduser("~/.blood/bin") + ":" + ENV.get("PATH", "")
RUST_ENV = dict(ENV, RUSTFLAGS="-C target-cpu=native")

BINARIES = {
    "blood": os.path.join(ROOT, "blood", "bench"),
    "rust": os.path.join(ROOT, "rust", "target", "release", "bench"),
    "c": os.path.join(ROOT, "c", "bench"),
}


def timed(cmd, cwd, env=ENV):
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{p.stderr[-2000:]}")
    return dt


def build_blood_cold():
    tmp = tempfile.mkdtemp(prefix="blood-cold-")
    try:
        cache = os.path.join(tmp, "cache")
        db = os.path.join(tmp, "db")
        out = os.path.join(tmp, "bench")
        return timed(
            [BLOOD, "build", "bench.main", "--release", "--db", db, "-o", out],
            cwd=os.path.join(ROOT, "blood"),
            env=dict(ENV, XDG_CACHE_HOME=cache),
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_blood_warm():
    # Make sure the default store is populated first.
    timed([BLOOD, "build", "bench.main", "--release", "-o", BINARIES["blood"]],
          cwd=os.path.join(ROOT, "blood"))
    return timed([BLOOD, "build", "bench.main", "--release", "-o", BINARIES["blood"]],
                 cwd=os.path.join(ROOT, "blood"))


def build_blood_incr():
    src = os.path.join(ROOT, "blood", "main.blood")
    os.utime(src, None)
    return timed([BLOOD, "build", "bench.main", "--release", "-o", BINARIES["blood"]],
                 cwd=os.path.join(ROOT, "blood"))


def build_rust_cold():
    timed(["cargo", "clean"], cwd=os.path.join(ROOT, "rust"), env=RUST_ENV)
    return timed(["cargo", "build", "--release"], cwd=os.path.join(ROOT, "rust"), env=RUST_ENV)


def build_rust_incr():
    src = os.path.join(ROOT, "rust", "src", "main.rs")
    os.utime(src, None)
    return timed(["cargo", "build", "--release"], cwd=os.path.join(ROOT, "rust"), env=RUST_ENV)


def build_c():
    return timed(
        ["clang", "-O3", "-march=native", "-flto", "-pthread",
         "c/bench.c", "c/yyjson.c", "-o", "c/bench", "-lm"],
        cwd=ROOT,
    )


def main():
    runs = 5
    out = {"runs": runs, "languages": {}}
    plan = {
        "blood": ("build_blood_cold", "build_blood_incr"),
        "rust": ("build_rust_cold", "build_rust_incr"),
        "c": ("build_c", "build_c"),
    }
    for lang, (cold_fn, incr_fn) in plan.items():
        print(f"== {lang}", flush=True)
        cold, incr = [], []
        for r in range(runs):
            cold.append(eval(cold_fn + "()"))
            print(f"  cold {r+1}: {cold[-1]:.3f}s", flush=True)
        # warm default build so incremental measurement starts from a full cache
        if lang == "blood":
            build_blood_warm()
        elif lang == "rust":
            timed(["cargo", "build", "--release"], cwd=os.path.join(ROOT, "rust"), env=RUST_ENV)
        for r in range(runs):
            incr.append(eval(incr_fn + "()"))
            print(f"  incr {r+1}: {incr[-1]:.3f}s", flush=True)
        size = os.path.getsize(BINARIES[lang])
        out["languages"][lang] = {
            "cold_s": cold,
            "cold_median_s": statistics.median(cold),
            "incremental_s": incr,
            "incremental_median_s": statistics.median(incr),
            "binary_bytes": size,
            "binary_kb": round(size / 1024, 1),
        }
    path = os.path.join(ROOT, "results", "build.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
