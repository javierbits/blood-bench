using System;
using System.Buffers;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace Bench
{
    internal static unsafe class Program
    {
        const ulong FNV_OFFSET = 0xcbf29ce484222325UL;
        const ulong FNV_PRIME = 0x100000001b3UL;

        static long ElapsedNs(long t0, long t1)
        {
            return (long)((t1 - t0) * 1000000000L / Stopwatch.Frequency);
        }

        static ulong Fnv1a64(ReadOnlySpan<byte> data)
        {
            ulong h = FNV_OFFSET;
            for (int i = 0; i < data.Length; i++)
            {
                h ^= data[i];
                h *= FNV_PRIME;
            }
            return h;
        }

        static byte[] ReadFileWithSentinel(string path, out int len)
        {
            using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16);
            long size = fs.Length;
            byte[] buf = GC.AllocateUninitializedArray<byte>((int)size + 1);
            int off = 0;
            while (off < size)
            {
                int r = fs.Read(buf, off, (int)size - off);
                if (r <= 0) break;
                off += r;
            }
            buf[off] = (byte)'\n';
            len = off;
            return buf;
        }

        static ulong ParseU64(string s)
        {
            return ulong.Parse(s);
        }

        // ------------------------------------------------------------ parse_int

        static ulong ParseIntPass(byte* d, int len)
        {
            byte* p = d;
            byte* end = d + len;
            ulong sum = 0;
            while (p < end)
            {
                ulong v = 0;
                byte b;
                while ((b = *p) != (byte)'\n')
                {
                    v = v * 10 + (ulong)(b - 48);
                    p++;
                }
                sum += v;
                p++;
            }
            return sum;
        }

        static void CmdParseInt(string path, ulong iters)
        {
            byte[] data = ReadFileWithSentinel(path, out int len);
            fixed (byte* p = data)
            {
                ulong warm = ParseIntPass(p, len);
                if (warm == 0xffffffffffffffffUL) Console.WriteLine("x");
                long t0 = Stopwatch.GetTimestamp();
                ulong sum = 0;
                for (ulong it = 0; it < iters; it++) sum += ParseIntPass(p, len);
                long t1 = Stopwatch.GetTimestamp();
                Console.WriteLine($"parse_int iters={iters} ns={ElapsedNs(t0, t1)} sum={sum}");
            }
        }

        // ----------------------------------------------------------------- json

        static void CmdJson(string path, ulong iters)
        {
            byte[] data = File.ReadAllBytes(path);
            var buffer = new ArrayBufferWriter<byte>(data.Length * 2 + 1024);
            var writer = new Utf8JsonWriter(buffer, new JsonWriterOptions { Indented = false, SkipValidation = true, Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping });

            // Untimed warmup.
            {
                using var wdoc = JsonDocument.Parse(data);
                buffer.Clear();
                writer.Reset();
                wdoc.RootElement.WriteTo(writer);
                writer.Flush();
            }

            ulong parseNs = 0, writeNs = 0, fnv = 0;
            int lastLen = 0;
            for (ulong it = 0; it < iters; it++)
            {
                buffer.Clear();
                writer.Reset();
                long t0 = Stopwatch.GetTimestamp();
                using var doc = JsonDocument.Parse(data);
                long t1 = Stopwatch.GetTimestamp();
                parseNs += (ulong)ElapsedNs(t0, t1);
                doc.RootElement.WriteTo(writer);
                writer.Flush();
                long t2 = Stopwatch.GetTimestamp();
                writeNs += (ulong)ElapsedNs(t1, t2);
                if (it == iters - 1)
                {
                    lastLen = buffer.WrittenCount;
                    fnv = Fnv1a64(buffer.WrittenSpan);
                }
            }
            Console.WriteLine($"json iters={iters} parse_ns={parseNs} write_ns={writeNs} out_len={lastLen} fnv={fnv}");
        }

        // ----------------------------------------------------------------- sort

        static void RadixSort(ulong* a, ulong* tmp, int n, uint* count)
        {
            for (int shift = 0; shift < 64; shift += 16)
            {
                new Span<uint>(count, 65536).Clear();
                for (int i = 0; i < n; i++) count[(a[i] >> shift) & 0xffffUL]++;
                uint sum = 0;
                for (int d = 0; d < 65536; d++)
                {
                    uint c = count[d];
                    count[d] = sum;
                    sum += c;
                }
                for (int i = 0; i < n; i++)
                {
                    ulong v = a[i];
                    tmp[count[(v >> shift) & 0xffffUL]++] = v;
                }
                ulong* t = a; a = tmp; tmp = t;
            }
        }

        static void CmdSort(ulong n64, ulong iters)
        {
            int n = (int)n64;
            ulong[] orig = GC.AllocateUninitializedArray<ulong>(n);
            ulong[] work = GC.AllocateUninitializedArray<ulong>(n);
            ulong[] tmp = GC.AllocateUninitializedArray<ulong>(n);
            uint[] count = GC.AllocateUninitializedArray<uint>(65536);

            ulong state = 0x9E3779B97F4A7C15UL;
            for (int i = 0; i < n; i++)
            {
                ulong x = state;
                x ^= x >> 12;
                x ^= x << 25;
                x ^= x >> 27;
                state = x;
                orig[i] = x * 0x2545F4914F6CDD1DUL;
            }

            long bytes = (long)n * 8;
            fixed (ulong* po = orig, pw = work, pt = tmp)
            fixed (uint* pc = count)
            {
                // Untimed warmup.
                Buffer.MemoryCopy(po, pw, bytes, bytes);
                RadixSort(pw, pt, n, pc);

                ulong totalNs = 0;
                for (ulong it = 0; it < iters; it++)
                {
                    Buffer.MemoryCopy(po, pw, bytes, bytes);
                    long t0 = Stopwatch.GetTimestamp();
                    RadixSort(pw, pt, n, pc);
                    long t1 = Stopwatch.GetTimestamp();
                    totalNs += (ulong)ElapsedNs(t0, t1);
                }
                ulong h = Fnv1a64(new ReadOnlySpan<byte>(pw, (int)bytes));
                Console.WriteLine($"sort iters={iters} ns={totalNs} hash={h}");
            }
        }

        // ------------------------------------------------------------------ csv

        [StructLayout(LayoutKind.Sequential)]
        struct Station
        {
            public byte* Ptr;
            public uint Len;
            public uint Pad;
            public ulong Count;
            public long Sum;
            public int Min;
            public int Max;
        }

        struct Table
        {
            public Station* Slots;
            public ulong Cap;
            public ulong Used;
        }

        static ulong HashBytes(byte* p, uint len)
        {
            ulong h = 0x9E3779B97F4A7C15UL ^ len;
            if (len >= 8)
            {
                ulong a = *(ulong*)p;
                ulong b = *(ulong*)(p + len - 8);
                h ^= a * 0x9E3779B97F4A7C15UL;
                h = (h ^ (h >> 29)) * 0xBF58476D1CE4E5B9UL;
                h ^= b;
            }
            else
            {
                for (uint i = 0; i < len; i++) h = (h ^ p[i]) * 0x100000001b3UL;
            }
            h ^= h >> 32;
            h *= 0xD6E8FEB86659FD93UL;
            h ^= h >> 32;
            return h;
        }

        static bool NameEq(byte* a, byte* b, uint n)
        {
            if (n >= 8)
            {
                ulong a0 = *(ulong*)a, b0 = *(ulong*)b;
                ulong a1 = *(ulong*)(a + n - 8), b1 = *(ulong*)(b + n - 8);
                return ((a0 ^ b0) | (a1 ^ b1)) == 0;
            }
            for (uint i = 0; i < n; i++) if (a[i] != b[i]) return false;
            return true;
        }

        static void TableInit(Table* t)
        {
            t->Cap = 1024;
            t->Used = 0;
            t->Slots = (Station*)NativeMemory.AllocZeroed((nuint)t->Cap, (nuint)sizeof(Station));
        }

        static void TableReset(Table* t)
        {
            NativeMemory.Clear(t->Slots, (nuint)(t->Cap * (ulong)sizeof(Station)));
            t->Used = 0;
        }

        static void TableGrow(Table* t)
        {
            ulong oldCap = t->Cap;
            Station* old = t->Slots;
            t->Cap = oldCap * 2;
            t->Slots = (Station*)NativeMemory.AllocZeroed((nuint)t->Cap, (nuint)sizeof(Station));
            ulong mask = t->Cap - 1;
            for (ulong i = 0; i < oldCap; i++)
            {
                if (old[i].Ptr == null) continue;
                ulong idx = HashBytes(old[i].Ptr, old[i].Len) & mask;
                while (t->Slots[idx].Ptr != null) idx = (idx + 1) & mask;
                t->Slots[idx] = old[i];
            }
            NativeMemory.Free(old);
        }

        static void TableGetOrAdd(Table* t, byte* name, uint nlen, int val)
        {
            if ((t->Used + 1) * 10 >= t->Cap * 7) TableGrow(t);
            ulong mask = t->Cap - 1;
            ulong idx = HashBytes(name, nlen) & mask;
            for (;;)
            {
                Station* s = &t->Slots[idx];
                if (s->Ptr == null)
                {
                    s->Ptr = name;
                    s->Len = nlen;
                    s->Count = 1;
                    s->Sum = val;
                    s->Min = val;
                    s->Max = val;
                    t->Used++;
                    return;
                }
                if (s->Len == nlen && NameEq(s->Ptr, name, nlen))
                {
                    s->Count++;
                    s->Sum += val;
                    if (val < s->Min) s->Min = val;
                    if (val > s->Max) s->Max = val;
                    return;
                }
                idx = (idx + 1) & mask;
            }
        }

        static void CsvScan(byte* data, int len, Table* t)
        {
            byte* p = data;
            byte* end = data + len;
            while (p < end)
            {
                byte* name = p;
                while (*p != (byte)';') p++;
                byte* semi = p++;
                bool neg = false;
                if (*p == (byte)'-') { neg = true; p++; }
                int ip = 0;
                while (*p >= (byte)'0' && *p <= (byte)'9') { ip = ip * 10 + (*p - '0'); p++; }
                int frac = 0;
                if (*p == (byte)'.') { p++; frac = *p - '0'; p++; }
                while (*p != (byte)'\n') p++;
                int tenths = ip * 10 + frac;
                if (neg) tenths = -tenths;
                TableGetOrAdd(t, name, (uint)(semi - name), tenths);
                p++;
            }
        }

        static void CmdCsv(string path, ulong iters)
        {
            byte[] data = ReadFileWithSentinel(path, out int len);
            Table t;
            TableInit(&t);
            ulong totalNs = 0;
            fixed (byte* p = data)
            {
                CsvScan(p, len, &t);
                for (ulong it = 0; it < iters; it++)
                {
                    TableReset(&t);
                    long t0 = Stopwatch.GetTimestamp();
                    CsvScan(p, len, &t);
                    long t1 = Stopwatch.GetTimestamp();
                    totalNs += (ulong)ElapsedNs(t0, t1);
                }
            }

            long sumMin = 0, sumMax = 0, sumSum = 0;
            ulong sumCount = 0, stations = 0;
            for (ulong i = 0; i < t.Cap; i++)
            {
                Station* s = &t.Slots[i];
                if (s->Ptr == null) continue;
                stations++;
                sumMin += s->Min;
                sumMax += s->Max;
                sumSum += s->Sum;
                sumCount += s->Count;
            }
            Console.WriteLine($"csv iters={iters} ns={totalNs} stations={stations} sum_min={sumMin} sum_max={sumMax} sum_sum={sumSum} sum_count={sumCount}");
            NativeMemory.Free(t.Slots);
        }

        // ----------------------------------------------------------------- http

        static int FindHeaderEnd(byte[] buf, int have)
        {
            for (int i = 0; i + 3 < have; i++)
            {
                if (buf[i] == (byte)'\r' && buf[i + 1] == (byte)'\n' &&
                    buf[i + 2] == (byte)'\r' && buf[i + 3] == (byte)'\n')
                    return i + 4;
            }
            return 0;
        }

        static bool PrefixIgnoreCase(byte[] buf, int pos, ReadOnlySpan<byte> key)
        {
            for (int i = 0; i < key.Length; i++)
            {
                byte a = buf[pos + i];
                if (a >= (byte)'A' && a <= (byte)'Z') a = (byte)(a + 32);
                if (a != key[i]) return false;
            }
            return true;
        }

        static int ParseContentLength(byte[] buf, int hdrEnd)
        {
            ReadOnlySpan<byte> key = "content-length:"u8;
            int pos = 0;
            while (pos < hdrEnd)
            {
                int lineEnd = pos;
                while (lineEnd + 1 < hdrEnd && !(buf[lineEnd] == (byte)'\r' && buf[lineEnd + 1] == (byte)'\n'))
                    lineEnd++;
                int lineLen = lineEnd - pos;
                if (lineLen >= key.Length && PrefixIgnoreCase(buf, pos, key))
                {
                    int q = pos + key.Length;
                    while (q < lineEnd && (buf[q] == (byte)' ' || buf[q] == (byte)'\t')) q++;
                    int v = 0;
                    while (q < lineEnd && buf[q] >= (byte)'0' && buf[q] <= (byte)'9')
                    {
                        v = v * 10 + (buf[q] - (byte)'0');
                        q++;
                    }
                    return v;
                }
                pos = (lineEnd + 2 <= hdrEnd) ? lineEnd + 2 : hdrEnd;
            }
            return -1;
        }

        static bool SendAll(Socket sock, byte[] req)
        {
            int off = 0;
            while (off < req.Length)
            {
                int n = sock.Send(req, off, req.Length - off, SocketFlags.None);
                if (n <= 0) return false;
                off += n;
            }
            return true;
        }

        static void CmdHttp(int port, ulong n)
        {
            using var sock = new Socket(AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp);
            sock.NoDelay = true;
            sock.Connect(new IPEndPoint(IPAddress.Loopback, port));

            byte[] req = "GET / HTTP/1.1\r\nHost: localhost\r\n\r\n"u8.ToArray();
            byte[] buf = new byte[4096];
            int have = 0;
            ulong ok = 0;
            long t0 = Stopwatch.GetTimestamp();

            for (ulong i = 0; i < n; i++)
            {
                if (!SendAll(sock, req)) break;
                bool done = false;
                while (!done)
                {
                    int hdrEnd = FindHeaderEnd(buf, have);
                    if (hdrEnd > 0)
                    {
                        int cl = ParseContentLength(buf, hdrEnd);
                        if (cl < 0) break;
                        int total = hdrEnd + cl;
                        if (have >= total)
                        {
                            int leftover = have - total;
                            if (leftover > 0) Buffer.BlockCopy(buf, total, buf, 0, leftover);
                            have = leftover;
                            ok++;
                            done = true;
                            break;
                        }
                    }
                    if (have == buf.Length) break;
                    int r = sock.Receive(buf, have, buf.Length - have, SocketFlags.None);
                    if (r <= 0) break;
                    have += r;
                }
                if (!done) break;
            }
            long t1 = Stopwatch.GetTimestamp();
            Console.WriteLine($"http n={n} ns={ElapsedNs(t0, t1)} ok={ok}");
        }

        // ----------------------------------------------------------------- main

        public static int Main(string[] args)
        {
            if (args.Length < 2)
            {
                Console.Error.WriteLine("usage: bench <parse_int|json|sort|csv|http> ...");
                return 2;
            }
            try
            {
                switch (args[0])
                {
                    case "parse_int":
                        CmdParseInt(args[1], ParseU64(args[2]));
                        return 0;
                    case "json":
                        CmdJson(args[1], ParseU64(args[2]));
                        return 0;
                    case "sort":
                        CmdSort(ParseU64(args[1]), ParseU64(args[2]));
                        return 0;
                    case "csv":
                        CmdCsv(args[1], ParseU64(args[2]));
                        return 0;
                    case "http":
                        CmdHttp((int)ParseU64(args[1]), ParseU64(args[2]));
                        return 0;
                    default:
                        Console.Error.WriteLine("unknown subcommand: " + args[0]);
                        return 2;
                }
            }
            catch (Exception e)
            {
                Console.Error.WriteLine("error: " + e.Message);
                return 1;
            }
        }
    }
}
