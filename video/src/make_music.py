#!/usr/bin/env python3
"""150 BPM dark cyberpunk synth track for the benchmark video.

32 bars = 51.2 s, D minor / harmonic-minor (Dm - Bb - Gm - A), one 4-bar block per
video slide (6.4 s). Deterministic: fixed seed, no samples, pure numpy synthesis.
"""
import sys
import wave
import numpy as np

SR = 48000
BPM = 150.0
BEAT = 60.0 / BPM        # 0.4 s
BAR = 4 * BEAT           # 1.6 s
BARS = 32
DUR = BARS * BAR         # 51.2 s
SLIDE_BARS = 4
N = int(DUR * SR)

rng = np.random.default_rng(150)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def add(buf, sig, start, gain=1.0, pan=0.5):
    i0 = int(round(start * SR))
    if i0 >= buf.shape[1] or i0 < 0:
        return
    seg = sig[..., : buf.shape[1] - i0]
    if seg.ndim == 1:
        buf[0, i0:i0 + seg.shape[0]] += gain * seg * (1.0 - 0.35 * (pan - 0.5) * 2)
        buf[1, i0:i0 + seg.shape[0]] += gain * seg * (1.0 + 0.35 * (pan - 0.5) * 2)
    else:
        buf[:, i0:i0 + seg.shape[1]] += gain * seg


def saw(freq, t, K=12, rolloff=1.0):
    sig = np.zeros_like(t)
    for k in range(1, K + 1):
        if freq * k > SR * 0.45:
            break
        sig += np.sin(2 * np.pi * k * freq * t) / (k ** rolloff)
    return sig


def square(freq, t, K=9):
    sig = np.zeros_like(t)
    for k in range(1, K + 1, 2):
        if freq * k > SR * 0.45:
            break
        sig += np.sin(2 * np.pi * k * freq * t) / k
    return sig


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12.0)


# ------------------------------------------------------------------ drums
def kick():
    n = int(0.36 * SR)
    t = np.arange(n) / SR
    f = 46.0 + 150.0 * np.exp(-t / 0.028)
    phase = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(phase) * np.exp(-t / 0.12) * np.minimum(1.0, t / 0.0015)
    click = rng.standard_normal(n) * np.exp(-t / 0.0025) * 0.5
    return np.tanh((body * 0.95 + click * 0.25) * 1.4)


def snare():
    n = int(0.26 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    noise = np.concatenate(([noise[0]], np.diff(noise)))
    nenv = np.exp(-t / 0.055)
    tone = np.sin(2 * np.pi * 190.0 * t) * np.exp(-t / 0.04) * 0.5
    clap = np.zeros(n)
    for off in (0.0, 0.011, 0.023):
        i0 = int(off * SR)
        tt = np.arange(n - i0) / SR
        clap[i0:] += noise[: n - i0] * np.exp(-tt / 0.018) * 0.35
    return np.tanh((noise * nenv * 0.55 + tone + clap) * 0.9)


def hat(decay=0.012):
    n = int(max(0.06, decay * 4) * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = np.concatenate(([x[0]], np.diff(x)))
    x = np.concatenate(([x[0]], np.diff(x)))
    return x * np.exp(-t / decay) * 0.5


def crash(dur=1.0, decay=0.30):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = np.concatenate(([x[0]], np.diff(x)))
    return x * np.exp(-t / decay) * 0.5 * np.minimum(1.0, t / 0.002)


def impact():
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    f = 38.0 + 90.0 * np.exp(-t / 0.09)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.32)
    cr = crash(1.4, 0.38)
    return np.tanh((boom * 0.9 + cr * 0.55) * 1.3)


def riser(dur=0.8):
    n = int(dur * SR)
    t = np.arange(n) / SR
    p = (t / dur) ** 2
    x = rng.standard_normal(n)
    x = np.concatenate(([x[0]], np.diff(x)))
    f = 180.0 + 1100.0 * p ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return (x * 0.55 + tone * 0.35) * (p ** 1.5)


# ------------------------------------------------------------------ synths
def bass_note(freq, dur, accent=1.0):
    n = int((dur + 0.02) * SR)
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / 0.004) * np.exp(-t / (dur * 1.1))
    rel = int(0.015 * SR)
    env[-rel:] *= np.linspace(1, 0, rel)
    sig = saw(freq, t, K=14, rolloff=1.1) * 0.8 + np.sin(2 * np.pi * freq * t) * 0.45
    sig = np.tanh(sig * 2.1) * 0.62
    return sig * env * accent


