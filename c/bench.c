// C benchmark binary for blood-bench.
// Build: clang -O3 -march=native -flto -pthread c/bench.c c/yyjson.c -o c/bench -lm
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <pthread.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "yyjson.h"

// ---------------------------------------------------------------------------
// Utilities
// ---------------------------------------------------------------------------

static inline uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static inline uint64_t fnv1a_update(uint64_t h, const void *data, size_t len) {
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < len; i++) {
        h ^= p[i];
        h *= 0x100000001b3ULL;
    }
    return h;
}

#define FNV_OFFSET 0xcbf29ce484222325ULL

static uint8_t *read_file(const char *path, size_t *out_len) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) { perror(path); return NULL; }
    struct stat st;
    if (fstat(fd, &st) != 0) { perror("fstat"); close(fd); return NULL; }
    size_t len = (size_t)st.st_size;
    // Extra byte so callers may append a sentinel if needed.
    uint8_t *buf = (uint8_t *)malloc(len + 1);
    if (!buf) { fprintf(stderr, "out of memory\n"); close(fd); return NULL; }
    size_t off = 0;
    while (off < len) {
        ssize_t r = read(fd, buf + off, len - off);
        if (r < 0) { if (errno == EINTR) continue; perror("read"); free(buf); close(fd); return NULL; }
        if (r == 0) break;
        off += (size_t)r;
    }
    close(fd);
    buf[off] = 0;
    *out_len = off;
    return buf;
}

static uint64_t parse_u64_arg(const char *s) {
    char *end = NULL;
    unsigned long long v = strtoull(s, &end, 10);
    if (!end || *end != '\0') { fprintf(stderr, "invalid integer: %s\n", s); exit(2); }
    return (uint64_t)v;
}

// ---------------------------------------------------------------------------
// 1) parse_int
// ---------------------------------------------------------------------------

static int cmd_parse_int(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: parse_int <file> <iters>\n"); return 2; }
    size_t len;
    uint8_t *data = read_file(argv[2], &len);
    if (!data) return 1;
    uint64_t iters = parse_u64_arg(argv[3]);
    // Sentinel newline so the inner digit loop needs no bounds check.
    uint8_t *grown = (uint8_t *)realloc(data, len + 1);
    if (!grown) { free(data); fprintf(stderr, "out of memory\n"); return 1; }
    data = grown;
    data[len] = '\n';

    // Warmup once untimed.
    uint64_t sum = 0;
    {
        const uint8_t *p = data, *end = data + len;
        while (p < end) {
            uint64_t v = 0;
            while (*p != '\n') { v = v * 10 + (uint64_t)(*p - '0'); p++; }
            sum += v;
            p++;
        }
    }
    sum = 0;

    uint64_t t0 = now_ns();
    for (uint64_t it = 0; it < iters; it++) {
        const uint8_t *p = data, *end = data + len;
        while (p < end) {
            uint64_t v = 0;
            while (*p != '\n') { v = v * 10 + (uint64_t)(*p - '0'); p++; }
            sum += v;
            p++;
        }
    }
    uint64_t t1 = now_ns();

    printf("parse_int iters=%llu ns=%llu sum=%llu\n",
           (unsigned long long)iters, (unsigned long long)(t1 - t0),
           (unsigned long long)sum);
    free(data);
    return 0;
}

// ---------------------------------------------------------------------------
// Reusable bump arena for yyjson
// ---------------------------------------------------------------------------

typedef struct {
    uint8_t *base;
    size_t cap;
    size_t off;
} bump_arena;

static inline size_t bump_align(size_t n) { return (n + 15) & ~(size_t)15; }

static void *bump_malloc(void *ctx, size_t size) {
    bump_arena *a = (bump_arena *)ctx;
    size_t need = bump_align(size ? size : 1);
    if (need > a->cap - a->off) return NULL;
    void *p = a->base + a->off;
    a->off += need;
    return p;
}

