"""Recorded sound effects (CC0, see assets/sfx_src/SOURCES.md) in place of synthesised ones (Jackson, 2026-12-10).
Every file is decoded once by ffmpeg into assets/sfx_cache at the mix rate, mono, with leading silence trimmed.
A Bank draws from a set of files like a shuffled deck: no file repeats until the whole set has been used, and never
twice in a row; each use also gets its own small pitch and gain change in sfx.Mix, so no two hits are the same."""
import os, glob, subprocess, wave
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")
SRC, CACHE = os.path.join(ROOT, "sfx_src"), os.path.join(ROOT, "sfx_cache")
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")


def load(path, sr):
    os.makedirs(CACHE, exist_ok=True)
    key = os.path.relpath(path, SRC).replace("/", "__").rsplit(".", 1)[0] + f"_{sr}.wav"; out = os.path.join(CACHE, key)
    if not os.path.exists(out):
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", path, "-ac", "1", "-ar", str(sr),
                        "-af", "silenceremove=start_periods=1:start_threshold=-50dB", out], check=True)
    with wave.open(out) as w: x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
    pk = np.max(np.abs(x)) + 1e-9
    return x / pk  # peak-normalised: levels are set in the mix


class Bank:
    def __init__(self, sr, *patterns, rng=None, min_len=0.0, max_len=99.0):
        self.sr, self.rng = sr, rng or np.random.default_rng()
        files = sorted({f for p in patterns for f in glob.glob(os.path.join(SRC, "**", p), recursive=True)})
        self.sounds = []
        for f in files:
            try: x = load(f, sr)
            except Exception as e: print("skip", f, e); continue
            if min_len <= len(x) / sr <= max_len: self.sounds.append((os.path.basename(f), x))
        if not self.sounds: raise FileNotFoundError(f"no recorded sounds match {patterns}")
        self.deck, self.last = [], None

    def pick(self):
        if not self.deck:
            self.deck = list(self.rng.permutation(len(self.sounds)))
            if len(self.deck) > 1 and self.deck[-1] == self.last: self.deck.reverse()
        i = self.deck.pop(); self.last = i; return self.sounds[i][1].copy()

    def segment_or_pick(self, dur):
        """A random file from the set; if it is long, a random stretch of it."""
        x = self.pick(); n = int(dur * self.sr)
        if len(x) > 2 * n: i = int(self.rng.integers(0, len(x) - n)); return x[i:i + n]
        return x

    def segment(self, dur):
        """A stretch of a long recording (wind, room tone) from a random start, looped if it is short."""
        x = max(self.sounds, key=lambda s: len(s[1]))[1]; n = int(dur * self.sr)
        if len(x) > n: i = int(self.rng.integers(0, len(x) - n)); return x[i:i + n].copy()
        return np.resize(x, n)
