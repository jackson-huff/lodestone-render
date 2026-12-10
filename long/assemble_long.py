"""L001 Warwolf long video assembly (DRAFT), 1920x1080: ink overlays on the EEVEE renders, the 2D shots, then voice
(with music-only gaps) + score + effects, ducked and normalised to -14 LUFS. No burned-in captions in long form.
  python long/assemble_long.py <renders_dir> <audio_dir> <out.mp4>"""
import json, os, sys, subprocess, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "overlay"))
import edl_long as E
import ink as I
import thumb as TH
from PIL import Image, ImageDraw
I.W, I.H = 1920, 1080
W, H, FPS = I.W, I.H, E.FPS
REN, AUD, OUTF = sys.argv[1], sys.argv[2], sys.argv[3]
FFMPEG = shutil.which("ffmpeg") or os.path.expanduser("~/.local/bin/ffmpeg")
EDL = E.edl(); WORDS = E.words(); START = {e["id"]: e["start"] for e in EDL}
TMP = os.path.join(REN, "_frames"); os.makedirs(TMP, exist_ok=True)
CH = {c: (a, b) for c, a, b in E.chunks()}

def wt(text, chunk):  # video time of a word inside a chunk; far future if the speech-to-text mangled it
    t = E.wt(text, chunk)
    if t is None: print("word not found:", text, "in chunk", chunk); return 1e9
    return t

def anchors(sid):
    p = os.path.join(REN, f"{sid}_anchors.json")
    return {int(k): v for k, v in json.load(open(p)).items()} if os.path.exists(p) else {}

def frame3d(sid, f):
    p = os.path.join(REN, f"{sid}_{f:04d}.png")
    if not os.path.exists(p):
        for g in range(f - 1, f - 600, -1):
            q = os.path.join(REN, f"{sid}_{g:04d}.png")
            if os.path.exists(q): p = q; break
        else: return Image.new("RGBA", (W, H), (40, 40, 40, 255))
    im = Image.open(p).convert("RGBA")
    return im if im.size == (W, H) else im.resize((W, H), Image.BICUBIC)

