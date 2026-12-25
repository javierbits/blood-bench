use sonic_rs::Value;
use std::collections::HashMap;
use std::fs;
use std::hash::{BuildHasherDefault, Hasher};
use std::hint::black_box;
use std::io::{Read, Write};
use std::net::TcpStream;
use std::time::Instant;

const FNV_OFFSET: u64 = 0xcbf29ce484222325;
const FNV_PRIME: u64 = 0x100000001b3;

fn fnv1a64(bytes: &[u8]) -> u64 {
    let mut h = FNV_OFFSET;
    for &b in bytes {
        h ^= b as u64;
        h = h.wrapping_mul(FNV_PRIME);
    }
    h
}

// ---------------------------------------------------------------------------
// parse_int
// ---------------------------------------------------------------------------

fn parse_int_pass(data: &[u8]) -> u64 {
    let mut sum: u64 = 0;
    for line in data.split(|&b| b == b'\n') {
        let mut num: u64 = 0;
        for &b in line {
            num = num.wrapping_mul(10).wrapping_add((b - b'0') as u64);
        }
        sum = sum.wrapping_add(num);
    }
    sum
}

fn cmd_parse_int(path: &str, iters: u64) {
    let data = fs::read(path).expect("read ints file");
    black_box(parse_int_pass(&data));
    let mut total_ns: u64 = 0;
    let mut sum: u64 = 0;
    for _ in 0..iters {
        let t0 = Instant::now();
        let s = parse_int_pass(&data);
        total_ns = total_ns.wrapping_add(t0.elapsed().as_nanos() as u64);
        sum = sum.wrapping_add(s);
        black_box(sum);
    }
    println!("parse_int iters={} ns={} sum={}", iters, total_ns, sum);
}

// ---------------------------------------------------------------------------
// json
// ---------------------------------------------------------------------------

fn cmd_json(path: &str, iters: u64) {
    let data = fs::read(path).expect("read json file");
    let mut out: Vec<u8> = Vec::with_capacity(data.len() * 2 + 1);

    // Untimed warmup.
    {
        let v: Value = sonic_rs::from_slice(&data).expect("parse json");
        out.clear();
        sonic_rs::to_writer(&mut out, &v).expect("write json");
    }

    let mut parse_ns: u64 = 0;
    let mut write_ns: u64 = 0;
    for _ in 0..iters {
        let t0 = Instant::now();
        let v: Value = sonic_rs::from_slice(&data).expect("parse json");
        let t1 = Instant::now();
        out.clear();
        let t2 = Instant::now();
        sonic_rs::to_writer(&mut out, &v).expect("write json");
        let t3 = Instant::now();
        parse_ns = parse_ns.wrapping_add((t1 - t0).as_nanos() as u64);
        write_ns = write_ns.wrapping_add((t3 - t2).as_nanos() as u64);
        drop(v);
    }

    let hash = fnv1a64(&out);
    println!(
        "json iters={} parse_ns={} write_ns={} out_len={} fnv={}",
        iters,
        parse_ns,
        write_ns,
        out.len(),
        hash
    );
}

// ---------------------------------------------------------------------------
// sort
// ---------------------------------------------------------------------------

struct Rng {
    state: u64,
}

impl Rng {
    fn new() -> Self {
        Rng {
            state: 0x9E3779B97F4A7C15,
        }
    }

