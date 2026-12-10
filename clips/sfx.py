"""Clip sound design (Lodestone rules): every sound eases in and out (raised-cosine fades, never a hard edge),
no two hits are identical (random pitch +-6 %, gain +-2 dB, layered variants), effects sit under where a voice
would be (-16 LUFS voice -> effects peak around -20 to -14 dBFS, beds -32 to -26), and the mix is loudness-
normalised, then soft-limited. Driven by the clip's meta.json events and the overlay pass's ui events.
  python sfx.py <meta.json> <ui.json> <style> <out.wav>
"""
import sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "audio"))
import synth as Y
SR = Y.SR
R = np.random.default_rng(int.from_bytes(os.urandom(2), "little"))


def db(x): return 10 ** (x / 20)


def sm(*xs):
    n = max(len(x) for x in xs); out = np.zeros(n)
    for x in xs: out[:len(x)] += x
    return out


def fade(x, a=0.012, r=0.08, shape=1.0):
    n = len(x); ai = min(n, max(1, int(a * SR))); ri = min(n, max(1, int(r * SR)))
    e = np.ones(n); e[:ai] = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, ai))) ** shape
    e[n - ri:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, ri))) ** shape
    return x * e


def vary(x, pitch=0.06):
    """Resample by a random pitch factor (changes length too), so repeats never match."""
    k = 1 + R.uniform(-pitch, pitch); n = int(len(x) / k)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


class Mix:
    def __init__(self, seconds):
        Y.init(seconds); self.T = seconds; self.buf = np.zeros((Y.N, 2))

    def put(self, t, sig, gain_db, pan=0.0, a=0.012, r=0.08, var=True):
        if var: sig = vary(sig); gain_db += R.uniform(-2, 2)
        Y.add(self.buf, max(0, t), fade(sig, a, r), pan, db(gain_db))

    def bed(self, sig, gain_db, t0=0.0, t1=None, a=0.8, r=1.0):
        t1 = t1 or self.T; n = int((t1 - t0) * SR); s = np.resize(sig, n)
        Y.add(self.buf, t0, fade(s, a, r), 0, db(gain_db))

    def duck(self, t0, t1, depth_db=-8, ramp=0.15):
        """Pull everything down before a big hit, so the hit lands (eased, not a cut)."""
        i0, i1 = int(t0 * SR), int(t1 * SR); g = np.ones(len(self.buf)); rp = int(ramp * SR)
        d = db(depth_db); g[i0:i1] = d
        g[max(0, i0 - rp):i0] = np.linspace(1, d, len(g[max(0, i0 - rp):i0]))
        g[i1:i1 + rp] = np.linspace(d, 1, len(g[i1:i1 + rp])); self.buf *= g[:, None]

    def write(self, path, lufs=-16.0):
        x = self.buf[: int(self.T * SR)]
        rms = np.sqrt(np.mean(x ** 2) + 1e-12); x = x * (db(lufs + 3) / rms)  # rough loudness target (K-weighting skipped)
        x = np.tanh(x * 1.1) / np.tanh(1.1) * 0.9  # soft limiter
        import wave
        with wave.open(path, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


# ---- sound pieces
def clack():  # trigger pin knocked out: wood + iron
    return sm(Y.drum(900, 400, 0.12, 0.8, 1.0, 30), Y.noise_burst(0.09, 1500, 7000, 0.001, 0.08, 0.6))
def groan(dur):  # the frame and axle taking the load
    n = int(dur * SR); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * (48 + 14 * t / dur) * t + 0.6 * np.sin(2 * np.pi * 3 * t)) * 0.5
    return sm(Y.lowpass(tone + 0.3 * Y.rng.standard_normal(n), 400), Y.creak(dur, 0.25, 40))[:n] * Y.env(n, dur * 0.4, dur * 0.3)
def rope_whoosh(dur, slow=False):
    w = Y.whoosh(dur, 1.0)
    return Y.lowpass(w, 900) * 1.6 if slow else w