def portrait_page(fn, t, dur):
    """A 9:16 page (chronicle) centred on a dark desk with a slow push."""
    I.W, I.H = 1080, 1920; page = fn(t, dur).convert("RGBA"); I.W, I.H = W, H
    s = 1.02 + 0.06 * I.ease(t / dur); ph = int(H * s); pw = int(page.width * ph / page.height)
    base = Image.new("RGBA", (W, H), (28, 22, 18, 255)); base.alpha_composite(page.resize((pw, ph), Image.BICUBIC), ((W - pw) // 2, (H - ph) // 2))
    return base

def title(base, t, text, sub=None, y=150, t0=0.2, size=110):
    a = I.ease((t - t0) / 0.5)
    if a <= 0: return
    d = ImageDraw.Draw(base); d.text((W / 2, y), text, font=I.PERIOD(size), fill=I.INK + (int(255 * a),), anchor="mm", stroke_width=0)
    if sub: d.text((W / 2, y + size * 0.85), sub, font=I.PERIODRM(int(size * 0.5)), fill=(120, 40, 26, int(255 * a)), anchor="mm")

def lower_text(base, t, text, t0, dur=4.0, y=None):
    """Handwritten line on a parchment strip, bottom left (long-form 'label' style)."""
    lt = t - t0
    if lt < 0 or lt > dur: return
    a = I.ease(lt / 0.3) * I.ease((dur - lt) / 0.3); f = I.HAND(46); d0 = ImageDraw.Draw(base)
    tw = int(d0.textlength(text, font=f)) + 60; tag = I.parchment(tw, 86, 77); ImageDraw.Draw(tag).text((30, 16), text, font=f, fill=I.INK)
    I.shadowed(base, tag, (90, (y or H - 190) + 20 * (1 - I.ease(lt / 0.3))), a)

TRAILS = {}
def trail(sid, base, f, A, name, color, start=1, keep=60):
    pts = TRAILS.setdefault((sid, name), []); p = A.get(name)
    if p and p[2] and f >= start: pts.append((p[0], p[1]))
    if len(pts) > 2: I.arc_trail(base, 0, pts[-keep:], color, 7)

PLATES = {"L16": "PLATE I \u00b7 HOW IT WORKS", "L17": "PLATE II \u00b7 THE LEVER", "L18": "PLATE III \u00b7 THE COUNTERWEIGHT",
          "L19b": "PLATE IV \u00b7 THE PIN", "L20": "PLATE V \u00b7 THE DROP", "L21": "PLATE VI \u00b7 THE SLING", "L22": "PLATE VI \u00b7 THE SLING",
          "L23": "PLATE VII \u00b7 THE RELEASE"}
def plate(base, lt, text):
    """Book-plate caption on the studio shots: small period type and a rule, bottom right."""
    a = I.ease(lt / 0.5); d = ImageDraw.Draw(base); f = I.PERIOD(40); w = d.textlength(text, font=f)
    x, y = W - 80 - w, H - 110
    d.rounded_rectangle((x - 24, y - 34, x + w + 24, y + 58), radius=10, fill=I.PARCH + (int(225 * a),))  # parchment tab: readable on dark frames
    d.line((x, y - 14, x + w, y - 14), fill=I.INK + (int(200 * a),), width=3)
    d.text((x, y), text, font=f, fill=I.INK + (int(235 * a),))

def stamp_at(base, t, text, size=130, xy=None, rot=-8):
    if t < 0: return
    k = I.back(min(1.0, t / 0.22))
    if k < 0.3: return  # too small to draw a frame (and the ease can dip below zero)
    TH.stamp(base, xy or (W / 2, H * 0.42), text, max(48, int(size * k)), rot)

def year_roll(base, t, y0, y1, dur=2.2, xy=(W / 2, 170)):
    if t < 0: return
    u = I.ease(t / dur); yr = int(round(y0 + (y1 - y0) * u)); a = I.ease(t / 0.3)
    tag = I.parchment(420, 150, 61); ImageDraw.Draw(tag).text((210, 78), str(yr), font=I.PERIOD(110), fill=I.INK, anchor="mm")
    I.shadowed(base, tag, (xy[0] - 210, xy[1] - 75), a)

def ov(sid, base, f, t, A):
    lt = (f - 1) / FPS; g = lambda n: A.get(n)
    if sid == "L01":
        I.date_card(base, lt - 0.6, "OUTSIDE STIRLING CASTLE", "June \u00b7 1304", 3.6)
        if g("reginald"): I.callout(base, t - wt("Reginald", 1), g("reginald"), "Reginald", -1, -160, "the gatekeeper", 1, 3.2)
    if sid == "L02c": I.tally(base, t - wt("forty", 2) + 0.2, 40, (W * 0.6, H * 0.28), "NIGHTS", 4.5, 1.4)
    if sid == "L04": stamp_at(base, t - wt("no", 4), "NO.", 200, (W / 2, H * 0.4))
    if sid == "L04b" and lt > N_OF[sid] / FPS - 2.2: title(base, lt - (N_OF[sid] / FPS - 2.2), "THE WARWOLF", "Stirling \u00b7 1304", H / 2 - 80, 0.0, 150)
    if sid == "L06": year_roll(base, lt - 0.6, 1298, 1304)
    if sid == "L07": I.date_card(base, lt - 0.3, "STIRLING CASTLE", "Spring \u00b7 1304", 3.4)
    if sid == "L08a":
        if g("cliffs"): I.callout(base, t - wt("cliffs", 8), g("cliffs"), "CLIFFS", -1, -150, "on three sides", 81, 3.6)
        if g("river"): I.callout(base, t - wt("crossing", 8), g("river"), "RIVER FORTH", 1, -150, "the lowest crossing", 82, 3.0)
    if sid == "L08": I.counter(base, t - wt("twelve", 8), 12, "SIEGE ENGINES", (W / 2, 200), 3.0)
    if sid == "L09":
        I.counter(base, t - wt("four", 9), 4, "MONTHS", (W / 2, 200), 2.2)
        cues = [(wt(w_, 9), lab) for w_, lab in (("stone", "STONE BALLS"), ("lead", "LEAD FROM CHURCH ROOFS"), ("greek", "GREEK FIRE"))]
        for i, (t0, lab) in enumerate(cues):  # one label at a time: each ends when the next begins
            nxt = cues[i + 1][0] if i + 1 < len(cues) else t0 + 3.0
            lower_text(base, t, lab, t0, max(0.9, min(3.0, nxt - t0)))
    if sid == "L12" and g("james"): I.callout(base, lt - 0.8, g("james"), "Master James of St George", -1, -220, "Edward's chief engineer", 12)
    if sid == "L13":
        I.counter(base, t - wt("five", 13), 54, "BUILDERS", (W * 0.75, 260), 3.0, figures=54)
        I.counter(base, t - wt("three", 13), 3, "MONTHS, AT LEAST", (W * 0.75, 260), 2.6)
    if sid == "L14": I.counter(base, lt - 0.5, 30, "WAGONS", (W / 2, 220), 3.2)
    if sid == "L15":
        title(base, lt - 0.4, "THE WARWOLF", "\u201cLoup de Guerre\u201d", 150, 0.1)
        lower_text(base, t, "a contemporary chronicle: \u201cun engine horrible\u201d", wt("horrible", 14) - 0.6, 4.4)
    if sid in PLATES: plate(base, lt, PLATES[sid])
    if sid == "L17":
        for i, (n, lab, sub, side) in enumerate((("axle", "AXLE", "the pivot", 1), ("short", "SHORT END", None, -1), ("long", "LONG END", None, 1))):
            if g(n): I.callout(base, lt - 0.6 - i * 1.4, g(n), lab, side, -170, sub, 170 + i)
    if sid == "L18" and g("counterweight"): I.callout(base, t - wt("box", 17), g("counterweight"), "COUNTERWEIGHT", 1, -200, "rocks and earth", 18)
    if sid == "L19" and g("counterweight"): I.callout(base, lt - 2.5, g("counterweight"), "THE BOX RISES", 1, -200, None, 19, 5.0)
    if sid == "L19b" and g("pin"): I.callout(base, t - wt("pin", 19), g("pin"), "THE PIN", 1, -180, "holds the arm down", 191, 3.0)
    if sid == "L20":
        trail(sid, base, f, A, "tip", I.TEAL, int(N_OF[sid] * 0.45), 80)
        if g("counterweight"): I.callout(base, lt - 0.2, g("counterweight"), "THE BOX DROPS", -1, -160, None, 20, 3.0)
    if sid == "L21" and g("sling"): I.callout(base, t - wt("sling", 21), g("sling"), "SLING", 1, -170, "a pouch on two ropes", 21)
    if sid == "L22": trail(sid, base, f, A, "sling", I.TEAL, 1, 90)
    if sid == "L23":
        if g("sling"): I.callout(base, t - wt("hook", 23), g("sling"), "THE HOOK", 1, -200, "one rope slips free", 23, 3.0)
        trail(sid, base, f, A, "stone", I.TEAL, 1, 90)
    if sid == "L24":
        trail(sid, base, f, A, "stone", I.TEAL, 55, 140)
        c = g("castle")
        if c and lt > 0.5:  # the white flag already flying over Stirling (ink)
            x, y = c[0] + 30, c[1] - 110; d = ImageDraw.Draw(base); k = I.ease((lt - 0.5) / 0.4)
            d.line((x, y + 100, x, y + 100 - 110 * k), fill=I.INK + (255,), width=8)
            if k > 0.9: d.polygon([(x, y - 8), (x + 80, y + 2), (x + 68, y + 24), (x + 86, y + 46), (x, y + 44)], fill=I.WHITE + (255,), outline=I.INK + (255,), width=5)
    if sid == "L26" and g("castle"):  # ink white flag rising over Stirling
        c = g("castle"); x, y = c[0], c[1] - 40; d = ImageDraw.Draw(base); k = I.ease((lt - 0.8) / 1.2)
        if k > 0:
            d.line((x, y + 60, x, y + 60 - 150 * k), fill=I.INK + (255,), width=8)
            if k > 0.95:
                fy = y + 60 - 150; d.polygon([(x, fy), (x + 110, fy + 10), (x + 94, fy + 34), (x + 116, fy + 60), (x, fy + 58)], fill=I.WHITE + (255,), outline=I.INK + (255,), width=5)
    if sid == "L25": I.counter(base, t - wt("thirty", 25), 30, "DEFENDERS", (W / 2, 220), 3.0, figures=30)
    if sid == "L27": stamp_at(base, lt - 0.25, "SURRENDER DENIED", 120, (W / 2, H * 0.3))
    if sid == "L28": title(base, t - wt("nobody", 28), "NOBODY IN. NOBODY OUT.", None, 170, 0.0, 84)
    if sid == "L29": trail(sid, base, f, A, "stone", I.TEAL, 1, 120)
    if sid == "L31":
        for n, fh, lab in (("wall1", 30, "1"), ("wall2", 64, "2")):
            if g(n) and f >= fh:
                p = g(n); k = I.back((f - fh) / 6); d = ImageDraw.Draw(base); r = max(8, 60 * k)
                d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=I.INK, width=7, fill=I.PARCH + (235,))
                d.text((p[0], p[1] + 4), lab, font=I.PERIOD(int(84 * max(k, 0.05))), fill=I.INK, anchor="mm")
        if lt > 1.0: lower_text(base, t, "\u201clike an arrow flying through cloth\u201d (Flores Historiarum)", START["L31"] + 1.0, 4.6)
    if sid == "L32": lower_text(base, t, "other sources: finished only after the surrender", START["L32"] + 0.4, 4.8)
    if sid == "L33": I.date_card(base, lt - 0.3, "THE SURRENDER", "24 July \u00b7 1304", 3.6)
    if sid == "L34": stamp_at(base, t - wt("spared", 33), "SPARED", 150, (W / 2, H * 0.38), -6)
    if sid == "L37" and g("reginald"): I.callout(base, lt - 0.8, g("reginald"), "Reginald", -1, -160, "forty nights", 37, 5.0)

N_OF = {e["id"]: e["frames"] for e in EDL}
n = 0
for e in EDL:
    sid = e["id"]; A = anchors(sid)
    for f in range(1, e["frames"] + 1):
        t = e["start"] + (f - 1) / FPS; lt = (f - 1) / FPS; dur = e["frames"] / FPS
        if sid == "L05": base = I.ink_map(lt, dur, marks=[("Falkirk, 1298", -3.78, 56.0, "a Scottish army crushed", max(0.4, wt("falkirk", 6) - e["start"]), "below"),
                                                          ("Stirling", -3.94, 56.12, None, dur, "right")], arrow=None, center=(-3.9, 56.05), zoom=3.2).convert("RGBA")
        elif sid == "L10": base = I.ingredients(lt, dur).convert("RGBA")
        elif sid == "L30": base = portrait_page(I.chronicle, lt, dur)
        elif sid == "L35": base = I.ink_map(lt, dur, marks=[("Stirling", -3.94, 56.12, None, 0.2, "left"), ("Tower of London", -0.076, 51.508, "William Oliphant", 1.2, "right")],
                                            arrow=((-3.8, 55.95), (-0.3, 51.7)), center=(-2.3, 54.0), zoom=0.62, arrow_t=0.5).convert("RGBA")
        elif sid == "L36": base = I.account_roll(lt, dur)
        else: base = frame3d(sid, f)
        if sid == "L17" and lt < 0.8:  # ink -> 3D: wipe from the last ink-orbit frame
            u = lt / 0.8; m = Image.new("L", (W, H), 0); x = -300 + (W + 600) * I.ease(u)
            ImageDraw.Draw(m).polygon([(0, 0), (x + 250, 0), (x - 250, H), (0, H)], fill=255)
            base = Image.composite(base, frame3d("L16", N_OF["L16"]), m); ImageDraw.Draw(base).line([(x + 250, 0), (x - 250, H)], fill=I.BRASS + (255,), width=10)
        fa = max((k for k in A if k <= f), default=None)  # stepped draft renders: hold the last anchors
        ov(sid, base, f, t, A.get(fa, {}) if fa is not None else {})
        if t > sum(N_OF.values()) / FPS - 1.2:  # fade out at the very end
            k = (sum(N_OF.values()) / FPS - t) / 1.2; base = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), base, max(0, k))
        base.convert("RGB").save(os.path.join(TMP, f"f{n:05d}.jpg"), quality=92); n += 1
