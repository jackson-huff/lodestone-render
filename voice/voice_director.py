"""Lodestone voice director (DRAFT).

Turns an episode script into the final narration track:
  1. split script.md into chunks (blank-line separated paragraphs of 2-4 sentences),
  2. make N takes of each chunk with Fish Audio (voice "Adrian"),
  3. transcribe every take with Fish ASR, keep the one closest to the script at ~150 wpm,
  4. join the chosen takes with short pauses, normalise to -16 LUFS,
  5. write word timestamps for captions.

Usage:
  python voice_director.py episodes/<slug> [--takes 3] [--paid]
Without --paid it uses the free test model (s3-pro-free). Published videos use --paid (s3-pro).
API key: env FISH_API_KEY or the file ~/.config/lodestone/fish_api_key (never commit it).
"""
import argparse, difflib, json, os, re, subprocess, sys, time
from pathlib import Path

import requests

VOICE_ID = "bf322df2096a46f18c579d0baa36f41d"  # Adrian (sample B), chosen by Jackson 2026-12-08
API = "https://api.fish.audio/v1"
TARGET_WPM = 150
PAUSE_S = {"chunk": 0.45, "[pause]": 0.6}


def api_key():
    k = os.environ.get("FISH_API_KEY")
    p = Path.home() / ".config/lodestone/fish_api_key"
    if not k and p.exists():
        k = p.read_text().strip()
    if not k:
        sys.exit("No Fish API key: set FISH_API_KEY or create ~/.config/lodestone/fish_api_key")
    return k


def chunks_from_script(path):
    """Paragraphs of script.md are chunks. Strip markdown, comments and source tags like [S3]."""
    text = Path(path).read_text()
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(l for l in para.strip().splitlines() if not l.startswith("#"))
        para = re.sub(r"\[S\d+(,\s*S\d+)*\]", "", para).strip()
        if para:
            out.append(para)
    return out


def spoken(text):
    """What the listener should hear: direction tags removed, for comparing with the transcript."""
    t = re.sub(r"\[[a-z ]+\]|</?emphasis>", " ", text)
    return re.sub(r"[^a-z0-9' ]", " ", t.lower()).split()


def tts(key, text, model, out):
    r = requests.post(f"{API}/tts", timeout=120,
                      headers={"Authorization": f"Bearer {key}", "model": model},
                      json={"text": text, "reference_id": VOICE_ID, "format": "wav", "sample_rate": 44100,
                            "normalize": True, "latency": "normal"})
    r.raise_for_status()
    out.write_bytes(r.content)


def asr(key, wav, timestamps=False):
    with open(wav, "rb") as f:
        r = requests.post(f"{API}/asr", timeout=900,
                          headers={"Authorization": f"Bearer {key}", "model": "transcribe-2-pro"},
                          files={"audio": f}, data={"ignore_timestamps": str(not timestamps).lower(),
                                                     "tag_audio_events": "false", "language": "en"})
    r.raise_for_status()
    return r.json()


def score(script_words, result):
    heard = re.sub(r"[^a-z0-9' ]", " ", result["text"].lower()).split()
    match = difflib.SequenceMatcher(None, script_words, heard).ratio()
    wpm = len(heard) / max(result.get("duration", 1), 0.1) * 60
    pace = max(0.0, 1 - abs(wpm - TARGET_WPM) / TARGET_WPM)
    return 0.8 * match + 0.2 * pace, match, wpm


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--paid", action="store_true")
    a = ap.parse_args()
    ep = Path(a.episode); work = ep / "voice"; work.mkdir(exist_ok=True)
    key = api_key(); model = "s3-pro" if a.paid else "s3-pro-free"
    chosen, report = [], []
    for i, text in enumerate(chunks_from_script(ep / "script.md"), 1):
        words = spoken(text); best = None
        for t in range(1, a.takes + 1):
            wav = work / f"c{i:03d}_t{t}.wav"
            if not wav.exists():
                tts(key, text, model, wav); time.sleep(0.5)
            s = score(words, asr(key, wav))
            if not best or s[0] > best[0]:
                best = (*s, wav)
            if s[1] > 0.97 and abs(s[2] - TARGET_WPM) < 20:
                break  # good enough, save credits
        chosen.append(best[3]); report.append({"chunk": i, "take": best[3].name, "match": round(best[1], 3), "wpm": round(best[2])})
        print(report[-1])
    # join with pauses, then loudness-normalise and clean the voice
    sil = work / "pause.wav"
    ff("-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono", "-t", str(PAUSE_S["chunk"]), sil)
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\nfile '{sil.resolve()}'\n" for p in chosen))
    raw = work / "narration_raw.wav"
    ff("-f", "concat", "-safe", "0", "-i", lst, "-ac", "1", "-ar", "44100", raw)
    final = work / "narration.wav"
    ff("-i", raw, "-af", "highpass=f=80,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", "44100", final)
    words = asr(key, final, timestamps=True)
    (work / "words.json").write_text(json.dumps(words.get("segments", []), indent=1))
    (work / "takes_report.json").write_text(json.dumps(report, indent=1))
    print(f"narration: {final} ({words.get('duration', 0):.1f} s), model {model}")


if __name__ == "__main__":
    main()
