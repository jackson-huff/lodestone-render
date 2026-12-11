"""S002 full Short sound (44 s): narration + Epidemic music + layered recorded effects from the SFX Library
(Jackson 2026-12-11: full and loud, Epidemic first, varied). numpy python:
  python3.13 short/s002_mix.py <clips_dir> <narration.wav> <out.wav>"""
import glob, json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "audio"))
import samples as SM
SR = 48000; OPEN, BUILD, FIRE = 0.0, 12.5, 22.5; DUR = 44.0
LIB = os.path.expanduser("~/Downloads/AI Stuff/SFX Library"); MU = os.path.join(HERE, "..", "..", "assets", "music", "epidemic")
rng = np.random.default_rng(11)
def lib(*pats):
    fs = sorted({f for p in pats for f in glob.glob(os.path.join(LIB, p))}); assert fs, pats; return fs
class Deck:  # shuffled, never the same file twice running
    def __init__(self, *pats): self.fs = lib(*pats); self.d = []; self.last = None
    def pick(self):
        if not self.d:
            self.d = list(rng.permutation(len(self.fs)))
            if len(self.d) > 1 and self.d[-1] == self.last: self.d.reverse()
        i = self.d.pop(); self.last = i; return self.fs[i]
def one(p): return lib(p)[0]
def db(x): return 10 ** (x / 20)
bus = {k: np.zeros(int((DUR + 2) * SR)) for k in ("fx", "amb", "mus", "vox")}
def put(name, t, path, gain, start=0.0, dur=None, fi=0.01, fo=0.08, rate=1.0):
    a = SM.load(path, SR)[int(start * SR):]
    if rate != 1.0: a = np.interp(np.arange(0, len(a) - 1, rate), np.arange(len(a)), a)
    if dur: a = a[:int(dur * SR)]
    if len(a) < 8: return
    ni, no = min(len(a) // 2, int(fi * SR)), min(len(a) // 2, int(fo * SR))
    if ni: a[:ni] *= np.linspace(0, 1, ni)
    if no: a[-no:] *= np.linspace(1, 0, no)
    a *= db(gain + rng.uniform(-1.5, 1.5)); i = int(t * SR); b = bus[name]; n = min(len(a), len(b) - i); b[i:i + n] += a[:n]
S = sys.argv[1]; vox = SM.load(sys.argv[2], SR); bus["vox"][:len(vox)] += vox * db(-3)
put("mus", 0.0, os.path.join(MU, "gates_of_valjard__jon_bjork.mp3"), -6, dur=DUR, fi=0.0, fo=1.5)
WH = Deck("whooshes/swooshes_whoosh_*", "whooshes/designed_whoosh*"); SW = Deck("whooshes/swish_*__cc0*", "whooshes/swooshes_whoosh_airy*")
WD = Deck("impacts/wood/impactwood*", "impacts/wood/bfh1_wood_hit*", "construction/wood_hammer*", "construction/tools_hand_hammer_hit_chisel*")
BIG = Deck("designed/boom/*", "designed/drum/*"); ST = Deck("impacts/stone/*"); DB = Deck("debris/rocks*", "debris/bfh1_falling*")
CR = Deck("creaks/wood_*", "creaks/doors_creak_gate*", "creaks/rope_creak*")
# ================= OPEN (0-12.5): fly-in, the king, pull-out + castle reveal + orbit, hard cut on the king
put("amb", 0.0, one("crowds/*150_persons_after_event_very*"), -16, start=20, dur=4.2, fo=0.8)
put("amb", 0.0, one("ambience/wind/wind_general_mountain*"), -20, start=30, dur=DUR, fi=0.3, fo=0.5)
put("fx", 0.0, one("whooshes/*wingsuit*"), -2, start=2.2, dur=2.0, fi=0.0, fo=0.25)
put("fx", 0.0, one("whooshes/swooshes_whoosh_low_long_01*"), -4, dur=1.9, fi=0.0, fo=0.2)
put("fx", 1.72, one("designed/boom/*muffled_short*"), -4, fo=0.6)
put("fx", 2.62, one("cloth_armour/*single_flap_soft*"), -8); put("fx", 2.6, one("cloth_armour/*leg_movement*"), -16, dur=1.0, fo=0.3)
KING = os.environ.get("S002_KING", "voices/*humph_single*")          # the king's disapproval as he folds his arms (Jackson picks)
if KING != "none":
    put("fx", float(os.environ.get("S002_KING_T", "2.62")), one(KING), float(os.environ.get("S002_KING_DB", "-4")), rate=float(os.environ.get("S002_KING_RATE", "1.0")), fo=0.1)
put("fx", 3.35, one("designed/drum/*tribal_drums_deep*"), -6, fo=0.8)
put("fx", 3.78, one("whooshes/*deep_snow_pass_by*"), -4, fo=0.3)
put("fx", 4.6, one("whooshes/*airy_wind_02*"), -8, fo=0.3)
put("amb", 4.5, one("ambience/wind/wind_designed_strong*"), -16, start=12, dur=5.2, fi=0.8, fo=0.6)
put("fx", 5.9, one("designed/boom/*reverberant_suspense*"), -6, fo=1.2)          # the whole castle revealed
put("fx", 6.4, one("designed/braam/*classic_brass_dark*"), -14, dur=2.6, fi=0.2, fo=1.0)
put("fx", 7.2, one("whooshes/swooshes_whoosh_low_thunder*"), -8, fo=0.5)          # the orbit
put("amb", 8.0, one("ambience/wind/cloth_flap_flag*"), -14, start=5, dur=1.8, fi=0.4, fo=0.3)
put("fx", 8.3, one("animals/birds/*crow_call_cawing_single*"), -14, dur=1.4, fo=0.4)
put("fx", 8.8, one("cloth_armour/*medieval_chain_soldier*"), -16, start=4, dur=0.9, fi=0.1, fo=0.3)
put("fx", 10.18, one("designed/drum/*descending_tail*"), -4, fo=1.0)
put("fx", 10.25, one("mechanisms/*catapult_wood_low_movement_part_02*"), -10, dur=2.25, fi=0.1, fo=0.4)
put("fx", 10.3, one("animals/horses/*snort*"), -14)
put("fx", 10.6, one("designed/riser/*riser_string*"), -12, start=4.9, dur=1.9, fi=0.3, fo=0.05)
put("fx", 11.48, one("designed/sub/*sub_drop_01*"), -2, fo=0.6)
# ================= BUILD (12.5-22.5): frozen-time Lenny build, events from its meta
B = json.load(open(os.path.join(S, "S002BUILD", "S002BUILD_meta.json")))
put("amb", BUILD, one("ambience/wind/wind_general_mountain*"), -22, start=80, dur=10.0, fi=0.5, fo=0.5)
put("fx", BUILD, one("designed/boom/*reverberant_mysterio*"), -8, fo=1.5)
for a, b in B["whips"]:
    t = BUILD + (a - 1) / 24; put("fx", t, WH.pick(), -6, dur=(b - a) / 24 + 0.6, rate=0.8, fo=0.3)
last = -1
for start, land, grp, mass in B["lands"]:
    t = BUILD + (land - 1) / 24
    if t - last < 0.07: continue
    last = t; g = -14 + 4 * min(1.0, mass / 12.0); put("fx", t, WD.pick(), g, rate=rng.uniform(0.85, 1.15))
for h in B["hits"]:
    t = BUILD + (h - 1) / 24; put("fx", t, BIG.pick(), -7, fo=0.8); put("fx", t, CR.pick(), -14, dur=1.2, fo=0.4)
put("fx", BUILD + 8.7, one("designed/braam/*straight_tone*"), -8, fo=1.0)        # THE WARWOLF
# ================= FIRE (22.5-44): pin, slow-motion throw, flight, strike, pull-back
Fm = json.load(open(os.path.join(S, "S002FIRE", "S002FIRE_meta.json")))["events"]
T = lambda f: FIRE + (f - 1) / 24
tr, rl, im = T(Fm["trigger"]), T(Fm["release"]), T(Fm["impact"])
put("amb", FIRE, one("ambience/wind/wind_general_mountain*"), -22, start=120, dur=DUR - FIRE, fi=0.4, fo=1.0)
put("amb", FIRE, one("crowds/*150_persons_after_event_distant*"), -24, start=40, dur=8.0, fi=0.5, fo=1.0)
pull0 = T(Fm["trigger"] - 24)                                                                           # the pin is drawn for 1 s
put("fx", pull0, one("creaks/rope_creak_long*"), -10, dur=1.0, rate=1.2, fi=0.05, fo=0.2)               # the pull rope takes the strain
put("fx", pull0 + 0.05, one("impacts/metal/metal_hit_02*"), -14, rate=1.4)                              # iron on iron as it starts to move
put("fx", tr - 0.05, one("impacts/metal/metal_hit_02*"), -6); put("fx", tr - 0.02, WD.pick(), -8)       # pin clears the ring
put("fx", tr, one("creaks/wood_friction_heavy_creaks_double_door*"), -8, start=2, dur=rl - tr, rate=0.7, fi=0.2, fo=0.6)  # slow groan
put("fx", tr + 0.3, one("creaks/rope_creak_long*"), -14, start=8, dur=rl - tr - 0.3, fi=0.3, fo=0.5)
put("fx", tr + 1.2, one("designed/riser/*long_build_up*"), -16, dur=rl - tr - 1.2, fi=1.0, fo=0.05)
put("fx", rl - 1.4, one("whooshes/*rope_thick_heavy_swing*"), -6, dur=1.8, rate=0.7, fi=0.3, fo=0.4)  # sling whips (slowed)
put("fx", rl, one("whooshes/swooshes_whoosh_low_long_01*"), -4, fo=0.4)
put("fx", rl + 0.15, one("woodhit/*") if glob.glob(os.path.join(LIB, "woodhit/*")) else one("impacts/wood/impactwood05*"), -8)  # arm hits the buffer
put("fx", rl + 0.4, one("whooshes/*wingsuit*"), -6, start=1.0, dur=im - rl - 0.4, fi=0.4, fo=0.2)       # air rush with the stone
put("fx", im - 0.35, one("designed/sub/*sub_fall_down_short*"), -8)
put("fx", im, one("impacts/stone/*stone_smash*"), -1, fo=1.0)
put("fx", im, BIG.pick(), -3, fo=1.5)
put("fx", im + 0.02, one("impacts/stone/*stone_smash*"), -10, rate=0.6, fo=1.0)                       # slowed copy under it
put("fx", im + 0.3, DB.pick(), -8, dur=3.0, fo=1.0); put("fx", im + 0.9, DB.pick(), -12, dur=3.0, fo=1.2)
put("fx", im + 0.1, one("designed/boom/*low_rumble_reverbera*"), -6, fo=2.0)
if "impact2" in Fm:                                                                                     # ...and through the second wall
    im2 = T(Fm["impact2"]); put("fx", im2, one("impacts/stone/*stone_smash*"), -3, rate=0.85, fo=1.0); put("fx", im2, BIG.pick(), -5, fo=1.5)
    put("fx", im2 + 0.2, DB.pick(), -9, dur=3.0, fo=1.0); put("fx", im2 + 0.05, one("designed/boom/*low_rumble_reverbera*"), -8, fo=2.0)
else: im2 = im
put("fx", T(421), one("whooshes/swooshes_whoosh_low_thunder*"), -8, fo=0.6)                           # the pull-back (40 s)
fk = Fm.get("fly_king") or 470
put("fx", T(fk) - 0.15, one("whooshes/*deep_snow_pass_by*"), -5, fo=0.3)                                 # the fly back to the king
put("fx", T(fk) + 0.9, one("whooshes/*airy_wind_02*"), -10, fo=0.3)
put("fx", BUILD - 0.45, one("whooshes/swooshes_whoosh_low_long_01*"), -4, fo=0.3)                       # the whip-spin into the blueprint room
put("fx", FIRE - 0.3, one("designed/riser/*long_build_up*"), -18, start=4.0, dur=0.9, fi=0.3, fo=0.4)  # the room dissolves into the world
put("fx", im + 4.5, one("designed/braam/*classic_brass_dark*"), -12, fi=0.3, fo=1.5)
# ================= mix: music/beds duck under the voice; effects on top; loud for Shorts
env = np.abs(bus["vox"]); k = int(0.12 * SR); env = np.convolve(env, np.ones(k) / k, "same")
duck = 1 - 0.55 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
mix = bus["vox"] + bus["fx"] * 0.75 + (bus["amb"] * 0.8 + bus["mus"] * 0.55) * duck
mix = mix[:int(DUR * SR)]; mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 1.6) / np.tanh(1.6) * 0.9
import wave
tmp = sys.argv[3] + ".pre.wav"
with wave.open(tmp, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000", "-ac", "2", sys.argv[3]], check=True)
os.remove(tmp); print("MIX", sys.argv[3])