    #[inline]
    fn next(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
}

fn radix16(a: &mut [u64], tmp: &mut [u64], count: &mut [u32]) {
    let mut src: &mut [u64] = a;
    let mut dst: &mut [u64] = tmp;
    for sh in (0..64).step_by(16) {
        count.fill(0);
        for &v in src.iter() {
            count[((v >> sh) & 0xffff) as usize] += 1;
        }
        let mut sum = 0u32;
        for c in count.iter_mut() {
            let n = *c;
            *c = sum;
            sum += n;
        }
        for &v in src.iter() {
            let d = ((v >> sh) & 0xffff) as usize;
            dst[count[d] as usize] = v;
            count[d] += 1;
        }
        std::mem::swap(&mut src, &mut dst);
    }
}

fn cmd_sort(n: u64, iters: u64) {
    let n = n as usize;
    let mut rng = Rng::new();
    let mut original = Vec::with_capacity(n);
    for _ in 0..n {
        original.push(rng.next());
    }

    let mut work = original.clone();
    let mut tmp = vec![0u64; n];
    let mut count = vec![0u32; 65536];

    // Untimed warmup.
    {
        let mut w = original.clone();
        let mut t = vec![0u64; n];
        radix16(&mut w, &mut t, &mut count);
        black_box(&w);
    }

    let mut total_ns: u64 = 0;
    for _ in 0..iters {
        work.copy_from_slice(&original);
        let t0 = Instant::now();
        radix16(&mut work, &mut tmp, &mut count);
        total_ns = total_ns.wrapping_add(t0.elapsed().as_nanos() as u64);
        black_box(&work);
    }

    let mut h = FNV_OFFSET;
    for &x in &work {
        for b in x.to_le_bytes() {
            h ^= b as u64;
            h = h.wrapping_mul(FNV_PRIME);
        }
    }
    println!("sort iters={} ns={} hash={}", iters, total_ns, h);
}

// ---------------------------------------------------------------------------
// csv
// ---------------------------------------------------------------------------

#[derive(Default)]
struct FnvHasher(u64);

impl Hasher for FnvHasher {
    #[inline]
    fn finish(&self) -> u64 {
        self.0
    }

    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        let mut h = self.0;
        let mut chunks = bytes.chunks_exact(8);
        for c in &mut chunks {
            let v = u64::from_le_bytes(c.try_into().unwrap());
            h = (h.rotate_left(5) ^ v).wrapping_mul(0x517cc1b727220a95);
        }
        for &b in chunks.remainder() {
            h = (h.rotate_left(5) ^ b as u64).wrapping_mul(0x517cc1b727220a95);
        }
        self.0 = h;
    }
}

type FnvBuildHasher = BuildHasherDefault<FnvHasher>;

struct Stats {
    count: u64,
    sum: i64,
    min: i32,
    max: i32,
}

fn csv_pass<'a>(data: &'a [u8], map: &mut HashMap<&'a [u8], Stats, FnvBuildHasher>) {
    let n = data.len();
    let mut i = 0usize;
    while i < n {
        let name_start = i;
        while i < n && data[i] != b';' {
            i += 1;
        }
        let name = &data[name_start..i];
        i += 1; // skip ';'

        let mut neg = false;
        if i < n && data[i] == b'-' {
            neg = true;
            i += 1;
        }
        let mut v: i32 = 0;
        while i < n && data[i] != b'.' {
            v = v * 10 + (data[i] - b'0') as i32;
            i += 1;
        }
        i += 1; // skip '.'
        v = v * 10 + (data[i] - b'0') as i32;
        i += 1;
        if neg {
            v = -v;
        }
        while i < n && data[i] != b'\n' {
            i += 1;
        }
        if i < n {
            i += 1; // skip '\n'
        }

        let s = map.entry(name).or_insert(Stats {
            count: 0,
            sum: 0,
            min: i32::MAX,
            max: i32::MIN,
        });
        s.count += 1;
        s.sum += v as i64;
        if v < s.min {
            s.min = v;
        }
        if v > s.max {
            s.max = v;
        }
    }
}

fn cmd_csv(path: &str, iters: u64) {
    let data = fs::read(path).expect("read csv file");
    let mut map: HashMap<&[u8], Stats, FnvBuildHasher> =
        HashMap::with_capacity_and_hasher(256, FnvBuildHasher::default());

    // Untimed warmup.
    csv_pass(&data, &mut map);

    let mut total_ns: u64 = 0;
    for _ in 0..iters {
        map.clear();
        let t0 = Instant::now();
        csv_pass(&data, &mut map);
        total_ns = total_ns.wrapping_add(t0.elapsed().as_nanos() as u64);
    }

    let stations = map.len();
    let mut sum_min: i64 = 0;
    let mut sum_max: i64 = 0;
    let mut sum_sum: i64 = 0;
    let mut sum_count: u64 = 0;
    for s in map.values() {
        sum_min += s.min as i64;
        sum_max += s.max as i64;
        sum_sum += s.sum;
        sum_count += s.count;
    }
    println!(
        "csv iters={} ns={} stations={} sum_min={} sum_max={} sum_sum={} sum_count={}",
        iters, total_ns, stations, sum_min, sum_max, sum_sum, sum_count
    );
}

