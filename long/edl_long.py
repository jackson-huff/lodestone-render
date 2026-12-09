"""L001 Warwolf long video: edit decision list (DRAFT). Cuts are tied to narration chunks (script paragraphs), so a
re-voice re-times the whole edit. GAPS add music-only beats after a chunk."""
import json, os, wave, contextlib

FPS = 24
HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.join(HERE, "..", "..", "episodes", "L001-warwolf-long")
PAUSE = 0.45  # voice_director puts this much silence after every chunk

# shot, chunk it starts in, seconds into that chunk ('w:<word>' = at that word), kind
CUTS = [
    ("L01", 1, 0, "3d"), ("L02", 2, 0, "3d"), ("L02b", 2, "w:pile", "3d"), ("L02c", 2, "w:paid", "3d"),
    ("L03", 3, 0, "3d"), ("L03b", 3, "w:And", "3d"), ("L04", 4, 0, "3d"), ("L04b", 4, "w:wanted", "3d"),
    ("L05", 5, 0, "2d"), ("L06", 6, "w:But", "3d"), ("L07", 7, 0, "3d"), ("L08a", 8, 0, "3d"), ("L08", 8, "w:So", "3d"),
    ("L09", 9, 0, "3d"), ("L10", 10, 0, "2d"), ("L11", 11, 0, "3d"), ("L12", 12, 0, "3d"), ("L13", 13, 0, "3d"),
    ("L14", 14, 0, "3d"), ("L15", 14, "w:English", "3d"), ("L16", 15, 0, "3d"), ("L17", 16, 0, "3d"),
    ("L18", 17, 0, "3d"), ("L19", 18, 0, "3d"), ("L19b", 19, 0, "3d"), ("L20", 20, 0, "3d"), ("L21", 21, 0, "3d"),
    ("L22", 22, 0, "3d"), ("L23", 23, 0, "3d"), ("L24", 24, 0, "3d"),
    ("L25", 25, 0, "3d"), ("L26", 26, 0, "3d"), ("L27", 27, 0, "3d"), ("L28", 28, 0, "3d"), ("L29", 29, 0, "3d"),
    ("L30", 30, 0, "2d"), ("L31", 30, "w:through", "3d"), ("L32", 31, 0, "3d"), ("L33", 32, 0, "3d"), ("L34", 33, 0, "3d"),
    ("L35", 34, 0, "2d"), ("L36", 35, 0, "2d"), ("L37", 36, "w:And", "3d"),
]
# Short v2 builders reused with a landscape camera (RETIME: the whole animation is stretched to the new length, not just the camera)
REUSE = dict(L03b="s02", L04="s06", L04b="s01", L07="s03", L11="s05", L12="s08", L14="s11", L15="s07",
             L25="s18", L29="s15", L31="s17", L34="s05")
RETIME = {"L04b", "L29"}
GAPS = {4: 1.2, 14: 1.0, 23: 2.0, 30: 1.4, 34: 1.0}  # chunk -> music-only seconds after it
TAIL = 10.0  # room for the end screen

def _dur(p):  # Fish streams WAVs with a placeholder length in the header, so measure the data itself
    with contextlib.closing(wave.open(p)) as w:
        bps = w.getframerate() * w.getnchannels() * w.getsampwidth()
    return (os.path.getsize(p) - 44) / bps

def chunks():
    """[(chunk, voice_start, voice_end)] in narration.wav time."""
    rep = json.load(open(os.path.join(EP, "voice", "takes_report.json"))); t, out = 0.0, []
    for r in rep:
        d = _dur(os.path.join(EP, "voice", r["take"])); out.append((r["chunk"], t, t + d)); t += d + PAUSE
    return out

def words(): return json.load(open(os.path.join(EP, "voice", "words.json")))

def gap_points():  # [(narration time, seconds)]: silence inserted at the end of each listed chunk's voice
    ch = {c: (a, b) for c, a, b in chunks()}
    return sorted((ch[c][1], g) for c, g in GAPS.items())

def V(t):  # narration time -> video time
    return t + sum(g for at_, g in gap_points() if t >= at_)

def at(chunk, off):
    ch = {c: (a, b) for c, a, b in chunks()}
    a, b = ch[chunk]
    if isinstance(off, str) and off.startswith("w:"):
        w = next(x for x in words() if a - 0.1 <= x["start"] <= b + 0.1 and x["text"].strip(".,'!?").lower() == off[2:].lower())
        return w["start"] - 0.1
    return a + off

ALT = {"forty": "40", "five": "5", "three": "3", "four": "4", "12": "twelve", "30": "thirty", "twelve": "12", "thirty": "30"}
def wt(word, chunk):
    """Video time of a word inside a chunk (the ASR writes some numbers as digits). None if it isn't found."""
    a, b = {c: (x, y) for c, x, y in chunks()}[chunk]; cands = {word.lower(), ALT.get(word.lower(), word.lower())}
    for x in words():
        if a - 0.1 <= x["start"] <= b + 0.1 and x["text"].strip(".,'!?").lower() in cands: return V(x["start"])
    return None

def edl():
    starts = [V(at(c, o)) for _, c, o, _ in CUTS]
    end = V(words()[-1]["end"]) + TAIL
    starts.append(end); out, f = [], 0
    for i, (sid, c, o, kind) in enumerate(CUTS):
        f1 = round(starts[i + 1] * FPS); out.append(dict(id=sid, kind=kind, start=f / FPS, frames=f1 - f)); f = f1
    return out

if __name__ == "__main__":
    for e in edl(): print(f"{e['id']:5s} {e['kind']} {e['start']:7.2f}s {e['frames']:5d}f ({e['frames'] / FPS:5.2f}s)")
    print("total", round(sum(e["frames"] for e in edl()) / FPS, 1), "s")
