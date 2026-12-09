"""Warwolf Short v2 assembly (DRAFT): per-frame ink overlays on the EEVEE renders, 2D shots, the ink-to-3D wipe,
captions, then voice (with gaps) + score + effects, ducked and loudness-normalised.
  python short/assemble2.py <renders_dir> <audio_dir> <out.mp4> [scale]
scale 0.5 accepts half-resolution renders (preview pass)."""
import json, os, sys, subprocess, shutil, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "overlay"))
import edl2
import ink as I
from PIL import Image, ImageDraw

REN, AUD, OUTF = sys.argv[1], sys.argv[2], sys.argv[3]
FFMPEG = shutil.which("ffmpeg") or os.path.expanduser("~/.local/bin/ffmpeg")
W, H, FPS = I.W, I.H, edl2.FPS
EDL = edl2.edl(); WORDS = edl2.words()
TMP = os.path.join(REN, "_frames"); os.makedirs(TMP, exist_ok=True)

def wt(text, n=0):  # video time of the n-th occurrence of a word
    hits = [w for w in WORDS if w["text"].strip(".,").lower() == text.lower()]
    return edl2.V(hits[n]["start"])

def anchors(sid):
    p = os.path.join(REN, f"{sid}_anchors.json")
    if not os.path.exists(p): return {}
    a = json.load(open(p)); return {int(k): v for k, v in a.items()}

def frame3d(sid, f, prefix=None):
    p = os.path.join(REN, f"{prefix or sid}_{f:04d}.png")
    if not os.path.exists(p):  # missing frame: hold the nearest earlier one (keeps previews going)
        for g in range(f - 1, f - 400, -1):
            q = os.path.join(REN, f"{prefix or sid}_{g:04d}.png")
            if os.path.exists(q): p = q; break
        else: return Image.new("RGBA", (W, H), (40, 40, 40, 255))
    im = Image.open(p).convert("RGBA")
    return im if im.size == (W, H) else im.resize((W, H), Image.BICUBIC)

# ---------------- captions: 1-3 words, break on pauses, one brass word ----------------
HI = {"700", "surrender", "1304", "stirling", "last", "four", "30", "no", "biggest", "fire", "warwolf", "54", "wagons",
      "rocks", "arm", "sling", "faster", "chronicler", "two", "walls", "watched"}
def caption_groups():
    ws = [dict(w) for w in WORDS]
    for i, w in enumerate(ws):  # 'War' + 'Wolf' -> one word
        if w["text"] == "War" and i + 1 < len(ws) and ws[i + 1]["text"].startswith("Wolf"):
            w["text"] = "Warwolf"; w["end"] = ws[i + 1]["end"]; ws[i + 1]["skip"] = True
    ws = [w for w in ws if not w.get("skip")]
    groups, cur = [], []
    for i, w in enumerate(ws):
        cur.append(w); nxt = ws[i + 1] if i + 1 < len(ws) else None
        if len(cur) == 3 or nxt is None or nxt["start"] - w["end"] > 0.22 or w["text"][-1] in ".,?!":
            groups.append(cur); cur = []
    return [(edl2.V(g[0]["start"]), edl2.V(g[-1]["end"]) + 0.12, [x["text"].strip(".,") for x in g]) for g in groups]
CAPS = caption_groups()
T_NO = wt("no")

def draw_caption(base, t):
    e3 = next(e for e in EDL if e["id"] == "s03")
    if e3["start"] + 0.3 <= t < e3["start"] + 3.0: return  # the date card already says it
    for t0, t1, ws in CAPS:
        if t0 <= t < t1:
            I.caption(base, ws, HI); return

# ---------------- per-shot overlays ----------------
def ov(sid, base, f, t, A):
    """f = shot-local frame (1-based), t = video time. A = anchor dict for this frame."""
    lt = (f - 1) / FPS; g = lambda n: A.get(n)
    if sid == "s03": I.date_card(base, lt - 0.3, "STIRLING CASTLE", "Scotland · 1304", 2.7)
    if sid == "s05":
        I.counter(base, t - wt("four"), 4, "MONTHS OF SIEGE", (540, 560), 1.9)
        I.counter(base, t - wt("30"), 30, "DEFENDERS LEFT", (540, 560), 2.2, figures=30)
    if sid == "s06" and t >= T_NO:  # the refusal, stamped
        k = I.back((t - T_NO) / 0.18); im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.text((W / 2, 560), "NO.", font=I.PERIOD(int(260 * max(k, 0.05))), fill=I.SEAL + (235,), anchor="mm")
        base.alpha_composite(im.rotate(-8, center=(W / 2, 560), resample=Image.BICUBIC))
    if sid == "s08" and g("james"): I.callout(base, lt - 0.5, g("james"), "Master James", -1, -260, "Edward's chief engineer", 8)
    if sid == "s09":
        a = I.ease((lt - 0.2) / 0.5); d = ImageDraw.Draw(base)
        d.text((W / 2, 330), "THE WARWOLF", font=I.PERIOD(118), fill=I.INK + (int(255 * a),), anchor="mm")
        d.text((W / 2, 440), "“Loup de Guerre”", font=I.PERIODRM(64), fill=(120, 40, 26, int(255 * a)), anchor="mm")
    if sid == "s10": I.counter(base, t - wt("54"), 54, "MEN BUILT IT", (540, 470), 2.0, figures=54)
    if sid == "s11":
        I.counter(base, t - wt("30", 1), 30, "WAGONS", (540, 470), 2.4)
    if sid == "s12" and g("counterweight"): I.callout(base, lt - 0.3, g("counterweight"), "COUNTERWEIGHT", 1, -220, "a box of rocks", 12)
    if sid == "s13":
        if g("pivot"): I.callout(base, lt - 0.1, g("pivot"), "ARM", -1, -200, "a giant lever", 13)
    if sid == "s14" and g("sling"): I.callout(base, lt - 1.2, g("sling"), "SLING", 1, -200, "a second whip", 14)
    if sid == "s17":
        for n, fh, lab in (("wall1", 30, "1"), ("wall2", 64, "2")):
            if g(n) and f >= fh:
                p = g(n); k = I.back((f - fh) / 6); d = ImageDraw.Draw(base); r = 70 * k
                d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=I.INK, width=8, fill=I.PARCH + (235,))
                d.text((p[0], p[1] + 4), lab, font=I.PERIOD(int(96 * max(k, 0.05))), fill=I.INK, anchor="mm")

