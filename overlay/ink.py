"""Lodestone 'ink' motion graphics (DRAFT v1). Everything is drawn like a draughtsman's ink on parchment:
callouts that stick to 3D points, a date slip with a wax seal, counters, an ink map, a chronicle page,
and the caption words. Pure Pillow, so it runs anywhere and costs ~0.05 s a frame."""
import json, math, os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "fonts")
W, H = 1080, 1920
INK = (34, 24, 18); PARCH = (236, 222, 190); PARCH2 = (214, 194, 152); BRASS = (204, 146, 62); TEAL = (18, 160, 150)
WHITE = (252, 248, 238); SEAL = (150, 28, 24)

def font(name, size, bold=False):
    f = ImageFont.truetype(os.path.join(FD, name), size)
    if name == "Oswald.ttf":
        try: f.set_variation_by_axes([700 if bold else 500])
        except Exception: pass
    return f
HAND = lambda s: font("ArchitectsDaughter-Regular.ttf", s)
PERIOD = lambda s: font("IMFeENsc28P.ttf", s)
PERIODRM = lambda s: font("IMFeENrm28P.ttf", s)
CAP = lambda s: font("Oswald.ttf", s, True)

def ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def back(t):  # overshoot pop
    t = max(0.0, min(1.0, t)); c = 1.7; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

def wobble_line(d, pts, width, color, seed=0, frac=1.0):
    """Hand-inked polyline drawn on progressively (frac 0..1), with a slight pen wobble."""
    rr = random.Random(seed); out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 14))
        for i in range(n):
            t = i / n; out.append((x0 + (x1 - x0) * t + rr.uniform(-0.8, 0.8), y0 + (y1 - y0) * t + rr.uniform(-0.8, 0.8)))
    out.append(pts[-1]); k = max(2, int(len(out) * frac))
    d.line(out[:k], fill=color, width=width, joint="curve")
    return out[k - 1]

def parchment(w, h, seed=1, torn=True):
    """A parchment tag/slip with mottling and a slightly torn edge."""
    rr = random.Random(seed); im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if torn:
        pts = []
        for x in range(0, w + 1, 12): pts.append((x, rr.uniform(0, 7)))
        for y in range(0, h + 1, 12): pts.append((w - rr.uniform(0, 7), y))
        for x in range(w, -1, -12): pts.append((x, h - rr.uniform(0, 7)))
        for y in range(h, -1, -12): pts.append((rr.uniform(0, 7), y))
        d.polygon(pts, fill=PARCH + (255,))
    else:
        d.rectangle((0, 0, w, h), fill=PARCH + (255,))
    mask = im.split()[3]
    mot = Image.new("RGBA", (w, h), (0, 0, 0, 0)); md = ImageDraw.Draw(mot)
    for i in range(int(w * h / 2500)):  # soft mottling on its own layer (ImageDraw replaces alpha, it doesn't blend)
        x, y, r = rr.uniform(0, w), rr.uniform(0, h), rr.uniform(10, 60)
        md.ellipse((x - r, y - r, x + r, y + r), fill=PARCH2 + (rr.randint(14, 40),))
    mot = mot.filter(ImageFilter.GaussianBlur(14)); im.alpha_composite(mot); im.putalpha(mask)
    ImageDraw.Draw(im).rectangle((10, 10, w - 10, h - 10), outline=INK + (150,), width=2)
    return im

def shadowed(base, im, xy, alpha=1.0):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(im.split()[3].point(lambda a: int(a * 0.35 * alpha)))
    sh = sh.filter(ImageFilter.GaussianBlur(10)); base.alpha_composite(sh, (int(xy[0] + 8), int(xy[1] + 12)))
    if alpha < 1: im = im.copy(); im.putalpha(im.split()[3].point(lambda a: int(a * alpha)))
    base.alpha_composite(im, (int(xy[0]), int(xy[1])))