// ---------------------------------------------------------------------------
// http
// ---------------------------------------------------------------------------

fn find_sub(hay: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.len() > hay.len() {
        return None;
    }
    hay.windows(needle.len()).position(|w| w == needle)
}

fn parse_content_length(hdr: &[u8]) -> Option<usize> {
    const PREFIX: &[u8] = b"content-length:";
    let mut i = 0usize;
    while i < hdr.len() {
        let line_start = i;
        let mut j = i;
        while j + 1 < hdr.len() && !(hdr[j] == b'\r' && hdr[j + 1] == b'\n') {
            j += 1;
        }
        let line = &hdr[line_start..j];
        if line.len() >= PREFIX.len() && line[..PREFIX.len()].eq_ignore_ascii_case(PREFIX) {
            let mut v: usize = 0;
            let mut k = PREFIX.len();
            while k < line.len() {
                let b = line[k];
                if b.is_ascii_digit() {
                    v = v * 10 + (b - b'0') as usize;
                } else if b != b' ' && b != b'\t' {
                    break;
                }
                k += 1;
            }
            return Some(v);
        }
        i = j + 2;
    }
    None
}

fn cmd_http(port: u16, n: u64) {
    let mut stream = TcpStream::connect(("127.0.0.1", port)).expect("connect");
    stream.set_nodelay(true).expect("set_nodelay");
    let req = b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n";
    let mut buf = [0u8; 4096];
    let mut start = 0usize;
    let mut end = 0usize;
    let mut ok: u64 = 0;

    let t0 = Instant::now();
    'outer: for _ in 0..n {
        if stream.write_all(req).is_err() {
            break;
        }
        loop {
            if let Some(rel) = find_sub(&buf[start..end], b"\r\n\r\n") {
                let hdr_end = start + rel + 4;
                match parse_content_length(&buf[start..hdr_end]) {
                    Some(cl) => {
                        if end - hdr_end >= cl {
                            start = hdr_end + cl;
                            if start == end {
                                start = 0;
                                end = 0;
                            }
                            ok += 1;
                            break;
                        }
                    }
                    None => break 'outer,
                }
            }
            if end == buf.len() {
                if start > 0 {
                    buf.copy_within(start..end, 0);
                    end -= start;
                    start = 0;
                } else {
                    break 'outer;
                }
            }
            match stream.read(&mut buf[end..]) {
                Ok(0) => break 'outer,
                Ok(k) => end += k,
                Err(_) => break 'outer,
            }
        }
    }
    let ns = t0.elapsed().as_nanos() as u64;
    println!("http n={} ns={} ok={}", n, ns, ok);
}

// ---------------------------------------------------------------------------

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: bench <parse_int|json|sort|csv|http> ...");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "parse_int" => {
            let path = &args[2];
            let iters: u64 = args[3].parse().unwrap();
            cmd_parse_int(path, iters);
        }
        "json" => {
            let path = &args[2];
            let iters: u64 = args[3].parse().unwrap();
            cmd_json(path, iters);
        }
        "sort" => {
            let n: u64 = args[2].parse().unwrap();
            let iters: u64 = args[3].parse().unwrap();
            cmd_sort(n, iters);
        }
        "csv" => {
            let path = &args[2];
            let iters: u64 = args[3].parse().unwrap();
            cmd_csv(path, iters);
        }
        "http" => {
            let port: u16 = args[2].parse().unwrap();
            let n: u64 = args[3].parse().unwrap();
            cmd_http(port, n);
        }
        other => {
            eprintln!("unknown subcommand: {}", other);
            std::process::exit(2);
        }
    }
}