def whistle(dur):  # the stone cutting the air: soft, band-limited, rising then falling
    n = int(dur * SR); t = np.arange(n) / SR
    x = Y.bandpass(Y.rng.standard_normal(n), 500, 1800) * (0.4 + 0.6 * np.sin(np.pi * t / dur))
    return x
def thud():  # the arm hitting its buffer
    return Y.drum(110, 55, 0.6, 0.5, 1.0, 7)
def impact():
    return Y.boom(1.0)
def ui_tick():
    return Y.noise_burst(0.04, 2500, 8000, 0.001, 0.035, 1.0)
def ui_swish(dur=0.35):
    return Y.lowpass(Y.whoosh(dur, 1.0), 2500)
def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR; f = 120 * 2 ** (2 * t / dur)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + Y.bandpass(Y.rng.standard_normal(n), 800, 6000) * (t / dur) * 0.5) * (t / dur) ** 1.5


def pad(dur, notes, vol=1.0, inst="strings"):
    out = np.zeros(int(dur * SR) + SR)
    for nm in notes:
        s = (Y.strings if inst == "strings" else Y.choir)(Y.nt(nm), dur, 1.2, 1.5, 1.0); out[:len(s)] += s
    return out[: int(dur * SR)] * vol


STYLE = {  # bed levels and music per style (dB before loudness normalisation)
    "mustard": dict(wind=-30, music=("pad", ["D2", "A2", "F3"], -24), impact=-4, whistle=-26, ui=None),
    "animagraffs": dict(wind=-36, music=("pad", ["C3", "G3", "E4"], -26), impact=-8, whistle=-28, ui=-26),
    "jaredowen": dict(wind=-34, music=("pluck", ["G3", "B3", "D4", "G4"], -22), impact=-6, whistle=-26, ui=-22),
    "realengineering": dict(wind=-34, music=("pad", ["A2", "E3", "C4"], -25), impact=-7, whistle=-26, ui=-24),
    "primalspace": dict(wind=-34, music=("pad", ["E2", "B2", "G3"], -24), impact=-6, whistle=-26, ui=-24),
    "lodestone": dict(wind=-30, music=("pad", ["D2", "A2", "D3", "F3"], -24), impact=-4, whistle=-24, ui=-24),
}


def build_seq(meta, ui, style, out):
    """Frozen-time build (research/reverse/lenny/RULES.md R7): riser into a freeze hit, a 96 BPM pulse bed, a whoosh
    on each camera whip, a wooden knock or iron clink for every 3-4 landings (6 variants, +-2 semitones, +-3 dB),
    heavy impacts on the locks, then room tone. Every sound fades in and out; nothing above voice peak - 6 dB."""
    fps = meta["fps"]; T = meta["n"] / fps; m = Mix(T); t = lambda f: (f - 1) / fps
    m.put(0.0, riser(t(10)), -16, 0, 0.2, 0.03, var=False)
    m.put(t(10) - 0.12, Y.drum(70, 45, 1.0, 0.3, 1.0, 3), -8, 0, 0.12, 0.6, var=False)
    beat = 60 / 96; pulse = np.zeros(int(T * SR) + SR)
    for k in range(int((T - t(10)) / beat)):
        s1 = Y.drum(58, 40, 0.5, 0.15, 1.0, 9); i0 = int((t(10) + k * beat) * SR); pulse[i0:i0 + len(s1)] += s1[: len(pulse) - i0]
    m.bed(pulse[: int(T * SR)], -24, 0, t(216), 0.1, 0.6)
    m.bed(pad(T, ["D2", "A2", "D3"]), -28, t(10), t(220), 1.0, 0.6)
    for a, b in meta["whips"]:
        mid = t((a + b) / 2); m.put(t(a), ui_swish(t(b) - t(a) + 0.3), -14, R.uniform(-0.6, 0.6), 0.15, 0.3)
    lands = sorted(meta["lands"], key=lambda x: x[1])
    variants = [lambda: Y.drum(240, 90, 0.2, 0.5, 1.0, 16), lambda: Y.drum(180, 80, 0.25, 0.4, 1.0, 14),
                lambda: Y.drum(320, 120, 0.15, 0.6, 1.0, 20), lambda: sm(Y.noise_burst(0.12, 1800, 7000, 0.001, 0.1, 0.8), Y.drum(900, 600, 0.1, 0.2, 0.5, 30)),
                lambda: Y.noise_burst(0.1, 2500, 9000, 0.001, 0.09, 0.7), lambda: Y.drum(140, 70, 0.3, 0.5, 1.0, 12)]
    last_v = -1
    for n_, (s0, l, g, size) in enumerate(lands):
        if n_ % 3 and size < 3: continue
        v = R.integers(0, 6)
        if v == last_v: v = (v + 1) % 6
        last_v = v; m.put(t(l), variants[v](), -24 + min(6, size), R.uniform(-0.5, 0.5), 0.03, 0.2)
    for f in meta["hits"][1:]:
        m.put(t(f) - 0.06, Y.boom(1.0)[: int(1.2 * SR)], -10, 0, 0.06, 0.7)
    m.put(t(meta["hits"][3]), Y.debris(0.6, 1.0), -18, 0.2, 0.02, 0.3)
    m.bed(Y.wind(3, 1.0), -30, t(212), T, 0.6, 0.4)
    m.write(out)