# ---------------- elements (each draws one frame at local time t seconds) ----------------
def callout(base, t, anchor, text, side=1, dy=-160, sub=None, seed=0, dur=None):
    """Dot on the 3D point, a hand-inked leader line, then the label on a parchment tag."""
    if anchor is None or not anchor[2] or t < 0: return
    if dur is not None and t > dur: return
    fade = 1.0 if dur is None else ease((dur - t) / 0.25)
    ax, ay = anchor[0], anchor[1]
    tw_est = HAND(56).getlength(text) + 100
    if side > 0 and ax + 230 + tw_est > W - 30: side = -1
    if side < 0 and ax - 230 - tw_est < 30: side = 1
    lx, ly = ax + side * 190, max(160, ay + dy)
    d = ImageDraw.Draw(base)
    r = 10 * back(t / 0.25); d.ellipse((ax - r, ay - r, ax + r, ay + r), outline=INK + (int(255 * fade),), width=4)
    if t > 0.12:
        wobble_line(d, [(ax + side * 10, ay - 6), (lx, ly), (lx + side * 40, ly)], 4, INK + (int(255 * fade),), seed, ease((t - 0.12) / 0.35))
    if t > 0.4:
        f = HAND(56); tw = int(d.textlength(text, font=f)) + 56; th = 92 + (44 if sub else 0)
        tag = parchment(tw, th, seed + 3); td = ImageDraw.Draw(tag)
        td.text((28, 14), text, font=f, fill=INK);
        if sub: td.text((30, 84), sub, font=HAND(34), fill=(90, 60, 40))
        s = back((t - 0.4) / 0.3); tag = tag.resize((max(1, int(tw * s)), max(1, int(th * s))))
        x = lx + side * 40 if side > 0 else lx - 40 - tag.width
        x = max(24, min(W - 24 - tag.width, x))
        shadowed(base, tag, (x, ly - tag.height / 2), fade)

def date_card(base, t, l1, l2, dur=2.6):
    if t < 0 or t > dur: return
    a = ease(t / 0.35) * ease((dur - t) / 0.35); card = parchment(760, 240, 11)
    d = ImageDraw.Draw(card); f1, f2 = PERIOD(68), PERIOD(54)
    d.text((380, 76), l1, font=f1, fill=INK, anchor="mm"); d.line((170, 126, 590, 126), fill=INK, width=2)
    d.text((380, 176), l2, font=f2, fill=(110, 40, 26), anchor="mm")
    seal = Image.new("RGBA", (130, 130), (0, 0, 0, 0)); sd = ImageDraw.Draw(seal)
    sd.ellipse((8, 8, 122, 122), fill=SEAL + (255,)); sd.ellipse((26, 26, 104, 104), outline=(110, 16, 14), width=4)
    sd.text((65, 66), "L", font=PERIOD(60), fill=(110, 16, 14), anchor="mm")
    card.alpha_composite(seal.rotate(-12, resample=Image.BICUBIC), (640, 130))
    y = 260 - 40 * (1 - ease(t / 0.4))
    shadowed(base, card.rotate(-2, expand=True, resample=Image.BICUBIC), ((W - 780) / 2, y), a)

