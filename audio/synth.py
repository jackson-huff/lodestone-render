"""Lodestone synth kit (DRAFT): numpy-only instruments, effects and a reverb. Shared by every score script.
Call init(total_seconds) first; it sets N and the module-level buffers' size."""
import math, wave
import numpy as np
SR = 48000
N = SR
rng = np.random.default_rng(7)
def init(seconds):
    global N; N = int(seconds * SR) + SR
def nt(name):  # note name -> Hz, e.g. D2, Bb3
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
    n, o = name[:-1], int(name[-1]); return 440 * 2 ** ((names[n] + 12 * (o + 1) - 69) / 12)

def env(n, a, r, sustain=1.0):
    e = np.ones(n) * sustain; ai = max(1, int(a * SR)); ri = max(1, int(r * SR))
    e[:ai] = np.linspace(0, sustain, ai) if ai < n else np.linspace(0, sustain, n)[:ai][:n]
    if ri < n: e[-ri:] *= np.linspace(1, 0, ri) ** 2
    return e

def add(buf, t0, sig, pan=0.0, gain=1.0):
    i = int(t0 * SR); j = min(N, i + len(sig))
    if i >= N or j <= 0: return
    s = sig[:j - i] * gain; l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i:j, 0] += s * l * 1.414; buf[i:j, 1] += s * r * 1.414

def additive(f, dur, harm, vib=0.0, bright=None, detune=0.0):
    """Band-limited tone from a harmonic amplitude list; bright(t) in 0..1 tilts the spectrum over time."""
    n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * f * (t + (vib * np.sin(2 * np.pi * 5.2 * t) / (2 * np.pi * 5.2) if vib else 0))
    out = np.zeros(n)
    for h, a in enumerate(harm, 1):
        if f * h > 16000 or a == 0: continue
        amp = a * (bright ** (h - 1) if bright is not None else 1)
        out += amp * np.sin(h * ph * (1 + detune * (h % 3 - 1)))
    return out

SAW = [1 / h for h in range(1, 24)]
def strings(f, dur, a=0.4, r=0.6, vol=1.0, bright=0.75):
    sig = sum(additive(f * (1 + d), dur, [x * math.exp(-h / 7) for h, x in enumerate(SAW, 1)], vib=0.004) for d in (-0.003, 0, 0.0035))
    return sig * env(len(sig), a, r) * vol / 3

def brass(f, dur, a=0.25, r=0.4, vol=1.0):
    n = int(dur * SR); e = env(n, a, r); out = np.zeros(n); t = np.arange(n) / SR
    for h in range(1, 18):  # brightness follows loudness: the 'blat' of brass
        out += (1 / h) * np.sin(2 * np.pi * f * h * t + 0.3 * np.sin(2 * np.pi * 5 * t)) * e ** (1 + h * 0.35)
    return out * vol

def choir(f, dur, a=0.8, r=1.2, vol=1.0):
    form = [(700, 130), (1220, 70), (2600, 160)]  # vowel 'ah'
    n = int(dur * SR); out = np.zeros(n)
    for d in (-0.004, 0.0, 0.003, 0.006):
        ff = f * (1 + d); harm = []
        for h in range(1, 40):
            fh = ff * h; harm.append(sum(math.exp(-((fh - fc) / bw) ** 2 / 2) * g for (fc, bw), g in zip(form, (1, 0.6, 0.25))) + 0.02 / h)
        out += additive(ff, dur, harm, vib=0.006)
    return out * env(n, a, r) * vol / 4

def pluck(f, dur=1.6, vol=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; out = np.zeros(n)
    for h in range(1, 14):
        out += (1 / h ** 1.2) * np.sin(2 * np.pi * f * h * t * (1 + 0.0004 * h * h)) * np.exp(-t * (2.2 + h * 1.1))
    out[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return out * vol

def lowpass(x, fc):
    X = np.fft.rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (fr / fc) ** 4); return np.fft.irfft(X, len(x))
def bandpass(x, lo, hi):
    X = np.fft.rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (fr / hi) ** 4) * (1 - 1 / np.sqrt(1 + (fr / lo) ** 4)); return np.fft.irfft(X, len(x))