TRAILS = {}
def trail(sid, base, f, A, name, color, start=1, keep=40):
    """Dashed ink arc following a 3D point over the last `keep` frames."""
    pts = TRAILS.setdefault((sid, name), [])
    p = A.get(name)
    if p and p[2] and f >= start: pts.append((p[0], p[1]))
    if len(pts) > 2: I.arc_trail(base, 0, pts[-keep:], color, 7)

def wipe(a, b, u):
    """Ink -> 3D: a diagonal wipe with a brass edge. u 0..1."""
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m); x = -400 + (W + 800) * I.ease(u)
    d.polygon([(0, 0), (x + 300, 0), (x - 300, H), (0, H)], fill=255); out = Image.composite(b, a, m)
    ImageDraw.Draw(out).line([(x + 300, 0), (x - 300, H)], fill=I.BRASS + (255,), width=10); return out

# ---------------- frames ----------------
n = 0
for e in EDL:
    sid, A = e["id"], anchors(e["id"])
    for f in range(1, e["frames"] + 1):
        t = e["start"] + (f - 1) / FPS
        if sid == "s04": base = I.ink_map((f - 1) / FPS, e["frames"] / FPS).convert("RGBA")
        elif sid == "s16": base = I.chronicle((f - 1) / FPS, e["frames"] / FPS).convert("RGBA")
        elif sid == "s10":
            u = (f - 8) / 22  # hold the drawing a beat, then wipe into the model
            base = frame3d("s10", f, "s10ink") if u <= 0 else (frame3d("s10", f) if u >= 1 else wipe(frame3d("s10", f, "s10ink"), frame3d("s10", f), u))
        else: base = frame3d(sid, f)
        Af = A.get(f, {})
        if sid == "s13": trail(sid, base, f, Af, "tip", I.TEAL, 8, 30)
        if sid == "s15": trail(sid, base, f, Af, "stone", I.TEAL, 1, 80)
        if sid == "s14": trail(sid, base, f, Af, "stone", I.TEAL, 40, 60)
        ov(sid, base, f, t, Af); draw_caption(base, t)
        base.convert("RGB").save(os.path.join(TMP, f"f{n:05d}.jpg"), quality=93); n += 1
print("frames", n)

# ---------------- audio: voice with gaps, music ducked under it, effects ----------------
vo = os.path.join(edl2.EP, "voice", "narration.wav"); T = n / FPS
parts, last, fc = [], 0.0, []
for i, (at, g) in enumerate(edl2.GAPS + [(None, 0)]):
    end = at if at is not None else 999
    fc.append(f"[0:a]atrim={last}:{end},asetpts=PTS-STARTPTS[v{i}]")
    if g: fc.append(f"anullsrc=r=48000:cl=mono,atrim=0:{g}[g{i}]"); parts += [f"[v{i}]", f"[g{i}]"]
    else: parts.append(f"[v{i}]")
    last = end if at is not None else last
fc.append("".join(parts) + f"concat=n={len(parts)}:v=0:a=1,aresample=48000,pan=stereo|c0=c0|c1=c0,"
          "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,volume=1.0[vo]")
fc.append("[vo]asplit=2[vo1][vok]")
fc.append("[1:a]highpass=f=35,volume=0.55[mu]")
fc.append("[mu][vok]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[mud]")
fc.append("[2:a]volume=0.8[fx]")
fc.append(f"[vo1][mud][fx]amix=inputs=3:normalize=0:duration=longest,atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", vo, "-i", os.path.join(AUD, "music.wav"), "-i", os.path.join(AUD, "sfx.wav"),
       "-framerate", str(FPS), "-i", os.path.join(TMP, "f%05d.jpg"), "-filter_complex", ";".join(fc),
       "-map", "3:v", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-shortest", OUTF]
subprocess.run(cmd, check=True); print("wrote", OUTF, round(T, 2), "s")