def pad_chord(freqs, dur, attack=0.05, release=0.18):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / attack) * np.minimum(1.0, (dur - t) / release)
    env = np.clip(env, 0, 1)
    L = np.zeros(n)
    R = np.zeros(n)
    for f in freqs:
        L += 0.46 * saw(f * 0.994, t, K=10, rolloff=1.5) + 0.30 * saw(f, t, K=10, rolloff=1.5)
        R += 0.46 * saw(f * 1.006, t, K=10, rolloff=1.5) + 0.30 * saw(f, t, K=10, rolloff=1.5)
    sig = np.vstack([L, R]) * env / max(1, len(freqs))
    return sig


def pluck(freq, decay=0.11):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    env = np.exp(-t / decay) * np.minimum(1.0, t / 0.003)
    sig = saw(freq, t, K=10, rolloff=1.05) * 0.7 + square(freq, t, K=7) * 0.45
    return sig * env


def lead_note(freq, dur, gain=1.0):
    n = int((dur + 0.09) * SR)
    t = np.arange(n) / SR
    vib = 1.0 + 0.0045 * np.sin(2 * np.pi * 5.6 * t) * smoothstep((t - 0.07) / 0.12)
    phase = 2 * np.pi * np.cumsum(freq * vib) / SR
    sig = np.zeros(n)
    for k in range(1, 9):
        if freq * k > SR * 0.45:
            break
        sig += np.sin(k * phase) / (k ** 1.05)
    sig += 0.35 * np.sign(np.sin(phase)) * 0.3
    env = np.minimum(1.0, t / 0.006) * (0.82 + 0.18 * np.exp(-t / 0.14))
    rel = int(0.06 * SR)
    env[-rel:] *= np.linspace(1, 0, rel)
    return np.tanh(sig * 1.3) * env * gain


# ------------------------------------------------------------------ composition
VOICINGS = [
    [146.83, 174.61, 220.00, 293.66],   # Dm
    [116.54, 146.83, 174.61, 233.08],   # Bb
    [98.00, 116.54, 146.83, 196.00],    # Gm
    [110.00, 138.59, 164.81, 220.00],   # A (major: harmonic-minor V)
]
ROOTS = [73.42, 58.27, 49.00, 55.00]
ARP_NOTES = [
    [293.66, 349.23, 440.00, 587.33, 440.00, 349.23, 293.66, 440.00],
    [233.08, 293.66, 349.23, 466.16, 349.23, 293.66, 233.08, 349.23],
    [196.00, 233.08, 293.66, 392.00, 293.66, 233.08, 196.00, 293.66],
    [220.00, 277.18, 329.63, 440.00, 329.63, 277.18, 220.00, 329.63],
]
ARP_IDX = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 5, 4, 3, 2, 3]
BASS_STEPS = [0, 0, 0, 12, 0, 0, 12, 0, 0, 0, 0, 12, 0, 7, 12, 7]

# phrases: (beat offset within 4-bar block, duration in beats, midi note)
PHRASE_A = [
    (0, .5, 74), (.5, .5, 77), (1, .5, 76), (1.5, .5, 74), (2, .5, 69), (2.5, .5, 74), (3, .5, 77), (3.5, .5, 79),
    (4, .5, 77), (4.5, .5, 74), (5, .5, 70), (5.5, .5, 74), (6, 1, 77), (7, .5, 81), (7.5, .5, 79),
    (8, .5, 79), (8.5, .5, 77), (9, .5, 74), (9.5, .5, 70), (10, .5, 74), (10.5, .5, 79), (11, .5, 77), (11.5, .5, 74),
    (12, .5, 76), (12.5, .5, 73), (13, .5, 69), (13.5, .5, 73), (14, .5, 76), (14.5, .5, 81), (15, .5, 79), (15.5, .5, 76),
]
PHRASE_B = [
    (0, .5, 81), (.5, .5, 74), (1, .5, 77), (1.5, .5, 81), (2, .5, 79), (2.5, .5, 77), (3, .5, 76), (3.5, .5, 74),
    (4, .5, 77), (4.5, .5, 70), (5, .5, 74), (5.5, .5, 77), (6, 1, 81), (7, .5, 79), (7.5, .5, 77),
    (8, .5, 79), (8.5, .5, 70), (9, .5, 74), (9.5, .5, 79), (10, .5, 81), (10.5, .5, 79), (11, .5, 77), (11.5, .5, 74),
    (12, .5, 76), (12.5, .5, 81), (13, .5, 79), (13.5, .5, 76), (14, .5, 73), (14.5, .5, 76), (15, 1, 69),
]
PHRASE_C = [
    (0, 1, 74), (1, .5, 77), (1.5, .5, 81), (2, 1, 86), (3, .5, 81), (3.5, .5, 77),
    (4, .5, 77), (4.5, .5, 82), (5, .5, 81), (5.5, .5, 77), (6, 1, 74), (7, .5, 77), (7.5, .5, 81),
    (8, .5, 79), (8.5, .5, 82), (9, .5, 81), (9.5, .5, 79), (10, .5, 74), (10.5, .5, 79), (11, .5, 82), (11.5, .5, 81),
    (12, .5, 81), (12.5, .5, 79), (13, .5, 76), (13.5, .5, 73), (14, .5, 69), (14.5, .5, 73), (15, 1, 81),
]


