# Blood vs Rust vs C vs C# AOT vs ASM — common-task benchmarks

Same machine, same inputs, same algorithms where it matters, each implementation written for speed
in its language. Five workloads: integer parsing, JSON parsing + serialization, sorting, CSV
aggregation (1BRC-style), and HTTP/1.1 keep-alive requests — across five languages: Blood, Rust, C,
C# (.NET 10 NativeAOT), and hand-written AArch64 assembly.

All checksums are verified identical across the five languages on every run.

## TL;DR

Median of 5 interleaved runs (per iteration; lower is better).

| Task (per iteration) | Blood 0.0.23 | Rust 1.99 | C (Clang 18) | C# AOT 10 | ASM (AArch64) | Fastest |
|---|---:|---:|---:|---:|---:|---|
| Parse 5M decimal ints (49.4 MB) | 37.6 ms · 1.31 GB/s | 23.4 ms · 2.12 GB/s | 24.4 ms · 2.03 GB/s | 21.8 ms · 2.27 GB/s | **20.0 ms · 2.47 GB/s** | ASM (1.17× Rust, 1.22× C) |
| JSON parse, 30k objects (4.48 MB DOM) | 5.94 ms · 754 MB/s | 4.63 ms · 966 MB/s | **1.73 ms · 2588 MB/s** | 8.44 ms · 530 MB/s | 11.28 ms · 397 MB/s | C (2.7× Rust, 4.9× C#) |
| JSON serialize, same DOM | 5.08 ms · 881 MB/s | 3.36 ms · 1334 MB/s | **1.19 ms · 3767 MB/s** | 6.58 ms · 681 MB/s | 2.51 ms · 1786 MB/s | C (2.8× Rust, 5.5× C#) |
| Sort 5M random u64 | 55.4 ms · 90.3M/s | 58.6 ms · 85.3M/s | 55.9 ms · 89.5M/s | 56.2 ms · 89.0M/s | **53.6 ms · 93.4M/s** | ASM (+3.3% vs Blood) |
| CSV aggregate, 10M rows (141 MB) | 169.1 ms · 0.83 GB/s | 137.2 ms · 1.03 GB/s | **137.1 ms · 1.03 GB/s** | 174.8 ms · 0.81 GB/s | 176.2 ms · 0.80 GB/s | C (dead heat with Rust, 0.05%) |
| HTTP, 100k keep-alive GETs | 9.54 µs/req · 104.8k/s | **9.52 µs/req · 105.1k/s** | 9.55 µs/req · 104.7k/s | 9.72 µs/req · 102.9k/s | 9.55 µs/req · 104.7k/s | tie (within 2.1%) |
| Clean build, full suite (median of 5) | 1.55 s | 7.71 s | 2.41 s | 3.41 s | **0.33 s** | ASM (7.2× Rust) |
| Binary size | 514 KB | 723 KB | 137 KB | 1934 KB | **77 KB** | ASM (25× smaller than C#) |

**Read:** Hand-written assembly wins the raw scalar loops and build/size; C's SIMD JSON library
still dominates JSON; NativeAOT C# lands mid-pack on compute (fastest non-assembly `parse_int`,
slowest JSON, 1.9 MB binary); Rust and Blood stay close to C on CSV and sort. HTTP is syscall-bound
and identical in all five. Library/algorithm choice moved results far more than the language did
(see [Optimization notes](#optimization-notes)).

## Video

[![Blood vs Rust vs C vs C# AOT vs ASM benchmark video](video/out/poster.png)](video/out/blood-vs-rust-vs-c-vs-csharp-vs-asm.mp4)

**[▶ Watch the 51 s comparison video](video/out/blood-vs-rust-vs-c-vs-csharp-vs-asm.mp4)** — 1920×1080,
30 fps, **Kulakovka — Cyberpunk Music** (Pixabay, free under the Pixabay Content License), animated bars per category,
five logos, and a verdict at the end. Slides: intro → parse int → JSON → sort → CSV → HTTP →
build time + binary size → verdict. Everything in the video is generated from `results/*.json`;
the render pipeline (scene, audio trim, capture, mux) lives in [`video/`](video/README.md) and
rebuilds with `video/src/build.sh`.

## Setup

- **Machine:** 20-core Arm Linux (aarch64), 10 cores up to 3.9 GHz + 10 cores up to 2.8 GHz
  (Cortex-X925 class), 123 GB RAM, glibc 2.39, Ubuntu 24.04.
- **Blood:** `blood 0.0.23 (#2104e071, store vintage #ce5d0f30)`.
  Built with `blood build bench.main --release` (default release = `--opt 3`; Clang 18.1.3, LLD).
- **Rust:** `rustc 1.99.0`, edition 2021. `opt-level=3`, `lto="fat"`, `codegen-units=1`,
  `panic="abort"`, `RUSTFLAGS="-C target-cpu=native"`. JSON via `sonic-rs 0.5` (DOM `Value`,
  preserves key order). `serde_json` was also measured (see notes).
- **C:** Clang 18.1.3, `-O3 -march=native -flto -pthread`. JSON via vendored `yyjson 0.10.0`
  (DOM, reusable bump arenas for parse and write). Custom radix sort and open-addressing CSV table.
- **C# AOT:** `.NET SDK 10.0.405`, `dotnet publish -c Release -r linux-arm64 --self-contained true`
  with `PublishAot=true`, `OptimizationPreference=Speed`, `InvariantGlobalization=true`,
  workstation GC (`ServerGarbageCollection=false`, `ConcurrentGarbageCollection=false`),
  `StripSymbols=true`. JSON via `System.Text.Json` (`JsonDocument` + `Utf8JsonWriter` with
  `UnsafeRelaxedJsonEscaping`), custom pointer-based open-addressing CSV table, `System.Net.Sockets`
  HTTP client, unsafe pointer loops for `parse_int`/`sort`/`csv`.
- **ASM:** hand-written AArch64 assembly (`asm/common.S`, `main.S`, `sort.S`, `csv.S`, `json.S`,
  `http.S` — ~1.8k lines), assembled and linked by Clang 18.1.3 with `-O2`. Libc is used only for
  allocation, file I/O, sockets, `clock_gettime` and `printf`; every benchmark loop is hand-written
  scalar assembly (no NEON). JSON is a custom recursive-descent DOM parser + compact serializer.
- **HTTP:** one shared C server (`c/bench http_server`, `TCP_NODELAY`, fixed 13-byte body,
  `Connection: keep-alive`) and raw-socket clients in each language (`std.sys.Net`, `std::net`,
  POSIX sockets, `System.Net.Sockets`, libc sockets). Connection setup is untimed; the timed region
  is the n request/response exchanges.
- **Methodology:** every program does one untimed warmup, then `iters` timed iterations with a
  monotonic clock (`std.perf.now_ns`, `Instant`, `clock_gettime`), printing totals. The runner
  executes Blood, Rust, C, C#, and ASM back-to-back per run, 5 runs, and takes the median. Compute
  benchmarks ran unpinned (the scheduler picks idle 3.9 GHz cores); HTTP was pinned to two idle
  3.9 GHz cores (18/19) because the box is shared and scheduler placement otherwise swings loopback
  latency ±40%.
- **Corpora** (generated by `gen/gen`):
  - `ints.txt` — 5,000,000 random integers in `[0, 10^9)`, one per line, 49,443,987 bytes.
  - `json.json` — 30,000 objects `{"id","name","active","tags","meta":{"created","count"}}`,
    4,477,854 bytes in, 4,477,853 bytes compact out; ASCII plus `\"`/`\\` escapes in every 7th name.
  - `csv.csv` — 10,000,000 rows `Station;temp` with 154 station names and one-decimal temps in
    `[-100.0, 100.0]`, 141,080,964 bytes.
  - `sort` — 5,000,000 u64 generated in-process from the same xorshift64\* PRNG in all languages.
  - `http` — 100,000 sequential GETs on one persistent loopback connection.

## Results

### 1. Integer parsing (`parse_int`)

Read a file of decimal integers into memory, parse and sum them `iters=5` times.

| | min | median | per pass | throughput |
|---|---:|---:|---:|---:|
| Blood | 187.1 ms | 188.2 ms | 37.6 ms | 1.31 GB/s |
| Rust | 116.5 ms | 116.8 ms | 23.4 ms | 2.12 GB/s |
| C | 118.6 ms | 122.0 ms | 24.4 ms | 2.03 GB/s |
| C# AOT | 108.0 ms | 108.8 ms | 21.8 ms | 2.27 GB/s |
| ASM | **98.8 ms** | **99.9 ms** | **20.0 ms** | **2.47 GB/s** |

Checksum `sum=12498670388785185` (5 passes) matches everywhere. All five are scalar digit loops —
no SIMD — so this measures codegen and bounds-check overhead. The assembly loop uses a sentinel
newline so the inner digit loop needs no bounds check, and it wins by 8.2% over the next fastest.
C# NativeAOT uses the same sentinel trick with `unsafe` pointers and beats Rust and C. Rust's
`split('\n')` inner loop has no bounds checks; C uses a sentinel newline; Blood's per-line loop pays
bounds/trap checks that LLVM can't hoist.

### 2. JSON parse + serialize (`json`)

Parse the corpus into a DOM, then serialize the DOM back to compact JSON, `iters=10`, timing parse
and write separately. All five emit byte-identical output (`out_len=4477853`,
`fnv=5791834730328797935`), including object key order and escapes.

| | parse / iter | parse MB/s | write / iter | write MB/s |
|---|---:|---:|---:|---:|
| Blood (`std.json.Value`) | 5.94 ms | 754 | 5.08 ms | 881 |
| Rust (`sonic-rs Value`) | 4.63 ms | 966 | 3.36 ms | 1334 |
| C (`yyjson` DOM) | **1.73 ms** | **2588** | **1.19 ms** | **3767** |
| C# AOT (`System.Text.Json` DOM) | 8.44 ms | 530 | 6.58 ms | 681 |
| ASM (custom DOM) | 11.28 ms | 397 | 2.51 ms | 1786 |

C's yyjson is 2.7× faster than Rust's sonic-rs at parsing and 2.8× at writing, and 4.9–5.5× faster
than C#'s `System.Text.Json` DOM. The assembly writer is second only to C because it copies raw
string/number spans straight from the input, but its parser is the slowest: a two-pass recursive
descent that counts children before allocating each container. C# pays for DOM construction plus
UTF-8 validation and re-encoding; Blood's stdlib DOM sits between sonic-rs and C#.

### 3. Sorting (`sort`)

Sort 5,000,000 random u64 in place, `iters=3`. All five use the same 16-bit LSD radix sort
(4 passes, 65,536-entry count array). Checksum `hash=8108364653899506316` matches.

| | min | median | per sort | rate |
|---|---:|---:|---:|---:|
| Blood | 160.2 ms | 166.1 ms | 55.4 ms | 90.3M elem/s |
| Rust | 166.4 ms | 175.8 ms | 58.6 ms | 85.3M elem/s |
| C | 166.6 ms | 167.6 ms | 55.9 ms | 89.5M elem/s |
| C# AOT | 160.7 ms | 168.6 ms | 56.2 ms | 89.0M elem/s |
| ASM | **160.2 ms** | **160.7 ms** | **53.6 ms** | **93.4M elem/s** |

The assembly radix sort is 3.3% ahead of Blood and 4.3% ahead of C; all five are within 10% and
memory-bound here (40 MB array, 4 passes). Blood's `@overflow(wrap)` + Vec indexing compiles to a
tight loop; C# NativeAOT's pointer-based scatter matches Blood and C; Rust's bounds-checked slice
scatter is the slowest.

### 4. CSV aggregation (`csv`)

1BRC-style single-threaded scan of 10,000,000 rows: parse `Station;temp`, aggregate count/sum/min/max
per station into a hash table, `iters=3`. Checksum
`stations=154 sum_min=-154000 sum_max=154000 sum_sum=-32813 sum_count=10000000` matches.

| | min | median | per pass | throughput |
|---|---:|---:|---:|---:|
| Blood (`std.Map<str, Stats>`) | 506.4 ms | 507.2 ms | 169.1 ms | 0.83 GB/s |
| Rust (`HashMap` + fast hasher) | 410.9 ms | 411.6 ms | 137.2 ms | 1.03 GB/s |
| C (custom open addressing) | **408.8 ms** | **411.4 ms** | **137.1 ms** | **1.03 GB/s** |
| C# AOT (custom open addressing) | 523.3 ms | 524.3 ms | 174.8 ms | 0.81 GB/s |
| ASM (custom open addressing) | 526.0 ms | 528.5 ms | 176.2 ms | 0.80 GB/s |

Rust and C are in a dead heat (0.05%); Blood is 23% behind. C# and ASM both use the same
open-addressing layout as C (pointer + length keys, inline 8-byte name compare, sentinel newline)
but land ~28% behind — the per-row parse/probe sequence doesn't schedule as tightly as C's inlined
loop. Rust needed a non-default hasher (its custom Fx-style hasher replaced SipHash); C needed an
inline 8-byte name comparison instead of `memcmp` and a sentinel newline to remove bounds checks.
Blood's `std.Map` is already a SIMD-probing Swiss-table-style map with borrowed-string keys
(`ensure_str`), so it needed no data-structure work — the gap is the scan loop's bounds checks and
per-row slice/UTF-8 boundary handling.

### 5. HTTP requests (`http`)

100,000 sequential `GET /` requests on one keep-alive loopback connection against the same C server;
response is `HTTP/1.1 200 OK`, `Content-Length: 13`, body `hello, world!`. Each client parses
headers and `Content-Length` generically, handles partial reads, and buffers leftovers.

| | min | median | per request | rate |
|---|---:|---:|---:|---:|
| Blood (`std.sys.Net`) | 938.6 ms | 954.2 ms | 9.54 µs | 104.8k/s |
| Rust (`std::net::TcpStream`) | **934.2 ms** | **951.9 ms** | **9.52 µs** | **105.1k/s** |
| C (POSIX sockets) | 943.3 ms | 955.0 ms | 9.55 µs | 104.7k/s |
| C# AOT (`System.Net.Sockets`) | 946.2 ms | 972.3 ms | 9.72 µs | 102.9k/s |
| ASM (libc sockets) | 941.8 ms | 955.2 ms | 9.55 µs | 104.7k/s |

All five are within 2.1% (C# is 2.1% behind the fastest). At ~9.5 µs per round trip the cost is
kernel loopback, syscall entry, and thread wakeup — not the language. This is the expected result
for a syscall-bound task.

### 6. Build time and binary size

Clean build of the full benchmark suite (cold cache: Blood fresh `XDG_CACHE_HOME` + store,
Rust `cargo clean`, C single `clang` invocation, C# fresh `obj/`+`bin/`+`out/` with NuGet packages
cached, ASM single `clang` invocation), median of 5 runs; binary is the release artifact as built.
Measured by `scripts/build_bench.py`; raw numbers in `results/build.json`.

| | Blood 0.0.23 | Rust 1.99 | C (Clang 18) | C# AOT 10 | ASM |
|---|---:|---:|---:|---:|---:|
| Clean build (cold) | 1.55 s | 7.71 s | 2.41 s | 3.41 s | **0.33 s** |
| Incremental rebuild (touch main source) | **0.16 s** | 2.99 s | 2.25 s (no cache) | 2.86 s | 0.34 s (no cache) |
| Binary size | 514 KB | 723 KB | 137 KB | 1934 KB | **77 KB** |
| External code compiled | 0 deps (stdlib modules) | 56 crates (sonic-rs + deps) | vendored yyjson (2 files) | BCL + NativeAOT runtime (0 NuGet deps) | libc only |

ASM is the fastest clean build (single `clang` invocation, 0.33 s) and the smallest binary (77 KB).
C# NativeAOT takes 3.4 s cold / 2.9 s incremental and produces a 1.9 MB binary because the runtime
and GC are statically linked in; it's the largest artifact by 2.7× over Rust. Rust's cold build is
7.7 s — 23× ASM's — almost entirely because of the `sonic-rs` dependency tree and fat LTO. Blood
builds in 1.55 s cold and 0.16 s incremental (its object store caches every module), and its 514 KB
binary is 6.7× ASM's. C and ASM have no incremental path — a one-line change recompiles everything
(~2.3 s and ~0.34 s respectively).

## Code comparison

Short excerpts; full sources in `blood/main.blood`, `rust/src/main.rs`, `c/bench.c`,
`csharp/Program.cs`, `asm/*.S`.

### Integer parsing

```blood
// Blood: find each newline with the stdlib byte search, parse the segment
let nl: u64 = std.bytes.find_byte(b, i, n, 10)
let seg: [u8] = b[i..nl]
let v: u64 = 0
for c in seg { v = v * 10 + (c.to_u64() - 48) }
sum += v
i = nl + 1
```

```rust
// Rust: split on '\n', parse each line
for line in data.split(|&b| b == b'\n') {
    let mut num: u64 = 0;
    for &b in line {
        num = num.wrapping_mul(10).wrapping_add((b - b'0') as u64);
    }
    sum = sum.wrapping_add(num);
}
```

```c
// C: sentinel '\n' appended to the buffer removes the bounds check
while (*p != '\n') { v = v * 10 + (uint64_t)(*p - '0'); p++; }
sum += v;
p++;
```

```csharp
// C# AOT: same sentinel-newline trick with an unsafe pointer
while (p < end) {
    ulong v = 0;
    byte b;
    while ((b = *p) != (byte)'\n') { v = v * 10 + (ulong)(b - 48); p++; }
    sum += v;
    p++;
}
```

```asm
// ASM: x4 = p, x2 = end, x3 = sum
pp_inner:
        ldrb w6, [x4]
        add x4, x4, #1
        cmp w6, #10
        b.eq pp_inner_done
        sub w6, w6, #48
        mov x7, #10
        madd x5, x5, x7, x6
        b pp_inner
```

### JSON parse + serialize

```blood
let v: std.json.Value = std.json.decode_bytes<std.json.Value>(b)?
let dst: [u8] = out.slice_mut(0, cap)
let at: u64 = 0
std.Json.to_json(v, mut dst, mut at)
```

```rust
let v: Value = sonic_rs::from_slice(&data)?;
out.clear();
sonic_rs::to_writer(&mut out, &v)?;
```

```c
yyjson_doc *doc = yyjson_read_opts((char *)data, len, 0, &parse_alc, NULL);
char *out = yyjson_write_opts(doc, 0, &write_alc, &olen, NULL);
```

```csharp
using var doc = JsonDocument.Parse(data);
doc.RootElement.WriteTo(writer);   // Utf8JsonWriter, compact, UnsafeRelaxedJsonEscaping
writer.Flush();
```

```asm
// ASM: writer copies raw spans; parser builds a 32-byte node per value
wv_raw:
        ldr x0, [x19, #8]       // ptr
        ldr x1, [x19, #16]      // len
        mov x2, x20             // out
        bl copy_bytes
        mov x20, x0
```

### Sorting

```blood
// Blood: 16-bit LSD radix, 4 passes
radix_pass(work, mut tmp, 0, mut count)
radix_pass(tmp, mut work, 16, mut count)
radix_pass(work, mut tmp, 32, mut count)
radix_pass(tmp, mut work, 48, mut count)
```

```rust
// Rust: same algorithm, alternating &mut [u64] slices
for sh in (0..64).step_by(16) {
    count.fill(0);
    for &v in src.iter() { count[((v >> sh) & 0xffff) as usize] += 1; }
    // prefix sum, then scatter into dst
}
```

```c
// C: same algorithm with raw pointers
for (unsigned shift = 0; shift < 64; shift += 16) {
    memset(count, 0, 65536 * sizeof(uint32_t));
    for (size_t i = 0; i < n; i++) count[(a[i] >> shift) & 0xffff]++;
    // prefix sum, then scatter into tmp
}
```

```csharp
// C# AOT: pinned arrays + raw pointers for histogram/scatter
for (int shift = 0; shift < 64; shift += 16) {
    new Span<uint>(count, 65536).Clear();
    for (int i = 0; i < n; i++) count[(a[i] >> shift) & 0xffffUL]++;
    // prefix sum, then scatter into tmp
}
```

```asm
// ASM: scatter pass
rs_scat:
        cmp x1, x21
        b.ge rs_scat_done
        ldr x2, [x19, x1, lsl #3]
        lsr x3, x2, x23
        and x3, x3, #0xffff
        ldr w4, [x22, x3, lsl #2]
        str x2, [x20, x4, lsl #3]
        add w4, w4, #1
        str w4, [x22, x3, lsl #2]
        add x1, x1, #1
        b rs_scat
```

### CSV aggregation

```blood
// Blood: borrowed-key map upsert + in-place value update
let idx: u64 = m.ensure_str(name, Stats { count: 0, sum: 0, min: v, max: v })
let vals: [Stats] = m.values_view_mut()
let s: Stats = vals[idx]
s.count += 1; s.sum += v
if v < s.min { s.min = v }
if v > s.max { s.max = v }
vals[idx] = s
```

```rust
// Rust: HashMap with borrowed &[u8] keys and a custom fast hasher
let s = map.entry(name).or_insert(Stats { count: 0, sum: 0, min: i32::MAX, max: i32::MIN });
s.count += 1;
s.sum += v as i64;
if v < s.min { s.min = v; }
if v > s.max { s.max = v; }
```

```c
// C: custom open-addressing table keyed by (ptr,len) into the file buffer
csv_station *s = &t->slots[idx];
if (!s->ptr) { /* insert */ }
if (s->len == nlen && name_eq(s->ptr, name, nlen)) { /* update */ }
idx = (idx + 1) & mask;
```

```csharp
// C# AOT: same open-addressing layout, unmanaged slots over pinned input
Station* s = &t->Slots[idx];
if (s->Ptr == null) { /* insert */ }
if (s->Len == nlen && NameEq(s->Ptr, name, nlen)) { /* update */ }
idx = (idx + 1) & mask;
```

```asm
// ASM: hash_bytes uses the two-u64 fast path for names >= 8 bytes
        ldr x3, [x0]
        add x4, x0, x1
        ldr x4, [x4, #-8]
        ldr x5, =0x9E3779B97F4A7C15
        mul x3, x3, x5
        eor x2, x2, x3
        eor x2, x2, x2, lsr #29
        ldr x5, =0xBF58476D1CE4E5B9
        mul x2, x2, x5
        eor x2, x2, x4
```

### HTTP client

```blood
let fd = std.sys.Net.connect(std.sys.SocketAddr.localhost(port), .None)?
std.sys.Net.send(fd, reqb)?
let _got: u64 = std.sys.Net.recv_upto(fd, mut rx, 4096)?
```

```rust
let mut stream = TcpStream::connect(("127.0.0.1", port))?;
stream.set_nodelay(true)?;
stream.write_all(req)?;
let n = stream.read(&mut buf)?;
```

```c
int fd = connect_tcp(port);
send(fd, req, req_len, MSG_NOSIGNAL);
ssize_t n = recv(fd, buf, sizeof(buf), 0);
```

```csharp
using var sock = new Socket(AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp);
sock.NoDelay = true;
sock.Connect(new IPEndPoint(IPAddress.Loopback, port));
sock.Send(req, off, req.Length - off, SocketFlags.None);
int r = sock.Receive(buf, have, buf.Length - have, SocketFlags.None);
```

```asm
// ASM: libc socket/connect, then send/recv with a 4 KiB stack buffer
        mov w0, w21
        add x1, x25, x22
        mov x2, #4096
        sub x2, x2, x22
        mov x3, #0
        bl recv
```

## Optimization notes

Each language went through at least one optimization pass after the first working version. Numbers
below are from earlier sessions and corpus (not part of the final interleaved 5-run suite).

| Change | Before | After |
|---|---:|---:|
| Rust `parse_int`: per-byte branch → per-line loop | 320 ms | 116 ms |
| Rust JSON: `serde_json::Value` → `sonic-rs Value` (parse, 10 iters) | 263 ms | 44 ms |
| Rust CSV: FNV hasher → Fx-style 8-byte hasher | 519 ms | 411 ms |
| Rust sort: `sort_unstable` (pdqsort) → 16-bit radix | 188 ms | 168 ms |
| C `parse_int`: per-digit range check → sentinel newline | 146 ms | 118 ms |
| C CSV: `memchr`×2 + `memcmp` → scalar scan + inline name compare | 668 ms | 410 ms |
| C sort: 8-bit radix → 16-bit radix | 265 ms | 168 ms |
| Blood sort: std `Vec.sort_u64` (adaptive radix) → manual 16-bit radix | 227 ms | 160 ms |
| Blood hot loops: default overflow traps → `@overflow(wrap)` | 199 / 589 ms | 187 / 534 ms |
| Blood CSV: closure upsert → `ensure_str` + `values_view_mut` | 534 ms | 505 ms |
| C# JSON: default encoder (`\"` → `\u0022`, +34 KB) → `UnsafeRelaxedJsonEscaping` | checksum mismatch | 4,477,853 B match |
| C# `parse_int`/`sort`/`csv`: safe spans → `unsafe` pointers + sentinel newline | ~28–32 ms / ~60 ms / ~190 ms | 21.8 ms / 56.2 ms / 174.8 ms |
| ASM JSON parse: single scan → two-pass count (correct child arrays) | — | 11.3 ms parse / 2.5 ms write |

The big lessons:

- **Algorithm > language.** 16-bit radix beat 8-bit radix by 1.6× in C, beat pdqsort by 1.15× in
  Rust, and beat Blood's adaptive std sort by 1.42×. Radix sort won in all five once applied.
- **JSON library choice is 5–6×.** Rust's standard `serde_json` DOM parse was 263 ms/10 iters;
  `sonic-rs` was 44 ms on the same data. C's yyjson was another 2.6× faster than sonic-rs. Blood's
  `std.json.Value` sits between sonic-rs and `System.Text.Json`. The hand-written assembly DOM
  trades parse speed for a fast span-copy writer.
- **Bounds checks and branches are the main language-level cost** in scalar loops (Blood `parse_int`,
  Rust's first `parse_int`, C# without `unsafe`). SIMD and SWAR in libraries (yyjson, sonic-rs,
  Blood's `std.Map`) hide it; hand-written assembly removes it by construction.
- **Release overflow checks in Blood** are on by default and cost ~6–10% in these loops;
  `@overflow(wrap)` is the opt-out where arithmetic is provably bounded.
- **NativeAOT needs the right knobs.** `OptimizationPreference=Speed` plus `unsafe` pointer loops
  gets C# to C parity on sort/parse; `System.Text.Json`'s default encoder escapes `"` as `\u0022`
  (both slower and wrong for the byte-identical output check).

## Language / ecosystem comparison

| | Blood 0.0.23 | Rust 1.99 | C (Clang 18) | C# AOT 10 | ASM (AArch64) |
|---|---:|---:|---:|---:|---:|
| Benchmark LOC (client) | 386 | 434 | ~600 (+115 HTTP server) | 519 | ~1,770 (6 files) |
| External code | std only (0 deps) | 56 crates in `Cargo.lock` (sonic-rs + transitive) | vendored yyjson (2 files, 17.5k lines) | BCL + NativeAOT runtime (0 NuGet deps) | libc only |
| Binary size | 514 KB | 723 KB | 137 KB | 1934 KB | 77 KB |
| Clean build | 1.55 s | 7.71 s | 2.41 s | 3.41 s | 0.33 s |
| Incremental rebuild | 0.16 s | 2.99 s | 2.25 s | 2.86 s | 0.34 s |
| JSON | `std.json` built in (`Value`, `Doc`, `Cursor`, `Pull`, `@derive`) | serde / sonic-rs | needs a library (yyjson) | `System.Text.Json` built in | hand-written DOM |
| HTTP | `pkg/http` + `std.sys.Net` built in | std TCP + ecosystem (hyper/reqwest) | raw sockets / libcurl | `System.Net.Sockets` | raw sockets via libc |
| CSV / SQL / regex / etc. | first-party packages in the same repo | crates | libraries | BCL + NuGet ecosystem | none — hand-written |
| Memory model | compile-time ownership, no lifetimes, no GC | ownership + lifetimes | manual | GC (workstation, no concurrent GC) | manual |
| Maturity | early pre-alpha, unaudited crypto/TLS | mature | mature | mature | raw ISA, AArch64-only |

Blood's practical advantage here is breadth and ergonomics: the entire benchmark suite is 386 lines
with zero dependencies, including JSON, HTTP, maps, sorting, and formatted output. Rust is equally
concise once crates are chosen but pulls in a dependency tree (and its JSON speed depends entirely
on which crate you pick). C is smallest and fastest on JSON, but needed a vendored parser and
hand-written hash table, sorting, and string comparison to get there. C# AOT is the most ergonomic
to write and comes with the full BCL, but pays in binary size and JSON throughput. Assembly wins
where it's strongest — tight scalar loops and build time — at ~4× the source of the others and no
portability beyond AArch64.

## Caveats

- **Single-threaded.** No benchmark uses multiple cores. All five languages have threads/tasks; a
  parallel 1BRC or parallel sort would change the picture (especially where Blood's `std.tasks`,
  Rust's rayon, C#'s `Parallel` are available).
- **No hand-written SIMD** in the benchmark code itself. SIMD enters via libraries: yyjson (SWAR),
  sonic-rs (SIMD), Blood's `std.Map`/`find_byte`/sort internals. The assembly is deliberately scalar;
  NEON/SVE could push `parse_int`, CSV, and sort several× faster.
- **JSON is DOM-only.** Blood's tape (`std.json.Doc`) and cursor APIs, Rust typed `Deserialize`
  structs, yyjson's immutable DOM, C#'s `JsonDocument`, and the assembly two-pass DOM all have
  different cost profiles; this compares generic DOM parse + re-serialize.
- **Assembly uses libc** for allocation, file I/O, sockets, `clock_gettime` and `printf`; only the
  benchmark hot loops and the JSON parser/writer are hand-written assembly. The HTTP client's header
  parsing is byte-at-a-time.
- **C# AOT binary includes the runtime** (GC, type system, `System.Text.Json`); `StripSymbols=true`
  removes debug symbols but not the runtime. Cold build uses cached NuGet packages (like Rust's
  cached crates) with fresh `obj/`+`bin/`+`out/`.
- **HTTP is raw-socket keep-alive**, not high-level clients (`pkg/http`, reqwest, libcurl,
  `HttpClient`). The result shows the floor, which is syscall-bound; library overhead is a separate
  measurement.
- **Shared machine.** Compute benchmarks ran unpinned (median of 5, interleaved) to avoid co-tenant
  cores; HTTP was pinned to idle 3.9 GHz cores (18/19) because unpinned placement swung results
  ±40%. Min and median are both in `results/results.json`.
- **Blood is pre-alpha.** Its own README warns about compatibility and known ownership-checker
  gaps; not production guidance.

## Reproduce

```sh
cd /home/jvr0x/dev/blood-bench

# 1. corpora (already generated; deterministic)
gcc -O2 gen/gen.c -o gen/gen
./gen/gen ints 5000000 data/ints.txt
./gen/gen json 30000 data/json.json
./gen/gen csv 10000000 data/csv.csv

# 2. build
clang -O3 -march=native -flto -pthread c/bench.c c/yyjson.c -o c/bench -lm
(cd rust && RUSTFLAGS="-C target-cpu=native" cargo build --release)
(cd blood && blood build bench.main --release -o bench)
(cd csharp && ~/.dotnet/dotnet publish -c Release -r linux-arm64 --self-contained true -o out)
clang -O2 asm/common.S asm/main.S asm/sort.S asm/csv.S asm/json.S asm/http.S -o asm/bench

# 3. run (5 interleaved runs, checksum-verified; HTTP pinned to idle fast cores)
python3 scripts/run.py --runs 5 --skip-http --out results/results_compute.json
python3 scripts/run.py --runs 5 --only http --pin-client 19 --pin-server 18 --out results/results_http.json
# merge results_compute.json + results_http.json into results/results.json

# 4. build time + binary size (5 runs each)
python3 scripts/build_bench.py

# 5. video (scene frames + track trim + mux; needs playwright + ffmpeg)
cd video && ./src/build.sh
```

`scripts/run.py` fails if any checksum differs across languages or runs. Full raw output is in
`results/run_compute.log` and `results/run_http.log`; build timings in `results/run_build.log`;
merged numbers in `results/results.json`.

## Layout

```
blood-bench/
├── README.md
├── gen/gen.c              # deterministic corpus generator (ints, json, csv)
├── blood/main.blood       # Blood implementation (std only)
├── rust/src/main.rs       # Rust implementation (sonic-rs)
├── c/bench.c              # C implementation + HTTP server (yyjson vendored)
├── c/yyjson.{c,h}         # yyjson 0.10.0
├── csharp/                # C# NativeAOT implementation (System.Text.Json, custom CSV table)
├── asm/                   # hand-written AArch64 assembly (common, parse_int, sort, csv, json, http)
├── scripts/run.py         # build-agnostic runner, checksum verifier, JSON reporter
├── scripts/build_bench.py # clean/incremental build time + binary size
├── data/                  # generated corpora (gitignored; regenerate with gen/gen)
├── results/               # results.json, build.json + raw logs
└── video/                 # comparison video
    ├── render/            # canvas scene (scenes.js), timeline.json, five logos
    ├── music/             # Kulakovka — Cyberpunk Music (Pixabay) + CREDITS.md
    ├── src/               # timeline generator, track trim, frame capture, build.sh
    └── out/               # blood-vs-rust-vs-c-vs-csharp-vs-asm.mp4, poster.png, sheet.jpg
```
