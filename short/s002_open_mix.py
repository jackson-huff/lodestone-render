"""S002 opening (12.5 s) sound: voice + Epidemic Sound music + layered Epidemic sound effects (Jackson 2026-12-11:
fuller and louder than the CC0 round; take full advantage of Epidemic). numpy python:
  python3.13 short/s002_open_mix.py <narration.wav> <out.wav>"""
import os, sys, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "audio"))
import samples as SM
SR = 48000; DUR = 12.5
ROOT = os.path.join(HERE, "..", "..", "assets")
E = os.path.join(ROOT, "sfx_src", "epidemic"); MU = os.path.join(ROOT, "music", "epidemic")
def f(prefix):
    m = [x for x in sorted(os.listdir(E)) if x.startswith(prefix)]; assert m, prefix; return os.path.join(E, m[0])
def db(x): return 10 ** (x / 20)
def fade(a, i=0.02, o=0.05):
    a = a.copy(); ni, no = int(i * SR), int(o * SR)
    if ni: a[:ni] *= np.linspace(0, 1, min(ni, len(a)))[:len(a[:ni])]
    if no: a[-no:] *= np.linspace(1, 0, len(a[-no:]))
    return a
bus = {k: np.zeros(int(DUR * SR) + SR) for k in ("fx", "amb", "mus", "vox")}
def put(name, t, path, gain, start=0.0, dur=None, fi=0.02, fo=0.08, rate=1.0, raw=False):
    a = SM.load(path, SR) if not raw else SM.load(path, SR)
    a = a[int(start * SR):]
    if rate != 1.0: a = np.interp(np.arange(0, len(a) - 1, rate), np.arange(len(a)), a)
    if dur: a = a[:int(dur * SR)]
    a = fade(a, fi, fo) * db(gain); i = int(t * SR); b = bus[name]; n = min(len(a), len(b) - i); b[i:i + n] += a[:n]
voice = SM.load(sys.argv[1], SR); bus["vox"][:len(voice)] += voice * db(-3)
# ---- music: Gates of Valjard from the top (hit on frame 1, quiet under the castle, builds into the cut at 9.7 s)
put("mus", 0.0, os.path.join(MU, "gates_of_valjard__jon_bjork.mp3"), -6, dur=DUR, fi=0.0, fo=0.6)
# ---- ambience beds
put("amb", 0.0, f("camp__ambience_farm") if False else f("crowd__crowds_walla_walla_150_persons_after_event_very"), -16, start=20, dur=4.2, fo=0.8)
put("amb", 0.0, f("wind__wind_general_mountain"), -20, start=30, dur=DUR, fi=0.3, fo=0.5)
put("amb", 4.0, f("wind__wind_designed_strong_wind_gusts"), -18, start=12, dur=5.8, fi=0.8, fo=0.6)
put("amb", 6.0, f("cloth__cloth_flap_flag_movement_wind"), -14, start=5, dur=3.8, fi=0.4, fo=0.4)
put("amb", 9.7, f("crowd__crowds_walla_country_rural"), -22, start=8, dur=2.8, fi=0.05, fo=0.5)
# ---- fly-in (0-1.8 s): air rush + low whoosh, a deep boom as the camera brakes on the king
put("fx", 0.0, f("rush__swooshes_whoosh_the_soundly_whoosh_wingsuit"), -2, start=2.2, dur=2.0, fi=0.0, fo=0.25)
put("fx", 0.0, f("swoosh_heavy__swooshes_whoosh_low_long_01"), -4, dur=1.9, fi=0.0, fo=0.2)
put("fx", 1.72, f("boom__designed_boom_cinematic_impact_big_deep_rumble_muffled_short"), -4, fo=0.6)
put("fx", 1.75, f("woodhit__designed_impact_sudden_heavy_percussive_hit"), -8)
# ---- the king crosses his arms (f63-80 = 2.6-3.3 s); a drum stinger on 'surrender'
put("fx", 2.62, f("cloth__cloth_flap_single_flap_soft"), -8)
put("fx", 2.6, f("mail__chains_movement_chainmail_leg_movement"), -16, dur=1.0, fo=0.3)
put("fx", 3.35, f("drum__designed_stinger_hit_tribal_drums_deep_suspense"), -6, fo=0.8)
# ---- the reverse fly (3.8-6.2 s): whoosh out, wind gust over the crag, low thunder whoosh past the wall
put("fx", 3.78, f("whoosh__swooshes_whoosh_deep_snow_pass_by_cinematic_01"), -4, fo=0.3)
put("fx", 4.5, f("rush__swooshes_whoosh_airy_wind_02"), -8, fo=0.3)
put("fx", 5.45, f("swoosh_heavy__swooshes_whoosh_low_thunder_01"), -6, fo=0.5)
put("fx", 6.15, f("boom__designed_boom_cinematic_impact_big_deep_reverberant_suspense"), -12, fo=1.2)
# ---- on the walls (6.2-9.7 s): crows, armour shifting
put("fx", 6.9, f("crow__birds_crow_call_cawing_single"), -14, dur=2.4, fo=0.5)
put("fx", 7.6, f("mail__weapons_armor_medieval_chain_soldier_movement"), -18, start=4, dur=1.8, fi=0.2, fo=0.5)
# ---- hard cut to the king (9.7 s): drum hit; the machine creaks behind him; a horse; sub drop on 'no' (11.52 s)
put("fx", 9.68, f("drum__designed_impact_drum_hit_descending_tail_02"), -4, fo=1.0)
put("fx", 9.75, f("catapult__weapons_siege_catapult_wood_low_movement_part_02"), -10, dur=2.75, fi=0.1, fo=0.4)
put("fx", 10.3, f("horse__animals_horse_snort_nasally"), -14)
put("fx", 10.6, f("riser__designed_riser_string"), -12, start=4.9, dur=1.9, fi=0.3, fo=0.05)
put("fx", 11.48, f("sub__designed_bass_dive_sub_drop_01"), -2, fo=0.6)
# ---- mix: music and beds duck under the voice (envelope follower), effects stay on top
env = np.abs(bus["vox"]); k = int(0.12 * SR); env = np.convolve(env, np.ones(k) / k, "same")
duck = 1 - 0.55 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
mix = bus["vox"] + bus["fx"] * 0.75 + (bus["amb"] * 0.8 + bus["mus"] * 0.55) * duck
mix = mix[:int(DUR * SR)]; mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 1.6) / np.tanh(1.6) * 0.9
tmp = sys.argv[2] + ".pre.wav"; SM.write(tmp, mix, SR) if hasattr(SM, "write") else None
if not hasattr(SM, "write"):
    import wave
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000", "-ac", "2", sys.argv[2]], check=True)
os.remove(tmp); print("MIX", sys.argv[2])
