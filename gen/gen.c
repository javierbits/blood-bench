// Deterministic benchmark corpus generator.
// usage: gen <ints|json|csv> <n> <out>
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint64_t state = 0x9E3779B97F4A7C15ULL;
static uint64_t next_u64(void) {
    uint64_t x = state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    state = x;
    return x * 0x2545F4914F6CDD1DULL;
}

static void gen_ints(uint64_t n, const char *path) {
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); exit(1); }
    char buf[1 << 20];
    size_t len = 0;
    for (uint64_t i = 0; i < n; i++) {
        uint64_t v = next_u64() % 1000000000ULL;
        int k = snprintf(buf + len, sizeof(buf) - len, "%llu\n", (unsigned long long)v);
        len += (size_t)k;
        if (len > sizeof(buf) - 32) {
            fwrite(buf, 1, len, f);
            len = 0;
        }
    }
    fwrite(buf, 1, len, f);
    fclose(f);
}

static void gen_json(uint64_t n, const char *path) {
    static const char *tags[5] = {"alpha", "beta", "gamma", "delta", "epsilon"};
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); exit(1); }
    fputc('[', f);
    for (uint64_t i = 0; i < n; i++) {
        uint64_t id = next_u64() % 1000000000ULL;
        uint64_t uid = next_u64() % 100000000ULL;
        uint64_t cnt = next_u64() % 100000ULL;
        int mon = (int)(next_u64() % 12) + 1;
        int day = (int)(next_u64() % 28) + 1;
        int hh = (int)(next_u64() % 24);
        int mm = (int)(next_u64() % 60);
        int ss = (int)(next_u64() % 60);
        int active = (int)(next_u64() % 2);
        if (i) fputc(',', f);
        if (i % 7 == 3) {
            fprintf(f,
                "{\"id\":%llu,\"name\":\"user_%llu_\\\"q\\\\x\\\"\",\"active\":%s,"
                "\"tags\":[\"%s\",\"%s\",\"%s\"],"
                "\"meta\":{\"created\":\"2024-%02d-%02dT%02d:%02d:%02dZ\",\"count\":%llu}}",
                (unsigned long long)id, (unsigned long long)uid,
                active ? "true" : "false",
                tags[next_u64() % 5], tags[next_u64() % 5], tags[next_u64() % 5],
                mon, day, hh, mm, ss, (unsigned long long)cnt);
        } else {
            fprintf(f,
                "{\"id\":%llu,\"name\":\"user_%llu_%llu\",\"active\":%s,"
                "\"tags\":[\"%s\",\"%s\",\"%s\"],"
                "\"meta\":{\"created\":\"2024-%02d-%02dT%02d:%02d:%02dZ\",\"count\":%llu}}",
                (unsigned long long)id, (unsigned long long)uid, (unsigned long long)(next_u64() % 10000),
                active ? "true" : "false",
                tags[next_u64() % 5], tags[next_u64() % 5], tags[next_u64() % 5],
                mon, day, hh, mm, ss, (unsigned long long)cnt);
        }
    }
    fputs("]\n", f);
    fclose(f);
}

static void gen_csv(uint64_t n, const char *path) {
    static const char *names[] = {
        "Abha", "Abidjan", "Ab\u00e9ch\u00e9", "Accra", "Addis Ababa", "Adelaide", "Aden",
        "Ahvaz", "Albuquerque", "Alexandra", "Alexandria", "Algiers", "Alice Springs", "Almaty",
        "Amsterdam", "Anadyr", "Anchorage", "Andorra la Vella", "Ankara", "Antananarivo",
        "Antsiranana", "Arkhangelsk", "Ashdod", "Atlanta", "Austin", "Baghdad", "Bangkok",
        "Barcelona", "Beirut", "Berlin", "Birmingham", "Bogot\u00e1", "Bratislava", "Bridgetown",
        "Brisbane", "Brussels", "Bucharest", "Budapest", "Buenos Aires", "Bujumbura", "Bulawayo",
        "Burnaby", "Busan", "Cairo", "Calgary", "Cape Town", "Caracas", "Casablanca", "Caserta",
        "Chisinau", "Chicago", "Colombo", "Copenhagen", "C\u00f3rdoba", "Dallas", "Damascus",
        "Dar es Salaam", "Darwin", "Denver", "Detroit", "Dhaka", "Dili", "Djibouti", "Dodoma",
        "Dublin", "Dushanbe", "Edinburgh", "Edmonton", "El Paso", "Frankfurt", "Geneva",
        "Gibraltar", "Glasgow", "Guatemala City", "Hanoi", "Havana", "Helsinki", "Ho Chi Minh City",
        "Hong Kong", "Honiara", "Honolulu", "Houston", "Istanbul", "Jakarta", "Jerusalem",
        "Johannesburg", "Kabul", "Kampala", "Kathmandu", "Khartoum", "Kingston", "Kinshasa",
        "Kuala Lumpur", "Kyiv", "Lagos", "Lahore", "Lima", "Lisbon", "Ljubljana", "London",
        "Los Angeles", "Luanda", "Lusaka", "Luxembourg", "Madrid", "Manila", "Maputo", "Marseille",
        "Maseru", "Mazatlan", "Melbourne", "Mexico City", "Miami", "Milan", "Minsk", "Mogadishu",
        "Monaco", "Monrovia", "Montreal", "Moscow", "Mumbai", "Nairobi", "Nassau", "New Delhi",
        "New Orleans", "New York", "Oslo", "Ottawa", "Paris", "Perth", "Philadelphia", "Phoenix",
        "Prague", "Reykjavik", "Riga", "Rio de Janeiro", "Rome", "San Francisco", "Santiago",
        "Seattle", "Seoul", "Shanghai", "Singapore", "Sofia", "Stockholm", "Sydney", "Tokyo",
        "Toronto", "Vancouver", "Vienna", "Warsaw", "Washington", "Wellington", "Zurich"
    };
    enum { NNAMES = sizeof(names) / sizeof(names[0]) };
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); exit(1); }
    char buf[1 << 20];
    size_t len = 0;
    for (uint64_t i = 0; i < n; i++) {
        const char *name = names[next_u64() % NNAMES];
        int t = (int)(next_u64() % 2001) - 1000; // -100.0 .. 100.0 in tenths
        int k;
        if (t < 0) {
            k = snprintf(buf + len, sizeof(buf) - len, "%s;-%d.%d\n", name, (-t) / 10, (-t) % 10);
        } else {
            k = snprintf(buf + len, sizeof(buf) - len, "%s;%d.%d\n", name, t / 10, t % 10);
        }
        len += (size_t)k;
        if (len > sizeof(buf) - 256) {
            fwrite(buf, 1, len, f);
            len = 0;
        }
    }
    fwrite(buf, 1, len, f);
    fclose(f);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s <ints|json|csv> <n> <out>\n", argv[0]);
        return 2;
    }
    uint64_t n = strtoull(argv[2], NULL, 10);
    if (strcmp(argv[1], "ints") == 0) gen_ints(n, argv[3]);
    else if (strcmp(argv[1], "json") == 0) gen_json(n, argv[3]);
    else if (strcmp(argv[1], "csv") == 0) gen_csv(n, argv[3]);
    else { fprintf(stderr, "unknown corpus %s\n", argv[1]); return 2; }
    return 0;
}