static void *bump_realloc(void *ctx, void *ptr, size_t old_size, size_t size) {
    bump_arena *a = (bump_arena *)ctx;
    if (!ptr) return bump_malloc(ctx, size);
    size_t need = bump_align(size ? size : 1);
    uint8_t *p = (uint8_t *)ptr;
    // Most recent allocation: extend in place when possible.
    if (p >= a->base && p <= a->base + a->cap &&
        (size_t)(p - a->base) + bump_align(old_size ? old_size : 1) == a->off) {
        size_t start = (size_t)(p - a->base);
        if (need <= a->cap - start) {
            a->off = start + need;
            return ptr;
        }
    }
    void *np = bump_malloc(ctx, size);
    if (!np) return NULL;
    size_t copy = old_size < size ? old_size : size;
    if (copy) memcpy(np, ptr, copy);
    return np;
}

static void bump_free(void *ctx, void *ptr) {
    (void)ctx;
    (void)ptr;
}

static void bump_init(bump_arena *a, size_t cap) {
    a->base = (uint8_t *)malloc(cap);
    if (!a->base) { fprintf(stderr, "out of memory\n"); exit(1); }
    a->cap = cap;
    a->off = 0;
}

static inline void bump_reset(bump_arena *a) { a->off = 0; }

static yyjson_alc bump_alc(bump_arena *a) {
    yyjson_alc alc;
    alc.malloc = bump_malloc;
    alc.realloc = bump_realloc;
    alc.free = bump_free;
    alc.ctx = a;
    return alc;
}

// ---------------------------------------------------------------------------
// 2) json
// ---------------------------------------------------------------------------

static int cmd_json(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: json <file> <iters>\n"); return 2; }
    size_t len;
    uint8_t *data = read_file(argv[2], &len);
    if (!data) return 1;
    uint64_t iters = parse_u64_arg(argv[3]);

    size_t parse_cap = len * 8 + (1u << 16);
    size_t write_cap = len * 4 + (1u << 20);
    bump_arena parse_arena, write_arena;
    bump_init(&parse_arena, parse_cap);
    bump_init(&write_arena, write_cap);
    yyjson_alc parse_alc = bump_alc(&parse_arena);
    yyjson_alc write_alc = bump_alc(&write_arena);

    uint64_t parse_ns = 0, write_ns = 0;
    size_t out_len = 0;
    uint64_t out_fnv = FNV_OFFSET;

    // it = -1 is the untimed warmup.
    for (int64_t it = -1; it < (int64_t)iters; it++) {
        bump_reset(&parse_arena);
        bump_reset(&write_arena);

        uint64_t t0 = now_ns();
        yyjson_doc *doc = yyjson_read_opts((char *)data, len, 0, &parse_alc, NULL);
        uint64_t t1 = now_ns();
        if (!doc) {
            fprintf(stderr, "yyjson parse failed\n");
            return 1;
        }
        size_t olen = 0;
        char *out = yyjson_write_opts(doc, 0, &write_alc, &olen, NULL);
        uint64_t t2 = now_ns();
        if (!out) {
            fprintf(stderr, "yyjson write failed\n");
            return 1;
        }
        if (it >= 0) {
            parse_ns += t1 - t0;
            write_ns += t2 - t1;
        }
        if (it == (int64_t)iters - 1) {
            out_len = olen;
            out_fnv = fnv1a_update(FNV_OFFSET, out, olen);
        }
        yyjson_doc_free(doc);
    }

    printf("json iters=%llu parse_ns=%llu write_ns=%llu out_len=%zu fnv=%llu\n",
           (unsigned long long)iters, (unsigned long long)parse_ns,
           (unsigned long long)write_ns, out_len, (unsigned long long)out_fnv);

    free(parse_arena.base);
    free(write_arena.base);
    free(data);
    return 0;
}

// ---------------------------------------------------------------------------
// 3) sort (LSD radix, 8-bit digits)
// ---------------------------------------------------------------------------

