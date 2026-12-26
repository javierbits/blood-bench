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

DOTNET = os.path.expanduser("~/.dotnet/dotnet")
DOTNET_ENV = dict(
    ENV,
    PATH=os.path.expanduser("~/.dotnet") + ":" + ENV.get("PATH", ""),
    DOTNET_ROOT=os.path.expanduser("~/.dotnet"),
    DOTNET_CLI_TELEMETRY_OPTOUT="1",
    DOTNET_NOLOGO="1",
)
ASM_SOURCES = [
    "asm/common.S", "asm/main.S", "asm/sort.S",
    "asm/csv.S", "asm/json.S", "asm/http.S",
]

BINARIES = {
    "blood": os.path.join(ROOT, "blood", "bench"),
    "rust": os.path.join(ROOT, "rust", "target", "release", "bench"),
    "c": os.path.join(ROOT, "c", "bench"),
    "csharp": os.path.join(ROOT, "csharp", "out", "bench"),
    "asm": os.path.join(ROOT, "asm", "bench"),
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


def build_asm():
    return timed(["clang", "-O2"] + ASM_SOURCES + ["-o", "asm/bench"], cwd=ROOT)


def build_csharp_cold():
    for d in ("obj", "bin", "out"):
        shutil.rmtree(os.path.join(ROOT, "csharp", d), ignore_errors=True)
    return timed(
        [DOTNET, "publish", "-c", "Release", "-r", "linux-arm64",
         "--self-contained", "true", "-o", "out"],
        cwd=os.path.join(ROOT, "csharp"), env=DOTNET_ENV,
    )


def build_csharp_warm():
    timed(
        [DOTNET, "publish", "-c", "Release", "-r", "linux-arm64",
         "--self-contained", "true", "-o", "out"],
        cwd=os.path.join(ROOT, "csharp"), env=DOTNET_ENV,
    )


def build_csharp_incr():
    src = os.path.join(ROOT, "csharp", "Program.cs")
    os.utime(src, None)
    return timed(
        [DOTNET, "publish", "-c", "Release", "-r", "linux-arm64",
         "--self-contained", "true", "-o", "out"],
        cwd=os.path.join(ROOT, "csharp"), env=DOTNET_ENV,
    )


def main():
    runs = 5
    out = {"runs": runs, "languages": {}}
    plan = {
        "blood": ("build_blood_cold", "build_blood_incr"),
        "rust": ("build_rust_cold", "build_rust_incr"),
        "c": ("build_c", "build_c"),
        "csharp": ("build_csharp_cold", "build_csharp_incr"),
        "asm": ("build_asm", "build_asm"),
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
        elif lang == "csharp":
            build_csharp_warm()
        elif lang == "asm":
            build_asm()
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
