"""Original score + sound design for the Warwolf Short v2 (DRAFT). Pure numpy synthesis, no samples, so the
channel owns it outright and Content ID has nothing to match. Run with Blender's bundled Python (it has numpy):
  /Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13 short/score2.py <out_dir>
Writes music.wav and sfx.wav (48 kHz stereo) cut to the EDL in edl2.py."""
import sys, os, wave, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edl2

SR = 48000
E = {e["id"]: e for e in edl2.edl()}
T = sum(e["frames"] for e in edl2.edl()) / edl2.FPS
N = int(T * SR) + SR
rng = np.random.default_rng(7)
def at(sid, frame=0): return E[sid]["start"] + frame / edl2.FPS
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

# ---------------- MUSIC ----------------
M = np.zeros((N, 2)); BEAT = 60 / 96
def chord_pad(t0, dur, notes, vol, inst=strings, **kw):
    for i, nm in enumerate(notes): add(M, t0, inst(nt(nm), dur, vol=vol, **kw), pan=(i - len(notes) / 2) * 0.25)

PROG = [("D2", ["D3", "A3", "F4"]), ("Bb1", ["Bb2", "F3", "D4"]), ("F2", ["F3", "C4", "A4"]), ("C2", ["C3", "G3", "E4"])]
PROG_B = [("D2", ["D3", "A3", "F4"]), ("Bb1", ["Bb2", "F3", "D4"]), ("G1", ["G2", "D3", "Bb3"]), ("A1", ["A2", "E3", "C#4"])]

# A: hook (0 - s02): a hit, a low swell, the creak of the arm is in the sfx
add(M, 0.0, drum(70, 38, 2.5, 0.6, 1.0, 2.2)); add(M, 0.0, brass(nt("D2"), 2.6, 0.05, 0.9, 0.5)); add(M, 0.0, brass(nt("A2"), 2.6, 0.05, 0.9, 0.35))
# B: establishing (s02 - s06): ostinato + pads through the progression
t, i = at("s02"), 0
while t < at("s06") - 0.1:
    root, ch = PROG[i % 4]; dur = min(4 * BEAT, at("s06") - t)
    chord_pad(t, dur + 0.5, ch, 0.09, a=0.6, r=0.7)
    add(M, t, strings(nt(root), dur + 0.3, 0.05, 0.3, 0.22, 0.6))
    for k in range(8):  # eighth-note low string pulse
        tk = t + k * BEAT / 2
        if tk < at("s06") - 0.05: add(M, tk, strings(nt(root) * 2, BEAT / 2 * 0.8, 0.01, 0.08, 0.09), pan=-0.2)
    for k, nm in enumerate([ch[0], ch[1], ch[2], ch[1]]):  # harp arpeggio
        add(M, t + k * BEAT, pluck(nt(nm) * 2, 1.4, 0.12), pan=0.35)
    t += 4 * BEAT; i += 1
for k in range(4):  # frame-drum heartbeat under 'four months'
    add(M, at("s05") + 0.4 + k * BEAT * 2, drum(130, 80, 0.5, 0.3, 0.22, 9))
# C: 'But King Edward... says no': drop out, single stab on 'no'
t_no = edl2.V([w for w in edl2.words() if w["text"] == "no"][0]["start"])
add(M, at("s06"), strings(nt("D2"), t_no - at("s06") + 0.2, 0.3, 0.4, 0.18))
add(M, t_no, drum(80, 40, 2.0, 0.5, 0.9, 3)); add(M, t_no, brass(nt("D3"), 0.9, 0.02, 0.6, 0.45)); add(M, t_no, brass(nt("A2"), 0.9, 0.02, 0.6, 0.4))
# D: build (s07 - s09): taiko quarters, 16th ostinato rising
t, i = at("s07"), 0
while t < at("s09") - 0.1:
    root, ch = PROG_B[i % 4]; dur = min(4 * BEAT, at("s09") - t); g = 0.5 + 0.5 * (t - at("s07")) / (at("s09") - at("s07"))
    chord_pad(t, dur + 0.4, ch, 0.11 * g, a=0.3, r=0.5)
    for k in range(16):
        tk = t + k * BEAT / 4
        if tk < at("s09") - 0.05: add(M, tk, strings(nt(root) * 2, BEAT / 4 * 0.7, 0.005, 0.04, 0.08 * g), pan=0.2 * (-1) ** k)
    for k in range(4):
        tk = t + k * BEAT
        if tk < at("s09") - 0.05: add(M, tk, drum(95, 48, 0.9, 0.4, 0.45 * g, 5), pan=-0.1)
    t += 4 * BEAT; i += 1
