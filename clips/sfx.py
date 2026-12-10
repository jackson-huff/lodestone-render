"""Clip sound design (Lodestone rules), recorded CC0 effects only (audio/samples.py): every sound eases in and out (raised-cosine fades, never a hard edge),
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
        # level to the loudest moment, not the average: the loudest 0.4 s sits at -18 dBFS RMS, which keeps every effect
        # under where the -16 LUFS voice will sit and leaves the beds quiet (no global boost of quiet clips)
        w = int(0.4 * SR); e = np.convolve(np.mean(x ** 2, axis=1), np.ones(w) / w, "valid"); x = x * (db(-18) / np.sqrt(e.max() + 1e-12))
        x = np.tanh(x * 1.1) / np.tanh(1.1) * 0.9  # soft limiter
        import wave
        with wave.open(path, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


# ---- recorded sounds (CC0 libraries, assets/sfx_src/SOURCES.md); nothing below is synthesised
import samples as SA
_B = {}
def bank(name):
    pats = dict(clack=("impactwood*", "wood_hit_*", "sfx100v2_wood_hit_*", "bfh1_wood_hit_*"),
                iron=("metal_hit_*", "sfx100v2_metal_hit_*", "bfh1_metal_hit_*"),
                creak=("wood_squeak_*", "wood_cracking_*", "crack0*", "tree_creak.flac"),
                swish=("swish-*.wav",), air=("sfx100v2_air_01.ogg",),
                thud=("wood_slam_*", "wood_falling_*", "bfh1_wood_breaking_*"),
                rock=("bfh1_rock_breaking_*", "bfh1_breaking_*", "bfh1_rock_hit_*"),
                debris=("bfh1_rock_falling_*",), rumble=("low-rumbling-*", "sfx100v2_thunder_01.ogg"),
                knock=("wood_hammer_*", "hammer_*", "impactwood*", "wood_hit_*", "sfx100v2_footstep_wood_*"),
                tick=("sfx100v2_switch_*", "keys_0*"),
                wind=("wind background noise 2.wav", "park_ambience_wind.wav", "wind_pack/**/*.*"))[name]
    if name not in _B: _B[name] = SA.Bank(SR, *pats, rng=R)
    return _B[name]


def rs(x, k):
    """Play a recording k times faster (k < 1: lower and longer), as tape would."""
    n = max(2, int(len(x) / k)); return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def fit(x, dur):
    n = int(dur * SR); return x[:n] if len(x) >= n else np.concatenate([x, np.zeros(n - len(x))])


def clack():  # trigger pin knocked out: a wood knock with an iron ring under it
    return sm(bank("clack").pick(), 0.35 * bank("iron").pick())
def groan(dur):  # the frame and axle taking the load: a real timber creak, slowed to the size of the machine
    return fit(rs(bank("creak").pick(), R.uniform(0.55, 0.75)), dur)
def rope_whoosh(dur, slow=False):  # sling and arm through the air: a recorded swish, slowed so it is heavy
    w = sm(rs(bank("swish").pick(), R.uniform(0.35, 0.5) * (0.6 if slow else 1)), 0.5 * rs(bank("swish").pick(), R.uniform(0.5, 0.7)))
    return Y.lowpass(w, 2200)
def whistle(dur):  # the stone in the air: recorded air rush, band-limited, swelling then falling away
    x = fit(np.resize(rs(bank("air").pick(), R.uniform(0.8, 1.0)), int(dur * SR)), dur); n = len(x); t = np.arange(n) / SR
    return Y.bandpass(x, 400, 2200) * (0.35 + 0.65 * np.sin(np.pi * t / max(dur, 1e-3)))
def thud():  # the arm hitting its buffer
    return Y.lowpass(rs(bank("thud").pick(), R.uniform(0.6, 0.8)), 1800)
def rumble(dur=1.6):  # a stretch of a recorded low rumble, faded so it never drones
    return fade(Y.lowpass(fit(bank("rumble").segment_or_pick(dur), dur), 300), 0.02, dur * 0.7)
def impact():  # stone into wall: recorded rock break, a slowed copy for weight, and a short low rumble tail
    a = bank("rock").pick(); return sm(a, 0.8 * Y.lowpass(rs(bank("rock").pick(), 0.55), 900), 0.9 * rumble(1.8))
def debris(): return bank("debris").pick()
def ui_tick(): return bank("tick").pick()[: int(0.15 * SR)]
def ui_swish(dur=0.35): return fit(Y.lowpass(rs(bank("swish").pick(), R.uniform(0.7, 0.9)), 3000), max(dur, 0.2))
def wind_bed(dur): return Y.lowpass(bank("wind").segment(dur), 2500)


STYLE = {  # bed levels and music per style (dB before loudness normalisation)
    "mustard": dict(wind=-30, impact=-4, whistle=-26, ui=None),
    "animagraffs": dict(wind=-34, impact=-8, whistle=-28, ui=-26),
    "jaredowen": dict(wind=-32, impact=-6, whistle=-26, ui=-22),
    "realengineering": dict(wind=-32, impact=-7, whistle=-26, ui=-24),
    "primalspace": dict(wind=-32, impact=-6, whistle=-26, ui=-24),
    "lodestone": dict(wind=-30, impact=-4, whistle=-24, ui=-24),
}


def build_seq(meta, ui, style, out):
    """Frozen-time build, recorded sounds only: a low rumble and rock hit on the freeze, a slowed swish on each camera
    whip, a different wooden knock for every few landings (shuffled deck, never the same twice running), heavy timber
    slams on the big locks, wind as room tone. Every sound fades in and out; nothing above voice peak - 6 dB."""
    fps = meta["fps"]; T = meta["n"] / fps; m = Mix(T); t = lambda f: (f - 1) / fps
    m.bed(wind_bed(T + 1), -32, 0, T, 1.0, 1.0)
    m.put(t(10) - 0.1, rumble(2.0), -14, 0, 0.25, 0.8)
    for a, b in meta["whips"]:
        m.put(t(a), rope_whoosh(t(b) - t(a) + 0.3), -16, R.uniform(-0.6, 0.6), 0.15, 0.3)
    lands = sorted(meta["lands"], key=lambda x: x[1])
    for n_, (s0, l, g, size) in enumerate(lands):
        if n_ % 3 and size < 3: continue
        m.put(t(l), bank("knock").pick(), -26 + min(6, size), R.uniform(-0.5, 0.5), 0.005, 0.15)
    for f in meta["hits"][1:]:
        m.put(t(f) - 0.03, sm(thud(), 0.6 * rumble(1.2)), -14, 0, 0.02, 0.6)
    m.put(t(meta["hits"][3]), debris(), -20, 0.2, 0.01, 0.3)
    m.write(out)


def build(meta, ui, style, out):
    if "lands" in meta: return build_seq(meta, ui, style, out)
    fps = meta["fps"]; T = meta["n"] / fps; ev = meta["events"]; P = STYLE.get(style, STYLE["lodestone"])
    t = lambda f: (f - 1) / fps
    m = Mix(T)
    m.bed(wind_bed(T + 1), P["wind"])
    tr, rl, ap, im = t(ev["trigger"]), t(ev["release"]), t(ev["apex"]), t(ev["impact"])
    if 0 <= tr < T: m.put(tr, clack(), -18, -0.2, 0.004, 0.08)
    if tr < rl: m.put(tr + 0.05, groan(min(1.4, max(0.4, rl - tr))), -22, 0, 0.2, 0.5)
    slow = (ev["release"] - ev["trigger"]) / fps > 2.2  # long gap = slow motion around the release
    m.put(rl - 0.35, rope_whoosh(0.9 if not slow else 1.6, slow), -6, 0.3, 0.12, 0.35)
    m.put(rl + 0.6, thud(), -18, -0.1, 0.004, 0.3)
    if im > rl + 0.5: m.put(rl + 0.2, whistle(min(T, im) - rl - 0.2), P["whistle"] + 10, 0.2, 0.6, 0.25, var=False)
    if im < T:
        m.duck(im - 0.25, im - 0.02, -6, 0.2)
        m.put(im, impact(), P["impact"], 0, 0.003, 1.2)
        m.put(im + 0.05, debris(), P["impact"] - 8, 0.15, 0.01, 0.6)
        m.put(im + 0.35, debris(), P["impact"] - 13, -0.3, 0.03, 0.6)
    for e in ui or []:
        if P["ui"] is None: break
        sig = ui_tick() if e["kind"] == "tick" else ui_swish(e.get("dur", 0.35))
        m.put(e["t"], sig, P["ui"] + e.get("gain", 0), e.get("pan", 0), 0.01, 0.12)
    m.write(out)


if __name__ == "__main__":
    meta = json.load(open(sys.argv[1])); ui = json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else []
    build(meta, ui, sys.argv[3], sys.argv[4])