def build(meta, ui, style, out):
    if "lands" in meta: return build_seq(meta, ui, style, out)
    fps = meta["fps"]; T = meta["n"] / fps; ev = meta["events"]; P = STYLE.get(style, STYLE["lodestone"])
    t = lambda f: (f - 1) / fps
    m = Mix(T)
    m.bed(Y.wind(T + 1, 1.0), P["wind"])
    kind, notes, g = P["music"]
    if kind == "pad": m.bed(pad(T, notes), g, 0, T, 1.5, 1.5)
    else:
        seq = np.zeros(int(T * SR) + SR)
        for k in range(int(T * 4)):
            s = vary(Y.pluck(Y.nt(notes[k % len(notes)]), 0.9, 1.0), 0.003); i = int(k * 0.25 * SR); seq[i:i + len(s)] += s[: len(seq) - i]
        m.bed(seq[: int(T * SR)], g, 0, T, 0.6, 1.2)
    tr, rl, ap, im = t(ev["trigger"]), t(ev["release"]), t(ev["apex"]), t(ev["impact"])
    if 0 <= tr < T: m.put(tr, clack(), -12, -0.2, 0.002, 0.06)
    if tr < rl: m.put(tr + 0.05, groan(max(0.4, rl - tr + 0.4)), -16, 0, 0.25, 0.4)
    slow = (ev["release"] - ev["trigger"]) / fps > 2.2  # long gap = slow motion around the release
    m.put(rl - 0.35, rope_whoosh(0.9 if not slow else 1.6, slow), -12, 0.3, 0.15, 0.35)
    m.put(rl + 0.6, thud(), -18, -0.1, 0.004, 0.3)
    if im > rl + 0.5: m.put(rl + 0.2, whistle(min(T, im) - rl - 0.2), P["whistle"], 0.2, 0.6, 0.25, var=False)
    if im < T:
        m.duck(im - 0.25, im - 0.02, -6, 0.2)
        m.put(im, impact(), P["impact"], 0, 0.003, 1.2)
        m.put(im + 0.05, Y.debris(1.8, 1.0), P["impact"] - 8, 0.15, 0.01, 0.8)
        m.put(im + 0.4, Y.debris(1.4, 1.0), P["impact"] - 14, -0.3, 0.05, 0.8)
    for e in ui or []:
        if P["ui"] is None: break
        sig = ui_tick() if e["kind"] == "tick" else ui_swish(e.get("dur", 0.35))
        m.put(e["t"], sig, P["ui"] + e.get("gain", 0), e.get("pan", 0), 0.01, 0.12)
    m.write(out)


if __name__ == "__main__":
    meta = json.load(open(sys.argv[1])); ui = json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else []
    build(meta, ui, sys.argv[3], sys.argv[4])