# E: 'They called it the War Wolf' -> full groove to the release
t_war = edl2.V([w for w in edl2.words() if w["text"] == "War"][0]["start"])
add(M, t_war, drum(65, 34, 3.0, 0.7, 1.1, 1.8)); add(M, t_war, choir(nt("D3"), 3.2, 0.05, 2.0, 0.5)); add(M, t_war, choir(nt("A3"), 3.2, 0.05, 2.0, 0.4))
add(M, t_war, brass(nt("D2"), 2.8, 0.03, 1.4, 0.6))
MOTIF = [("D4", 1), ("F4", 1), ("E4", 0.5), ("D4", 0.5), ("C4", 1), ("D4", 2), ("A3", 2)]
t, i = at("s10"), 0
while t < at("s15") - 0.05:
    root, ch = PROG_B[i % 4]; dur = min(4 * BEAT, at("s15") - t); g = 0.6 + 0.4 * (t - at("s10")) / (at("s15") - at("s10"))
    chord_pad(t, dur + 0.4, ch, 0.1 * g, a=0.15, r=0.4)
    add(M, t, strings(nt(root), dur + 0.2, 0.05, 0.3, 0.25 * g, 0.6))
    for k in range(8):
        tk = t + k * BEAT / 2
        if tk >= at("s15") - 0.05: break
        add(M, tk, drum(100 if k % 2 else 85, 46, 0.7, 0.35, (0.55 if k % 4 == 0 else 0.28) * g, 6), pan=0.15 * (-1) ** k)
    t += 4 * BEAT; i += 1
tm = at("s12") - 2 * BEAT
for nm, b in MOTIF * 2:  # the Warwolf motif on low brass, twice
    if tm > at("s15") - 0.2: break
    add(M, tm, brass(nt(nm) / 2, b * BEAT * 0.95, 0.06, 0.15, 0.32), pan=-0.15); tm += b * BEAT
# F: stone flight - the peak (no voice)
t0, t1 = at("s15"), at("s16")
for nm in ("D3", "F3", "A3", "D4"): add(M, t0, choir(nt(nm), t1 - t0 + 0.6, 0.2, 0.6, 0.45))
for nm in ("D2", "A2", "D3"): add(M, t0, brass(nt(nm), t1 - t0, 0.15, 0.5, 0.4))
for k in range(int((t1 - t0) / (BEAT / 2))): add(M, t0 + k * BEAT / 2, drum(90, 44, 0.8, 0.5, 0.6 + 0.3 * (k % 2 == 0), 5))
# G: chronicle - near silence, high tremolo + heartbeat
add(M, at("s16"), strings(nt("A5"), at("s17") - at("s16") + 0.3, 0.4, 0.4, 0.05) * (1 + 0.6 * np.sin(2 * np.pi * 11 * np.arange(int((at("s17") - at("s16") + 0.3) * SR)) / SR)))
for k in range(3): add(M, at("s16") + 0.3 + k * 0.9, drum(70, 45, 0.6, 0.1, 0.3, 7))
# H: impacts (sfx carry them) with low brass hits
for fh in (30, 64):
    th = at("s17", fh); add(M, th, brass(nt("D2"), 1.4, 0.01, 1.0, 0.55)); add(M, th, brass(nt("Ab2"), 1.4, 0.01, 1.0, 0.35))