def echo_stereo(mono, delay_s, gain1=0.32, gain2=0.14):
    """Return a 2-channel buffer with ping-pong dotted-eighth echoes."""
    out = np.zeros((2, len(mono)))
    d1 = int(delay_s * SR)
    d2 = int(2 * delay_s * SR)
    out[0] += mono
    out[1] += mono * 0.85
    if d1 < len(mono):
        out[1, d1:] += mono[: len(mono) - d1] * gain1
    if d2 < len(mono):
        out[0, d2:] += mono[: len(mono) - d2] * gain2
    return out


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "music.wav"
    drums = np.zeros((2, N))
    bass = np.zeros((2, N))
    pad = np.zeros((2, N))
    arp = np.zeros((2, N))
    lead = np.zeros((2, N))
    fx = np.zeros((2, N))
    kicks = []

    def bar_has_groove(b):
        return b >= 2

    for b in range(BARS):
        start = b * BAR
        ci = b % 4
        block = b // SLIDE_BARS
        is_verdict = block == 7
        final_bar = b == BARS - 1

        # pad: every bar, but ducked
        pad_dur = BAR * 1.02
        add(pad, pad_chord(VOICINGS[ci], pad_dur), start, 0.30 if b >= 2 else 0.24)

        # arp: 16ths, soft during intro, full afterwards
        arp_gain = 0.085 if b < 2 else 0.12
        for k in range(16):
            when = start + k * BEAT / 4
            if when >= DUR:
                break
            if b == 0 and k % 2 == 1:
                continue
            f = ARP_NOTES[ci][ARP_IDX[k]] * (2.0 if (k % 8 == 5) else 1.0)
            pl = pluck(f, decay=0.095 + (0.02 if k % 4 == 0 else 0))
            add(arp, pl, when, arp_gain * (1.15 if k % 4 == 0 else 0.85), pan=0.5 + (0.28 if k % 2 else -0.28))

        # bass
        if b >= 2:
            for k in range(16):
                when = start + k * BEAT / 4
                if when >= DUR:
                    break
                if final_bar and k >= 8:
                    continue  # leave the last half-bar to the final hit
                semis = BASS_STEPS[k]
                f = ROOTS[ci] * 2 ** (semis / 12.0)
                acc = 1.0 if k % 4 == 0 else (0.82 if k % 4 == 2 else 0.68)
                add(bass, bass_note(f, BEAT / 4, acc), when, 0.38)

        # drums
        if b >= 1:
            for q in range(4):
                when = start + q * BEAT
                if when >= DUR:
                    break
                if final_bar and q >= 2:
                    continue
                if b == 1 and q not in (0, 2):
                    continue
                add(drums, kick(), when, 0.95)
                kicks.append(when)
        if b >= 2:
            for q in (1, 3):
                when = start + q * BEAT
                if when >= DUR:
                    break
                if final_bar and q >= 2:
                    continue
                add(drums, snare(), when, 0.48)
            for k in range(16):
                when = start + k * BEAT / 4
                if when >= DUR:
                    break
                if final_bar and k >= 8:
                    continue
                g = 0.14 if k % 4 == 2 else 0.07
                add(drums, hat(0.012), when, g, pan=0.70 if k % 2 else 0.30)
            for q in range(4):
                when = start + q * BEAT + BEAT * 0.5
                if when >= DUR:
                    break
                if final_bar and q >= 2:
                    continue
                add(drums, hat(0.045), when, 0.11, pan=0.5)
        elif b == 1:
            for k in range(0, 16, 2):
                when = start + k * BEAT / 4
                if when < DUR:
                    add(drums, hat(0.012), when, 0.07 if k % 4 else 0.09, pan=0.62 if k % 4 else 0.38)

        # lead phrases on bench + verdict blocks
        if block >= 1:
            if is_verdict:
                phrase = PHRASE_C
            else:
                phrase = PHRASE_A if block % 2 == 1 else PHRASE_B
            for (off, dbeats, note) in phrase:
                when = start + off * BEAT
                if when >= DUR:
                    break
                add(lead, lead_note(midi(note), dbeats * BEAT, 1.0), when, 0.20)

    # transitions: riser into every slide boundary, impact on every slide start
    for sb in range(SLIDE_BARS, BARS, SLIDE_BARS):
        t0 = sb * BAR
        add(fx, riser(0.8), t0 - 0.8, 0.32)
    for sb in range(0, BARS, SLIDE_BARS):
        t0 = sb * BAR
        g = 0.95 if sb in (0, SLIDE_BARS, 28) else 0.68
        add(fx, impact(), t0, g)
        add(fx, crash(1.2, 0.34), t0, 0.42)
    # final hit at bar 31 beat 2 (t = 50.4)
    add(fx, impact(), 50.4, 1.0)
    add(fx, crash(0.9, 0.25), 50.4, 0.45)

    # sidechain ducking on pad/arp/lead
    duck = np.ones(N)
    dlen = int(BEAT * SR)
    tau = np.arange(dlen) / SR
    env = 1.0 - 0.42 * np.exp(-tau / 0.085)
    for tk in kicks:
        i0 = int(round(tk * SR))
        i1 = min(N, i0 + dlen)
        if i1 > i0:
            duck[i0:i1] = np.minimum(duck[i0:i1], env[: i1 - i0])
    pad *= duck
    arp *= duck
    lead *= duck

    # dotted-eighth (0.3 s) echoes
    arp_wet = echo_stereo(arp[0] * 0.6 + arp[1] * 0.4, 0.3, 0.30, 0.12)
    lead_mono = lead[0] * 0.6 + lead[1] * 0.4
    lead_wet = echo_stereo(lead_mono, 0.3, 0.34, 0.15)

    mix = np.zeros((2, N))
    mix += drums * 1.0
    mix += bass * 1.0
    mix += pad * 0.72
    mix += arp_wet * 1.0
    mix += lead_wet * 1.0
    mix += fx * 1.0

    # master: gentle highpass, saturation, loudness
    # 1-pole highpass at ~28 Hz to remove DC/rumble
    rc = 1.0 / (2 * np.pi * 28.0)
    a = rc / (rc + 1.0 / SR)
    hp = np.zeros_like(mix)
    for ch in range(2):
        x = mix[ch]
        y = np.empty_like(x)
        acc = 0.0
        prev_x = 0.0
        prev_y = 0.0
        # vectorized approximation: use FFT highpass (deterministic, fast)
        spec = np.fft.rfft(x)
        freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
        spec *= 1.0 / np.sqrt(1.0 + (28.0 / np.maximum(freqs, 1e-6)) ** 4)
        hp[ch] = np.fft.irfft(spec, len(x))

    peak = np.max(np.abs(hp)) + 1e-9
    drive = 3.0
    y = np.tanh(hp / peak * drive) / np.tanh(drive)
    # target loudness: RMS about -14 dBFS, peak about -0.8 dBFS
    rms = np.sqrt(np.mean(y ** 2)) + 1e-9
    y *= 10 ** (-13.0 / 20) / rms
    peak2 = np.max(np.abs(y))
    if peak2 > 10 ** (-1.0 / 20):
        y = np.tanh(y / peak2 * 1.15) / np.tanh(1.15)
        y *= 10 ** (-1.0 / 20) / (np.max(np.abs(y)) + 1e-9)

    # fades
    fi = int(0.04 * SR)
    fo = int(0.7 * SR)
    y[:, :fi] *= np.linspace(0, 1, fi)
    y[:, -fo:] *= smoothstep(np.linspace(1, 0, fo))

    pcm = (np.clip(y.T, -1, 1) * 32767).astype("<i2")
    with wave.open(out_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    rms_db = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)
    peak_db = 20 * np.log10(np.max(np.abs(y)) + 1e-12)
    print(f"music {out_path}: {DUR:.2f}s 150 BPM rms {rms_db:.1f} dBFS peak {peak_db:.1f} dBFS")


if __name__ == "__main__":
    main()
