"""Original score + sound design for the long Warwolf video (DRAFT). Same numpy kit as the Short (audio/synth.py),
laid out on the long EDL so every cue lands on a cut. Run with Blender's Python (it has numpy):
  /Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13 long/score_long.py <out_dir>"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "audio"))
import edl_long as E
import synth as Y
from synth import nt, add, strings, brass, choir, pluck, drum, boom, whoosh, creak, debris, wind, crowd, scratch, thump, ticks, noise_burst, lowpass, bandpass, reverb

ED = E.edl(); T = sum(e["frames"] for e in ED) / E.FPS; Y.init(T); N = Y.N; SR = Y.SR; rng = Y.rng
S = {e["id"]: e["start"] for e in ED}; D = {e["id"]: e["frames"] / E.FPS for e in ED}
def end(sid): return S[sid] + D[sid]
def span(a, b): return S[a], end(b)
M = np.zeros((N, 2)); X = np.zeros((N, 2)); BEAT = 60 / 84

def pad(t0, t1, notes, vol, inst=strings, **kw):
    for i, n in enumerate(notes): add(M, t0, inst(nt(n), t1 - t0 + 0.6, vol=vol, **kw), pan=(i - len(notes) / 2) * 0.25)

def progression(t0, t1, prog, vol, pulse=0, drums=0.0, harp=0.0, bars=4):
    t, i = t0, 0
    while t < t1 - 0.1:
        root, ch = prog[i % len(prog)]; dur = min(bars * BEAT, t1 - t)
        pad(t, t + dur, ch, vol, a=0.5, r=0.7); add(M, t, strings(nt(root), dur + 0.3, 0.2, 0.4, vol * 2.2, 0.6))
        for k in range(int(dur / (BEAT / max(1, pulse))) if pulse else 0):
            add(M, t + k * BEAT / pulse, strings(nt(root) * 2, BEAT / pulse * 0.8, 0.01, 0.06, vol * 0.8), pan=0.2 * (-1) ** k)
        for k in range(int(dur / BEAT) if drums else 0):
            add(M, t + k * BEAT, drum(95, 46, 0.8, 0.35, drums * (1 if k % 4 == 0 else 0.55), 5), pan=-0.1)
        for k, n in enumerate((ch * 2)[:int(dur / BEAT)] if harp else []):
            add(M, t + k * BEAT, pluck(nt(n) * 2, 1.4, harp), pan=0.35)
        t += bars * BEAT; i += 1

DM = [("D2", ["D3", "A3", "F4"]), ("Bb1", ["Bb2", "F3", "D4"]), ("F2", ["F3", "C4", "A4"]), ("C2", ["C3", "G3", "E4"])]
DM2 = [("D2", ["D3", "A3", "F4"]), ("Bb1", ["Bb2", "F3", "D4"]), ("G1", ["G2", "D3", "Bb3"]), ("A1", ["A2", "E3", "C#4"])]
DOR = [("D2", ["D3", "A3", "F4"]), ("G1", ["G2", "B2", "D4"]), ("D2", ["D3", "A3", "F4"]), ("C2", ["C3", "G3", "E4"])]
MOTIF = [("D4", 1), ("F4", 1), ("E4", 0.5), ("D4", 0.5), ("C4", 1), ("D4", 2), ("A3", 2)]
def motif(t0, t1, vol, octave=0.5, inst=brass):
    t = t0
    for n, b in MOTIF * 3:
        if t + b * BEAT > t1: break
        add(M, t, inst(nt(n) * octave, b * BEAT * 0.95, vol=vol) if inst is not brass else brass(nt(n) * octave, b * BEAT * 0.95, 0.06, 0.15, vol), pan=-0.15); t += b * BEAT

def night(t0, t1, vol=0.1):  # fire crackle, crickets, low wind
    n = int((t1 - t0) * SR); tt = np.arange(n) / SR
    crack = np.zeros(n)
    for _ in range(int((t1 - t0) * 9)):
        i = rng.integers(0, max(1, n - 3000)); c = noise_burst(0.02, 1500, 7000, 0.0005, 0.018, rng.uniform(0.2, 1)); crack[i:i + len(c)] += c
    chirp = np.sin(2 * np.pi * 4300 * tt) * (np.sin(2 * np.pi * 26 * tt) > 0.6) * (np.sin(2 * np.pi * 0.7 * tt) > 0.2) * 0.04
    add(X, t0, crack * vol * 2.2 + chirp * vol * 3, 0.3); add(X, t0, wind(t1 - t0, vol * 0.8), -0.3)

def W_(word, chunk, fb):  # video time of a narration word (falls back to a shot-relative time)
    t = E.wt(word, chunk); return t if t is not None else fb

# --- cold open: the night watch -> assembly -> the refusal -> title
a, b = span("L01", "L02c"); night(a, b + 0.5)
add(M, a, strings(nt("D2"), b - a + 1, 2.0, 1.5, 0.16)); add(M, a, strings(nt("A2"), b - a + 1, 3.0, 1.5, 0.08))
for k, n in enumerate(["D4", "A3", "F3", "A3", "D4", "E4", "F4", "E4"] * 4):
    tk = a + 2 + k * BEAT * 1.5
    if tk < b: add(M, tk, pluck(nt(n), 1.8, 0.1), pan=0.3)
a, b = span("L03", "L03b")
progression(a, b, DM, 0.07, pulse=2, harp=0.08)
for k in range(10): add(X, S["L03"] + 0.4 + k * D["L03"] / 11, thump(0.25), 0.4 * (-1) ** k)  # parts land
add(X, S["L03b"], wind(D["L03b"], 0.1))
a, b = span("L04", "L04b"); add(M, a, strings(nt("D2"), b - a + 0.5, 0.3, 0.6, 0.15))
tno = W_("no", 4, a + 2.0); add(M, tno, drum(80, 40, 2.0, 0.5, 0.9, 3)); add(M, tno, brass(nt("D3"), 0.9, 0.02, 0.6, 0.4))
tt = end("L04b") - 2.2  # the title card
add(M, tt, drum(65, 34, 3.0, 0.7, 1.1, 1.8))
for n in ("D3", "A3", "D4"): add(M, tt, choir(nt(n), 3.6, 0.05, 2.0, 0.4))
motif(tt + 0.1, tt + 3.4, 0.3)
# --- 1298 -> six more years
a, b = span("L05", "L06"); progression(a, b, DM2, 0.06, drums=0.35); add(X, a, scratch(1.6, 0.1))
for k in range(int((b - a) / (BEAT * 2))): add(M, a + 0.5 + k * BEAT * 2, drum(60, 35, 1.6, 0.3, 0.6, 2.5))  # distant war drums
add(X, S["L06"], wind(D["L06"], 0.08))
# --- the siege: Stirling, the rock, twelve engines, four months
a, b = span("L07", "L09"); progression(a, b, DM, 0.07, pulse=2, drums=0.3, harp=0.06)
add(X, S["L07"], wind(D["L07"], 0.1)); add(X, S["L08"], crowd(D["L08"], 0.06))
for i in range(5):  # the bombardment: each engine's stone lands
    th = S["L09"] + (10 + i * int(D["L09"] * E.FPS / 6) + 46) / E.FPS
    if th < end("L09"): add(X, th, boom(0.6), -0.3 + i * 0.15); add(X, th - 1.4, whoosh(1.2, 0.35), 0.2)
add(X, S["L09"], noise_burst(D["L09"], 80, 900, 0.8, 1.0, 0.08))  # fire roar
# --- gunpowder ingredients: sparse pizzicato
a, b = span("L10", "L10"); add(M, a, strings(nt("D2"), b - a + 0.3, 0.2, 0.3, 0.12))
for k, n in enumerate(["D4", "F4", "A4", "G4", "F4", "E4", "D4"]):
    if a + 0.3 + k * BEAT / 2 < b: add(M, a + 0.3 + k * BEAT / 2, pluck(nt(n), 0.8, 0.12), 0.2)
# --- 'And still, the castle doesn't fall.'
a = S["L11"]; add(M, a, drum(65, 34, 2.2, 0.5, 0.8, 2.2)); add(M, a, brass(nt("D2"), D["L11"], 0.02, 0.8, 0.35)); add(X, a, wind(D["L11"], 0.14))
# --- building the Warwolf
a, b = span("L12", "L14"); progression(a, b, DM2, 0.08, pulse=4, drums=0.35)
for k in range(int((b - a) / 0.6)): add(X, a + 0.3 + k * 0.6, thump(0.1 + 0.05 * (k % 3)), 0.5 * (-1) ** k)  # mallets
add(X, S["L14"], lowpass(rng.standard_normal(int(D["L14"] * SR)), 180) * 0.25)  # cart rumble
a = S["L15"]; add(M, a + 0.2, drum(65, 34, 3.0, 0.7, 1.1, 1.8))
for n in ("D3", "A3", "D4"): add(M, a + 0.2, choir(nt(n), D["L15"] + 1.0, 0.05, 2.0, 0.45))
add(M, a + 0.2, brass(nt("D2"), 2.8, 0.03, 1.4, 0.6)); add(X, a, scratch(D["L15"] * 0.7, 0.1))
# --- how it works: curious and light, then building without a break into the full-size firing (L24)
a, b = span("L16", "L19b"); progression(a, b, DOR, 0.05, harp=0.09)
add(X, a, ticks(b - a, 2.8, 0.06))
add(X, S["L18"] + 0.5, creak(1.6, 0.25)); add(X, S["L19"], creak(D["L19"] * 0.85, 0.18), 0.3)
tp = W_("pin", 19, S["L19b"] + 1.0); add(X, tp + 0.15, noise_burst(0.06, 1500, 8000, 0.0005, 0.05, 0.6))  # the pin
a, b = span("L20", "L23"); progression(a, b, DOR, 0.06, pulse=2, harp=0.07, drums=0.2)
fw = lambda sid, u: S[sid] + int(D[sid] * E.FPS * u) / E.FPS  # time of a fraction of a shot, on a frame
add(X, fw("L20", 0.0) + 0.25, lowpass(rng.standard_normal(int(1.4 * SR)), 120) * 0.4)  # the box falls
add(X, fw("L20", 0.45) - 0.6, whoosh(0.9, 0.6), -0.3); add(M, fw("L20", 0.8), drum(80, 40, 1.4, 0.4, 0.6, 3))
add(X, fw("L22", 0.4) - 0.7, whoosh(1.1, 0.7), 0.3)
tf = W_("free", 23, fw("L23", 0.6)); add(X, tf - 0.5, whoosh(0.8, 0.6), 0.3); add(X, tf, noise_burst(0.1, 600, 5000, 0.001, 0.08, 0.6))
add(M, tf, drum(80, 40, 1.6, 0.5, 0.7, 3))
a, b = end("L23") - 2.0, end("L23")  # the music-only gap before 'Now picture all of that': a rising swell
for n in ("D3", "A3"): add(M, a, strings(nt(n), b - a + 0.6, 1.8, 0.4, 0.12))
for k in range(8): add(M, a + k * 0.25, drum(70, 40, 0.5, 0.2, 0.25 + 0.05 * k, 5))
# --- the full-size firing: the theme
a, b = span("L24", "L24"); add(M, a, drum(65, 34, 2.5, 0.7, 1.0, 1.8))
for n in ("D3", "F3", "A3"): add(M, a, choir(nt(n), b - a + 0.8, 0.3, 0.8, 0.4))
motif(a + 0.3, b, 0.4); add(X, a + 0.05, creak(0.9, 0.35)); add(X, a + 51 / 24, whoosh(1.0, 0.6))
for k in range(int((b - a) / (BEAT / 2))): add(M, a + k * BEAT / 2, drum(90, 44, 0.8, 0.5, 0.5 + 0.3 * (k % 2 == 0), 5))
# --- July: the surrender refused
a, b = span("L25", "L28"); add(M, a, strings(nt("D2"), b - a + 0.5, 1.0, 1.0, 0.18)); add(M, a, strings(nt("A2"), b - a + 0.5, 1.5, 1.0, 0.08))
add(X, a, wind(b - a, 0.12)); add(X, S["L26"], noise_burst(1.6, 200, 1200, 0.1, 0.8, 0.05), 0.4)
add(M, S["L27"] + 0.1, drum(80, 40, 2.0, 0.5, 0.9, 3)); add(M, S["L27"] + 0.1, brass(nt("D3"), 0.9, 0.02, 0.6, 0.45)); add(M, S["L27"] + 0.1, brass(nt("A2"), 0.9, 0.02, 0.6, 0.4))
for k in range(int(D["L28"] / 0.9)): add(M, S["L28"] + 0.3 + k * 0.9, drum(70, 45, 0.6, 0.1, 0.32, 7))  # heartbeat
# --- the shot: flight, chronicle, impact
a, b = span("L29", "L29")
for n in ("D3", "F3", "A3", "D4"): add(M, a, choir(nt(n), b - a + 0.6, 0.3, 0.6, 0.4))
for k in range(int((b - a) / (BEAT / 2))): add(M, a + k * BEAT / 2, drum(90, 44, 0.8, 0.5, 0.55, 5))
a, b = span("L30", "L30"); add(M, a, strings(nt("A5"), b - a + 0.3, 0.4, 0.4, 0.04)); add(X, a, noise_burst(0.35, 800, 6000, 0.01, 0.3, 0.2)); add(X, a + 0.6, scratch(1.6, 0.1))
a, b = span("L30", "L31")  # hush, but never silence: a low pedal and a held choir note under the chronicle
add(M, a, strings(nt("D2"), b - a + 0.5, 1.0, 0.8, 0.12)); add(M, a, choir(nt("A3"), b - a + 0.5, 1.5, 0.8, 0.12))
for k in range(int((b - a) / 0.9)): add(M, a + 0.3 + k * 0.9, drum(70, 45, 0.6, 0.1, 0.22, 7))  # the heartbeat returns
for fh in (30, 64):
    th = S["L31"] + fh / 24
    if th < end("L31") + 0.5: add(X, th, boom(0.9)); add(X, th + 0.05, debris(1.8, 0.45)); add(M, th, brass(nt("D2"), 1.4, 0.01, 1.0, 0.55))
# --- aftermath: gentle, through the map to the Tower
a, b = span("L32", "L35"); progression(a, b, DM, 0.05, harp=0.09); add(X, a, wind(S["L35"] - a, 0.1))
add(X, S["L33"] + 0.35, thump(0.4)); add(X, S["L35"], scratch(1.6, 0.1))
# --- the paperwork: the theme, softly, then back to the night
a, b = span("L36", "L36")
for n in ("D3", "F3", "A3"): add(M, a, choir(nt(n), b - a + 1.0, 0.8, 1.2, 0.3))
tm = a + 0.6
for n, bb in MOTIF:
    if tm + bb * BEAT > b: break
    add(M, tm, pluck(nt(n), 2.0, 0.16), 0.2); tm += bb * BEAT
a, b = span("L37", "L37"); night(a, b); add(M, a, strings(nt("D2"), b - a, 1.0, 3.5, 0.16)); add(M, a, strings(nt("A2"), b - a, 2.0, 3.5, 0.07))
for k, n in enumerate(["D4", "A3", "F3", "D3", "D4", "A3", "F3", "A3", "D3"]): add(M, a + 0.5 + k * BEAT * 1.5, pluck(nt(n), 2.2, 0.12), 0.3)

M = reverb(M, 2.8, 0.3); X = reverb(X, 1.4, 0.16, 5000)
out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True); Y.write(os.path.join(out, "music.wav"), M, T); Y.write(os.path.join(out, "sfx.wav"), X, T)
print("score", round(T, 1), "s ->", out)