static inline uint64_t xorshift_next(uint64_t *state) {
    uint64_t x = *state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *state = x;
    return x * 0x2545F4914F6CDD1DULL;
}

static void radix_sort_u64(uint64_t *restrict a, uint64_t *restrict tmp,
                           size_t n, uint32_t *restrict count) {
    for (unsigned shift = 0; shift < 64; shift += 16) {
        memset(count, 0, 65536 * sizeof(uint32_t));
        for (size_t i = 0; i < n; i++) count[(a[i] >> shift) & 0xffff]++;
        uint32_t sum = 0;
        for (uint32_t d = 0; d < 65536; d++) {
            uint32_t c = count[d];
            count[d] = sum;
            sum += c;
        }
        for (size_t i = 0; i < n; i++) {
            uint64_t v = a[i];
            tmp[count[(v >> shift) & 0xffff]++] = v;
        }
        uint64_t *t = a; a = tmp; tmp = t;
    }
}

static int cmd_sort(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: sort <n> <iters>\n"); return 2; }
    uint64_t n = parse_u64_arg(argv[2]);
    uint64_t iters = parse_u64_arg(argv[3]);

    size_t bytes = (size_t)n * sizeof(uint64_t);
    uint64_t *orig = (uint64_t *)malloc(bytes ? bytes : 1);
    uint64_t *work = (uint64_t *)malloc(bytes ? bytes : 1);
    uint64_t *tmp = (uint64_t *)malloc(bytes ? bytes : 1);
    uint32_t *count = (uint32_t *)malloc(65536 * sizeof(uint32_t));
    if (!orig || !work || !tmp || !count) { fprintf(stderr, "out of memory\n"); return 1; }

    uint64_t state = 0x9E3779B97F4A7C15ULL;
    for (uint64_t i = 0; i < n; i++) orig[i] = xorshift_next(&state);

    uint64_t total_ns = 0;
    for (uint64_t it = 0; it < iters; it++) {
        if (bytes) memcpy(work, orig, bytes);
        uint64_t t0 = now_ns();
        radix_sort_u64(work, tmp, (size_t)n, count);
        uint64_t t1 = now_ns();
        total_ns += t1 - t0;
    }

    // 8 passes: result is back in `work`. Hash little-endian u64 bytes.
    uint64_t hash = fnv1a_update(FNV_OFFSET, work, bytes);
    printf("sort iters=%llu ns=%llu hash=%llu\n",
           (unsigned long long)iters, (unsigned long long)total_ns,
           (unsigned long long)hash);

    free(orig); free(work); free(tmp); free(count);
    return 0;
}

// ---------------------------------------------------------------------------
// 4) csv
// ---------------------------------------------------------------------------

typedef struct {
    const uint8_t *ptr;
    uint32_t len;
    uint64_t count;
    int64_t sum;
    int32_t min;
    int32_t max;
} csv_station;

typedef struct {
    csv_station *slots;
    size_t cap;
    size_t used;
} csv_table;

static inline uint64_t hash_bytes(const uint8_t *p, size_t len) {
    uint64_t h = 0x9E3779B97F4A7C15ULL ^ (uint64_t)len;
    if (len >= 8) {
        uint64_t a, b;
        memcpy(&a, p, 8);
        memcpy(&b, p + len - 8, 8);
        h ^= a * 0x9E3779B97F4A7C15ULL;
        h = (h ^ (h >> 29)) * 0xBF58476D1CE4E5B9ULL;
        h ^= b;
    } else {
        for (size_t i = 0; i < len; i++) h = (h ^ p[i]) * 0x100000001b3ULL;
    }
    h ^= h >> 32;
    h *= 0xD6E8FEB86659FD93ULL;
    h ^= h >> 32;
    return h;
}

static void csv_table_init(csv_table *t) {
    t->cap = 1024;
    t->used = 0;
    t->slots = (csv_station *)calloc(t->cap, sizeof(csv_station));
    if (!t->slots) { fprintf(stderr, "out of memory\n"); exit(1); }
}