def drum(f0=90, f1=42, dur=1.4, noise=0.4, vol=1.0, decay=4.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 18); body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * decay)
    nz = lowpass(rng.standard_normal(n), 900) * np.exp(-t * 30) * noise
    return np.tanh((body + nz) * 1.6) * vol

def reverb(x, secs=2.4, wet=0.25, damp=3000):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = lowpass(rng.standard_normal(n), damp) * np.exp(-t * 6.9 / secs); ir /= np.sqrt((ir ** 2).sum())
    out = np.zeros_like(x)
    for c in range(2):
        L = len(x) + n; F = 1 << (L - 1).bit_length()
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c], F) * np.fft.rfft(np.roll(ir, c * 97), F), F)[:len(x)]
    return x * (1 - wet) + out * wet * 2.2


# ---------------- SFX ----------------
def noise_burst(dur, lo, hi, a=0.005, r=None, vol=1.0):
    n = int(dur * SR); x = bandpass(rng.standard_normal(n), lo, hi); return x * env(n, a, r or dur * 0.8) * vol
def whoosh(dur=0.9, vol=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; x = rng.standard_normal(n)
    out = np.zeros(n)  # sweeping band: render in 8 slices with rising centre
    for k in range(8):
        sl = slice(k * n // 8, (k + 1) * n // 8); fc = 300 + 2200 * (k / 7)
        out[sl] = bandpass(x, fc * 0.6, fc * 1.6)[sl]
    return out * np.sin(np.pi * t / dur) ** 2 * vol
def creak(dur=1.2, vol=0.3, f=55):
    n = int(dur * SR); t = np.arange(n) / SR
    pulses = (np.sin(2 * np.pi * (f + 15 * np.sin(2 * np.pi * 0.7 * t)) * t) > 0.97).astype(float)
    return bandpass(pulses * rng.uniform(0.5, 1, n), 300, 3500) * env(n, 0.1, 0.3) * vol * 3
def boom(vol=1.0):
    d = drum(55, 28, 2.5, 1.0, vol, 1.6); d[: int(1.8 * SR)] += noise_burst(1.8, 60, 4000, 0.002, 1.6, vol * 0.5); return d
def debris(dur=1.6, vol=0.4):
    out = np.zeros(int(dur * SR))
    for _ in range(40):
        i = int(rng.uniform(0, dur - 0.15) * SR); c = noise_burst(0.08, 800, 6000, 0.001, 0.07, rng.uniform(0.2, 1))
        out[i:i + len(c)] += c
    return out * env(len(out), 0.01, dur * 0.6) * vol
def wind(dur, vol=0.12):
    n = int(dur * SR); t = np.arange(n) / SR
    return bandpass(rng.standard_normal(n), 150, 900) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * t)) * env(n, 0.5, 0.8) * vol
def crowd(dur, vol=0.08):
    n = int(dur * SR); t = np.arange(n) / SR
    return bandpass(rng.standard_normal(n), 250, 1400) * (0.7 + 0.3 * np.sin(2 * np.pi * 3.1 * t) * np.sin(2 * np.pi * 0.4 * t)) * env(n, 0.3, 0.5) * vol
def scratch(dur, vol=0.12):  # quill on parchment
    n = int(dur * SR); t = np.arange(n) / SR
    return bandpass(rng.standard_normal(n), 2500, 9000) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 6 * t))) * env(n, 0.02, 0.1) * vol
def thump(vol=0.5): return drum(140, 70, 0.4, 0.6, vol, 12)
def ticks(dur, rate, vol=0.2):
    out = np.zeros(int(dur * SR))
    for k in range(int(dur * rate)):
        c = noise_burst(0.03, 2000, 7000, 0.0005, 0.025, vol); i = int(k / rate * SR); out[i:i + len(c)] += c[:len(out) - i]
    return out


def write(path, x, seconds, peak=0.89):
    x = x[: int(seconds * SR)]; x = x / (np.abs(x).max() + 1e-9) * peak
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())
