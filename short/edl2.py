"""S001 Warwolf Short v2: the edit decision list, shared by the renderer, the overlay pass, the score and the mix.
Times are narration seconds; GAPS insert silence into the voice so music and effects carry a beat."""
import json, os

FPS = 24
HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.join(HERE, "..", "..", "episodes", "S001-warwolf-short")
GAPS = [(39.55, 2.4), (44.6, 1.0)]  # (narration time, seconds of silence inserted there)

def V(t):  # narration time -> video time
    return t + sum(g for at, g in GAPS if t >= at)

# (id, narration time where the shot starts, kind) ; kind 3d = Blender shot, 2d = drawn by overlay/ink.py
CUTS = [("s01", 0.0, "3d"), ("s02", 2.55, "3d"), ("s03", 4.35, "3d"), ("s04", 7.45, "2d"), ("s05", 10.0, "3d"),
        ("s06", 14.7, "3d"), ("s07", 17.85, "3d"), ("s08", 22.3, "3d"), ("s09", 24.85, "3d"), ("s10", 27.05, "3d"),
        ("s11", 29.15, "3d"), ("s12", 32.45, "3d"), ("s13", 34.55, "3d"), ("s14", 36.15, "3d"), ("s15", 39.55, "3d"),
        ("s16", 39.55 + 1e-6, "2d"), ("s17", 42.3, "3d"), ("s18", 44.6 + 1e-6, "3d")]
TAIL_HOLD = 0.5   # after the last word
LOOP = ("s19", 1.2)  # pre-roll of s01 that ends exactly on s01's first frame

def words():
    return json.load(open(os.path.join(EP, "voice", "words.json")))

def edl():
    w = words(); end_v = V(w[-1]["end"]) + TAIL_HOLD
    starts = [V(t) if k != "s15" else V(t - 1e-6) for _, t, k in CUTS]
    # s15 sits inside the first gap: from the gap start to the gap end
    starts[[c[0] for c in CUTS].index("s15")] = GAPS[0][0]
    starts[[c[0] for c in CUTS].index("s16")] = GAPS[0][0] + GAPS[0][1]
    starts.append(end_v); starts.append(end_v + LOOP[1])
    ids = [c[0] for c in CUTS] + [LOOP[0]]; kinds = [c[2] for c in CUTS] + ["3d"]
    out, f = [], 0
    for i, sid in enumerate(ids):
        f1 = round(starts[i + 1] * FPS); out.append(dict(id=sid, kind=kinds[i], start=f / FPS, frames=f1 - f)); f = f1
    return out

if __name__ == "__main__":
    for s in edl(): print(f"{s['id']} {s['kind']} {s['start']:6.2f}s {s['frames']:4d}f ({s['frames'] / FPS:.2f}s)")
    print("total", sum(s["frames"] for s in edl()) / FPS)