static void csv_table_reset(csv_table *t) {
    memset(t->slots, 0, t->cap * sizeof(csv_station));
    t->used = 0;
}

static void csv_table_grow(csv_table *t) {
    size_t old_cap = t->cap;
    csv_station *old = t->slots;
    t->cap = old_cap * 2;
    t->slots = (csv_station *)calloc(t->cap, sizeof(csv_station));
    if (!t->slots) { fprintf(stderr, "out of memory\n"); exit(1); }
    size_t mask = t->cap - 1;
    for (size_t i = 0; i < old_cap; i++) {
        if (!old[i].ptr) continue;
        size_t idx = (size_t)hash_bytes(old[i].ptr, old[i].len) & mask;
        while (t->slots[idx].ptr) idx = (idx + 1) & mask;
        t->slots[idx] = old[i];
    }
    free(old);
}

static inline bool name_eq(const uint8_t *a, const uint8_t *b, uint32_t n) {
    if (n >= 8) {
        uint64_t a0, b0, a1, b1;
        memcpy(&a0, a, 8); memcpy(&b0, b, 8);
        memcpy(&a1, a + n - 8, 8); memcpy(&b1, b + n - 8, 8);
        return ((a0 ^ b0) | (a1 ^ b1)) == 0;
    }
    for (uint32_t i = 0; i < n; i++) if (a[i] != b[i]) return false;
    return true;
}

static inline csv_station *csv_table_get_or_add(csv_table *t,
                                                const uint8_t *name, uint32_t nlen,
                                                int32_t val) {
    if ((t->used + 1) * 10 >= t->cap * 7) csv_table_grow(t);
    size_t mask = t->cap - 1;
    size_t idx = (size_t)hash_bytes(name, nlen) & mask;
    for (;;) {
        csv_station *s = &t->slots[idx];
        if (!s->ptr) {
            s->ptr = name;
            s->len = nlen;
            s->count = 1;
            s->sum = val;
            s->min = val;
            s->max = val;
            t->used++;
            return s;
        }
        if (s->len == nlen && name_eq(s->ptr, name, nlen)) {
            s->count++;
            s->sum += val;
            if (val < s->min) s->min = val;
            if (val > s->max) s->max = val;
            return s;
        }
        idx = (idx + 1) & mask;
    }
}

static void csv_scan(const uint8_t *data, size_t len, csv_table *t) {
    const uint8_t *p = data, *end = data + len;
    while (p < end) {
        const uint8_t *name = p;
        while (*p != ';') p++;
        const uint8_t *semi = p++;
        bool neg = false;
        if (*p == '-') { neg = true; p++; }
        int32_t ip = 0;
        while (*p >= '0' && *p <= '9') { ip = ip * 10 + (*p - '0'); p++; }
        int32_t frac = 0;
        if (*p == '.') {
            p++;
            frac = *p - '0';
            p++;
        }
        while (*p != '\n') p++;
        int32_t tenths = ip * 10 + frac;
        if (neg) tenths = -tenths;
        csv_table_get_or_add(t, name, (uint32_t)(semi - name), tenths);
        p++;
    }
}