print("frames", n)

vo = os.path.join(E.EP, "voice", "narration.wav"); T = n / FPS
fc, parts, last = [], [], 0.0
for i, (at, g) in enumerate(E.gap_points() + [(None, 0)]):
    end = at if at is not None else 9999
    fc.append(f"[0:a]atrim={last}:{end},asetpts=PTS-STARTPTS[v{i}]")
    if g: fc.append(f"anullsrc=r=44100:cl=mono,atrim=0:{g}[g{i}]"); parts += [f"[v{i}]", f"[g{i}]"]
    else: parts.append(f"[v{i}]")
    last = end if at is not None else last
fc.append("".join(parts) + f"concat=n={len(parts)}:v=0:a=1,aresample=48000,pan=stereo|c0=c0|c1=c0,highpass=f=70,"
          "acompressor=threshold=-20dB:ratio=3:attack=5:release=80[vo]")
fc.append("[vo]asplit=2[vo1][vok]"); fc.append("[1:a]highpass=f=35,volume=0.5[mu]")
fc.append("[mu][vok]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[mud]"); fc.append("[2:a]volume=0.75[fx]")
fc.append(f"[vo1][mud][fx]amix=inputs=3:normalize=0:duration=longest,atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", vo, "-i", os.path.join(AUD, "music.wav"), "-i", os.path.join(AUD, "sfx.wav"),
       "-framerate", str(FPS), "-i", os.path.join(TMP, "f%05d.jpg"), "-filter_complex", ";".join(fc),
       "-map", "3:v", "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-shortest", OUTF]
subprocess.run(cmd, check=True); print("wrote", OUTF, round(T, 2), "s")