def counter(base, t, value, unit, xy=(540, 1240), dur=2.0, figures=0):
    """Big ink number counting up, unit underneath; optional rows of tiny ink figures (one per person)."""
    if t < 0 or t > dur: return
    a = ease(t / 0.2) * ease((dur - t) / 0.25); n = int(round(value * ease(t / 0.9)))
    d = ImageDraw.Draw(base); x, y = xy
    d.text((x, y), str(n), font=CAP(190), fill=WHITE + (int(255 * a),), anchor="mm", stroke_width=10, stroke_fill=INK + (int(255 * a),))
    d.text((x, y + 130), unit, font=CAP(64), fill=BRASS + (int(255 * a),), anchor="mm", stroke_width=6, stroke_fill=INK + (int(255 * a),))
    for i in range(min(figures, n)):  # tally of little ink people
        cx = x - 9 * 28 + (i % 18) * 28 + 14; cy = y + 230 + (i // 18) * 54
        d.ellipse((cx - 6, cy - 22, cx + 6, cy - 10), fill=INK + (int(255 * a),)); d.line((cx, cy - 10, cx, cy + 8), fill=INK + (int(255 * a),), width=4)
        d.line((cx - 8, cy + 20, cx, cy + 8, cx + 8, cy + 20), fill=INK + (int(255 * a),), width=3)

def arc_trail(base, t, pts, color=INK, width=5, dash=True):
    """Ink motion arc through a list of 2D points (e.g. the arm tip's path)."""
    if len(pts) < 2: return
    d = ImageDraw.Draw(base)
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        if dash and i % 2: continue
        d.line((p[0], p[1], q[0], q[1]), fill=color + (230,), width=width)
    hx, hy = pts[-1]; px, py = pts[-2]; ang = math.atan2(hy - py, hx - px)
    for s in (-0.5, 0.5):
        d.line((hx, hy, hx - 34 * math.cos(ang + s), hy - 34 * math.sin(ang + s)), fill=color + (230,), width=width)

def ink_map(t, dur, data_path=os.path.join(HERE, "data", "isles.json")):
    """Full-frame parchment map: coastline inks itself in, Stirling marked, England's reach shaded."""
    base = parchment(W, H, 21, torn=False).convert("RGBA"); d = ImageDraw.Draw(base)
    geo = json.load(open(data_path))
    z = 1 + 0.06 * ease(t / dur)  # slow push toward Stirling
    lon0, lat0, sx = -4.2, 55.6, 170 * z  # centre near the Forth
    def P(lon, lat): return (W / 2 + (lon - lon0) * sx * math.cos(math.radians(56)), H / 2 - (lat - lat0) * sx)
    frac = ease(t / 1.6)
    for k, polys in geo.items():
        for i, poly in enumerate(polys):
            pts = [P(*p) for p in poly]; pts.append(pts[0])
            wobble_line(d, pts, 4, INK + (235,), i, frac)
    for i in range(12):  # sea hatching
        y = 140 + i * 140; d.line((60, y, 220, y + 6), fill=INK + (40,), width=2)
    sx_, sy_ = P(-3.94, 56.12)
    if t > 1.2:
        r = 22 * back((t - 1.2) / 0.3); d.ellipse((sx_ - r, sy_ - r, sx_ + r, sy_ + r), fill=SEAL + (255,), outline=INK, width=4)
        d.text((sx_ + 40, sy_ - 70), "Stirling", font=PERIOD(78), fill=INK)
        d.text((sx_ + 44, sy_ + 6), "the last one", font=HAND(46), fill=(120, 40, 26))
    lx, ly = P(-1.5, 53.2)
    d.text((lx, ly), "ENGLAND", font=PERIOD(64), fill=INK + (170,), anchor="mm")
    d.text(P(-4.6, 57.6), "SCOTLAND", font=PERIOD(64), fill=INK + (170,), anchor="mm")
    if t > 1.6:  # Edward's march north: inked arrow
        a0, a1 = P(-1.6, 53.9), P(-3.7, 55.95)
        e = wobble_line(d, [a0, ((a0[0] + a1[0]) / 2 + 60, (a0[1] + a1[1]) / 2), a1], 7, SEAL + (230,), 5, ease((t - 1.6) / 0.8))
    return base

def chronicle(t, dur):
    """A chronicle page (pseudo-script, never a fake quotation), one line underlined in brass,
    with a marginal ink drawing of a stone passing through two walls."""
    rr = random.Random(31); base = parchment(W, H, 33, torn=False); d = ImageDraw.Draw(base)
    d.text((W / 2, 170), "Flores Historiarum", font=PERIOD(80), fill=(110, 30, 22), anchor="mm")
    d.text((W / 2, 250), "a monastic chronicle", font=HAND(40), fill=INK + (200,), anchor="mm")
    d.rectangle((120, 330, 250, 460), fill=(120, 30, 22)); d.text((185, 395), "O", font=PERIOD(110), fill=PARCH, anchor="mm")
    y = 340
    for ln in range(22):
        x = 270 if ln < 3 else 120; end = W - 120 - rr.uniform(0, 60)
        while x < end:
            wlen = rr.uniform(30, 110)
            pts = [(x + i * 6, y + 24 + 6 * math.sin(i * 1.3 + ln)) for i in range(int(wlen / 6))]
            if len(pts) > 1: d.line(pts, fill=INK + (190,), width=5)
            x += wlen + 22
        if ln == 11 and t > 0.6:
            d.line((120, y + 50, 120 + (W - 240) * ease((t - 0.6) / 0.6), y + 50), fill=BRASS + (255,), width=10)
        y += 62
    if t > 0.9:  # margin sketch
        ox, oy = 640, 1500; a = ease((t - 0.9) / 0.6)
        for k in range(2):
            d.rectangle((ox + k * 150, oy, ox + k * 150 + 40, oy + 220), outline=INK + (int(255 * a),), width=5)
            d.ellipse((ox + k * 150 + 2, oy + 90, ox + k * 150 + 38, oy + 130), fill=PARCH + (255,))
        wobble_line(d, [(ox - 160, oy + 40), (ox + 20, oy + 110), (ox + 360, oy + 112)], 5, INK + (int(255 * a),), 3, a)
        d.ellipse((ox + 340, oy + 92, ox + 380, oy + 132), fill=INK + (int(255 * a),))
    s = 1 + 0.05 * ease(t / dur)
    im = base.resize((int(W * s), int(H * s)), Image.BICUBIC)
    return im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))

def caption(base, words, hi):
    """2-3 big words, one highlighted in brass (research: Deconstructed / Shorts norm)."""
    d = ImageDraw.Draw(base); f = CAP(92); txt = [w.upper() for w in words]
    widths = [d.textlength(w + " ", font=f) for w in txt]; x = (W - sum(widths)) / 2; y = 1290
    for w, wd in zip(txt, widths):
        d.text((x, y), w, font=f, fill=(BRASS if w.strip(".,?!").lower() in hi else WHITE), stroke_width=9, stroke_fill=INK)
        x += wd