static int cmd_csv(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: csv <file> <iters>\n"); return 2; }
    size_t len;
    uint8_t *data = read_file(argv[2], &len);
    if (!data) return 1;
    uint64_t iters = parse_u64_arg(argv[3]);
    // Sentinel newline so the scan needs no bounds checks.
    uint8_t *grown = (uint8_t *)realloc(data, len + 1);
    if (!grown) { free(data); fprintf(stderr, "out of memory\n"); return 1; }
    data = grown;
    data[len] = '\n';

    csv_table t;
    csv_table_init(&t);

    // Warmup once untimed.
    csv_scan(data, len, &t);

    uint64_t total_ns = 0;
    for (uint64_t it = 0; it < iters; it++) {
        csv_table_reset(&t);
        uint64_t t0 = now_ns();
        csv_scan(data, len, &t);
        uint64_t t1 = now_ns();
        total_ns += t1 - t0;
    }

    // Checksums once over all stations (from the final iteration).
    int64_t sum_min = 0, sum_max = 0, sum_sum = 0;
    uint64_t sum_count = 0;
    size_t stations = 0;
    for (size_t i = 0; i < t.cap; i++) {
        const csv_station *s = &t.slots[i];
        if (!s->ptr) continue;
        stations++;
        sum_min += s->min;
        sum_max += s->max;
        sum_sum += s->sum;
        sum_count += s->count;
    }

    printf("csv iters=%llu ns=%llu stations=%zu sum_min=%lld sum_max=%lld sum_sum=%lld sum_count=%llu\n",
           (unsigned long long)iters, (unsigned long long)total_ns, stations,
           (long long)sum_min, (long long)sum_max, (long long)sum_sum,
           (unsigned long long)sum_count);

    free(t.slots);
    free(data);
    return 0;
}

// ---------------------------------------------------------------------------
// 5) http client
// ---------------------------------------------------------------------------

static int send_all(int fd, const char *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = send(fd, buf + off, len - off, MSG_NOSIGNAL);
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (n == 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

// Find "\r\n\r\n"; returns index one past it, or 0 if not found.
static size_t find_header_end(const char *buf, size_t have) {
    if (have < 4) return 0;
    for (size_t i = 0; i + 3 < have; i++) {
        if (buf[i] == '\r' && buf[i + 1] == '\n' &&
            buf[i + 2] == '\r' && buf[i + 3] == '\n')
            return i + 4;
    }
    return 0;
}

// Parse Content-Length from header block [0, hdr_end). Returns -1 if missing.
static long parse_content_length(const char *buf, size_t hdr_end) {
    size_t pos = 0;
    while (pos < hdr_end) {
        size_t line_end = pos;
        while (line_end + 1 < hdr_end && !(buf[line_end] == '\r' && buf[line_end + 1] == '\n'))
            line_end++;
        size_t line_len = line_end - pos;
        static const char key[] = "content-length:";
        size_t klen = sizeof(key) - 1;
        if (line_len >= klen && strncasecmp(buf + pos, key, klen) == 0) {
            size_t q = pos + klen;
            while (q < line_end && (buf[q] == ' ' || buf[q] == '\t')) q++;
            long v = 0;
            while (q < line_end && buf[q] >= '0' && buf[q] <= '9') {
                v = v * 10 + (buf[q] - '0');
                q++;
            }
            return v;
        }
        pos = (line_end + 2 <= hdr_end) ? line_end + 2 : hdr_end;
    }
    return -1;
}

static int cmd_http(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: http <port> <n>\n"); return 2; }
    uint64_t port = parse_u64_arg(argv[2]);
    uint64_t n = parse_u64_arg(argv[3]);

    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) { perror("socket"); return 1; }
    int one = 1;
    setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        perror("connect");
        close(fd);
        return 1;
    }

    static const char req[] = "GET / HTTP/1.1\r\nHost: localhost\r\n\r\n";
    const size_t req_len = sizeof(req) - 1;
    char buf[4096];
    size_t have = 0;
    uint64_t ok = 0;
    uint64_t t0 = now_ns();

    for (uint64_t i = 0; i < n; i++) {
        if (send_all(fd, req, req_len) != 0) break;
        bool done = false;
        while (!done) {
            size_t hdr_end = find_header_end(buf, have);
            if (hdr_end) {
                long cl = parse_content_length(buf, hdr_end);
                if (cl < 0) break; // malformed response
                size_t total = hdr_end + (size_t)cl;
                if (have >= total) {
                    size_t leftover = have - total;
                    if (leftover) memmove(buf, buf + total, leftover);
                    have = leftover;
                    ok++;
                    done = true;
                    break;
                }
            }
            if (have == sizeof(buf)) break; // cannot make progress
            ssize_t r = recv(fd, buf + have, sizeof(buf) - have, 0);
            if (r < 0) {
                if (errno == EINTR) continue;
                break;
            }
            if (r == 0) break;
            have += (size_t)r;
        }
        if (!done) break;
    }
    uint64_t t1 = now_ns();

    printf("http n=%llu ns=%llu ok=%llu\n",
           (unsigned long long)n, (unsigned long long)(t1 - t0),
           (unsigned long long)ok);
    close(fd);
    return 0;
}