# I: resolve, then riser into the loop
add(M, at("s18"), strings(nt("D2"), at("s19") - at("s18") + 1.2, 0.8, 1.2, 0.22))
chord_pad(at("s18"), 2.4, ["D3", "F3", "A3"], 0.08, inst=choir, a=0.6, r=1.0)
chord_pad(at("s18") + 2.0, 2.6, ["Bb2", "D3", "F3"], 0.08, inst=choir, a=0.6, r=1.0)
for k, nm in enumerate(["D4", "A3", "F3", "D3", "A2"]): add(M, at("s18") + 0.3 + k * BEAT, pluck(nt(nm), 1.8, 0.14), pan=0.3)
nr = int(LOOPR := (at("s19", 29) - at("s19")) * SR); tr = np.arange(nr) / SR
riser = bandpass(rng.standard_normal(nr), 300, 2500) * (tr / tr[-1]) ** 2 * 0.25
add(M, at("s19"), riser)
M = reverb(M, 2.6, 0.3)

# ---------------- SFX ----------------
S = np.zeros((N, 2))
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

add(S, 0.05, creak(0.9, 0.35), -0.2); add(S, at("s01", 18), whoosh(1.0, 0.6), 0.2); add(S, at("s01", 27), noise_burst(0.12, 400, 3000, 0.001, 0.1, 0.5))
add(S, 0.0, crowd(at("s02"), 0.06))
add(S, at("s02"), wind(at("s03") - at("s02") + 0.3, 0.14)); add(S, at("s02"), noise_burst(1.6, 200, 1200, 0.1, 0.8, 0.05), 0.4)  # flag flap
add(S, at("s03"), wind(at("s04") - at("s03"), 0.1)); add(S, at("s03") + 0.35, thump(0.45))  # date card lands
add(S, at("s04"), scratch(1.6, 0.1)); add(S, at("s04") + 1.2, thump(0.4)); add(S, at("s04") + 1.6, scratch(0.8, 0.12))
add(S, at("s05"), wind(at("s06") - at("s05"), 0.16)); add(S, at("s05") + 2.6, ticks(1.0, 12, 0.12))  # counters
add(S, at("s06"), crowd(at("s07") - at("s06"), 0.05))
add(S, at("s07"), crowd(at("s09") - at("s07"), 0.07)); add(S, at("s07") + 0.5, creak(1.5, 0.2), 0.3)
for k in range(5): add(S, at("s07") + 0.8 + k * 0.7, thump(0.12), 0.5 * (-1) ** k)  # mallets
add(S, at("s09"), scratch(at("s10") - at("s09"), 0.12))
add(S, at("s10") + 0.4, ticks(0.9, 20, 0.12))
add(S, at("s11"), lowpass(rng.standard_normal(int((at("s12") - at("s11")) * SR)), 180) * 0.25 * env(int((at("s12") - at("s11")) * SR), 0.3, 0.5))  # cart rumble
add(S, at("s12"), creak(1.8, 0.35)); add(S, at("s12") + 0.3, lowpass(rng.standard_normal(int(1.6 * SR)), 120) * env(int(1.6 * SR), 0.4, 0.6) * 0.4)
add(S, at("s13", 22), whoosh(0.8, 0.7), -0.3)
add(S, at("s14", 30), whoosh(0.9, 0.7), 0.3); add(S, at("s14", 40), noise_burst(0.1, 600, 5000, 0.001, 0.08, 0.6))
n15 = int((at("s16") - at("s15")) * SR); t15 = np.arange(n15) / SR  # the stone's whistle
add(S, at("s15"), np.sin(2 * np.pi * np.cumsum(900 - 300 * t15 / t15[-1]) / SR) * np.sin(np.pi * t15 / t15[-1]) * 0.05 + wind(n15 / SR, 0.12))
add(S, at("s16"), noise_burst(0.35, 800, 6000, 0.01, 0.3, 0.2)); add(S, at("s16") + 0.6, scratch(1.4, 0.1))  # page turn + quill
for fh in (30, 64): add(S, at("s17", fh), boom(0.9)); add(S, at("s17", fh) + 0.05, debris(1.8, 0.45))
add(S, at("s17"), whoosh(1.2, 0.4))
add(S, at("s18"), wind(at("s19") - at("s18") + 0.5, 0.14))
S = reverb(S, 1.4, 0.18, 5000)

def write(path, x, peak=0.89):
    x = x[: int(T * SR)]; x = x / (np.abs(x).max() + 1e-9) * peak
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True); write(os.path.join(out, "music.wav"), M); write(os.path.join(out, "sfx.wav"), S)
print("score", round(T, 2), "s ->", out)