// ---------------------------------------------------------------------------
// 6) http server
// ---------------------------------------------------------------------------

static const char http_resp[] =
    "HTTP/1.1 200 OK\r\n"
    "Content-Length: 13\r\n"
    "Connection: keep-alive\r\n"
    "\r\n"
    "hello, world!";
static const size_t http_resp_len = sizeof(http_resp) - 1;

static volatile sig_atomic_t g_stop = 0;
static int g_listen_fd = -1;

static void on_signal(int sig) {
    (void)sig;
    g_stop = 1;
    if (g_listen_fd >= 0) close(g_listen_fd);
    g_listen_fd = -1;
}

static void *conn_thread(void *arg) {
    int fd = (int)(intptr_t)arg;
    char buf[8192];
    size_t have = 0;

    for (;;) {
        ssize_t r = recv(fd, buf + have, sizeof(buf) - have, 0);
        if (r < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (r == 0) break;
        have += (size_t)r;

        // Handle all complete requests currently buffered (pipelining).
        for (;;) {
            size_t hdr_end = find_header_end(buf, have);
            if (!hdr_end) break;
            if (send_all(fd, http_resp, http_resp_len) != 0) {
                close(fd);
                return NULL;
            }
            size_t leftover = have - hdr_end;
            if (leftover) memmove(buf, buf + hdr_end, leftover);
            have = leftover;
        }
        if (have == sizeof(buf)) have = 0; // oversized/invalid header; discard
    }
    close(fd);
    return NULL;
}

static int cmd_http_server(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: http_server <port>\n"); return 2; }
    uint64_t port = parse_u64_arg(argv[2]);

    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    if (lfd < 0) { perror("socket"); return 1; }
    int one = 1;
    setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(lfd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        perror("bind");
        close(lfd);
        return 1;
    }
    if (listen(lfd, 128) != 0) {
        perror("listen");
        close(lfd);
        return 1;
    }

    g_listen_fd = lfd;
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = on_signal;
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);

    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);
    pthread_attr_setstacksize(&attr, 64 * 1024);

    for (;;) {
        int cfd = accept(lfd, NULL, NULL);
        if (cfd < 0) {
            if (errno == EINTR && !g_stop) continue;
            if (g_stop || errno == EBADF || errno == EINVAL) break;
            continue;
        }
        int nodelay = 1;
        setsockopt(cfd, IPPROTO_TCP, TCP_NODELAY, &nodelay, sizeof(nodelay));
        pthread_t th;
        if (pthread_create(&th, &attr, conn_thread, (void *)(intptr_t)cfd) != 0) {
            close(cfd);
        }
    }

    pthread_attr_destroy(&attr);
    if (g_listen_fd >= 0) close(g_listen_fd);
    return 0;
}

// ---------------------------------------------------------------------------
// main
// ---------------------------------------------------------------------------

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <parse_int|json|sort|csv|http|http_server> ...\n", argv[0]);
        return 2;
    }
    const char *cmd = argv[1];
    if (strcmp(cmd, "parse_int") == 0) return cmd_parse_int(argc, argv);
    if (strcmp(cmd, "json") == 0) return cmd_json(argc, argv);
    if (strcmp(cmd, "sort") == 0) return cmd_sort(argc, argv);
    if (strcmp(cmd, "csv") == 0) return cmd_csv(argc, argv);
    if (strcmp(cmd, "http") == 0) return cmd_http(argc, argv);
    if (strcmp(cmd, "http_server") == 0) return cmd_http_server(argc, argv);
    fprintf(stderr, "unknown command: %s\n", cmd);
    return 2;
}
