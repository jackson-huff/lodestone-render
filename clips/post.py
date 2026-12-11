"""Overlay pass for the style clips: golf-style shot tracer from the true simulated arc, animated stat panels,
labels with leader lines, animated text. Every element eases in and out, and is placed where it does not cover
the subject (it checks the stone, machine and target screen positions over its whole time on screen).
  python post.py <frames_dir> <clip> <style> <out_dir>      -> out_dir/%04d.png and out_dir/ui.json
"""
import sys, os, json, math, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = (1080, 1920) if os.environ.get("LODESTONE_ASPECT") == "9x16" else (1920, 1080)
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "overlay", "fonts")
SYS = "/System/Library/Fonts/"; SUP = SYS + "Supplemental/"


def font(path, size, index=0):
    try: return ImageFont.truetype(path, size, index=index)
    except Exception: return ImageFont.truetype(SYS + "Helvetica.ttc", size)


FONTS = {
    "avenir": lambda s, b=False: font(SYS + "Avenir Next.ttc", s, 2 if b else 0),
    "avenir_c": lambda s, b=True: font(SYS + "Avenir Next Condensed.ttc", s, 2 if b else 0),
    "helv": lambda s, b=False: font(SYS + "HelveticaNeue.ttc", s, 1 if b else 0),
    "futura": lambda s, b=True: font(SUP + "Futura.ttc", s, 2 if b else 0),
    "din": lambda s, b=True: font(SUP + "DIN Alternate Bold.ttf", s),
    "dinc": lambda s, b=True: font(SUP + "DIN Condensed Bold.ttf", s),
    "oswald": lambda s, b=True: font(os.path.join(FD, "Oswald.ttf"), s),
    "fell": lambda s, b=False: font(os.path.join(FD, "IMFeENsc28P.ttf"), s),
    "hand": lambda s, b=False: font(os.path.join(FD, "ArchitectsDaughter-Regular.ttf"), s),
}


def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo3(u): u = clamp(u); return 1 - (1 - u) ** 3
def eio(u): u = clamp(u); return u * u * (3 - 2 * u)
def eback(u, s=1.7): u = clamp(u); u -= 1; return 1 + u * u * ((s + 1) * u + s)
def life(f, f0, f1, fin=8, fout=8):
    """0..1 in, 1 hold, 1..0 out, eased."""
    if f < f0 or f > f1: return 0.0
    return min(eo3((f - f0) / fin), eio((f1 - f) / fout))


class Ctx:
    def __init__(self, meta):
        self.m = meta; self.ev = meta.get("events", {}); self.st = meta.get("stats", {}); self.fps = meta["fps"]; self.ui = []

    def fr(self, f): return self.m["frames"][str(max(1, min(self.m["n"], f)))]
    def t(self, f): return (f - 1) / self.fps
    def sound(self, f, kind, **kw): self.ui.append(dict(t=self.t(f), kind=kind, **kw))

    def clear_spot(self, f0, f1, box_wh, cands, avoid=("stone", "pivot", "target", "top", "box")):
        """Pick the candidate top-left corner whose box stays farthest from the subject over f0..f1."""
        best, bd = cands[0], -1
        for (x, y) in cands:
            dmin = 1e9
            for f in range(f0, f1 + 1, 3):
                fr = self.fr(f)
                for n in avoid:
                    px, py, vis = fr[n]
                    if not vis or not (-200 < px < W + 200 and -200 < py < H + 200): continue
                    dx = max(x - px, 0, px - (x + box_wh[0])); dy = max(y - py, 0, py - (y + box_wh[1]))
                    dmin = min(dmin, math.hypot(dx, dy))
            if dmin > bd: best, bd = (x, y), dmin
        return best


# ---------------------------------------------------------------- drawing primitives
def glow_line(base, pts, col, width, glow=10, alpha=1.0, glow_a=0.7):
    if len(pts) < 2 or alpha <= 0: return
    L = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.line(pts, fill=col + (int(255 * alpha * glow_a),), width=width + glow, joint="curve")
    L = L.filter(ImageFilter.GaussianBlur(glow)); base.alpha_composite(L)
    L2 = Image.new("RGBA", base.size, (0, 0, 0, 0)); d2 = ImageDraw.Draw(L2)
    d2.line(pts, fill=col + (int(255 * alpha),), width=width, joint="curve")
    for p in (pts[0], pts[-1]): d2.ellipse([p[0] - width / 2, p[1] - width / 2, p[0] + width / 2, p[1] + width / 2], fill=col + (int(255 * alpha),))
    base.alpha_composite(L2)


def dashed(d, pts, col, width, dash=14, gap=10):
    acc, on = 0.0, True
    for a, b in zip(pts, pts[1:]):
        seg = math.dist(a, b); s = 0.0
        while s < seg:
            step = min((dash if on else gap) - acc, seg - s); u0, u1 = s / seg, (s + step) / seg
            if on: d.line([(a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0), (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)], fill=col, width=width)
            s += step; acc += step
            if acc >= (dash if on else gap) - 1e-6: acc = 0; on = not on


NEAR = 4.0  # m: arc points closer to the camera than this are not drawn (they project wildly)


class TracerFold(AssertionError): pass


def arc_progress(C, f):
    """Fraction of the flight done at frame f (by sim time), and the arc points that are safely in front of the camera."""
    fr = C.fr(f); m = C.m; u = (fr["ts"] - m["t_rel"]) / (m["t_imp"] - m["t_rel"])
    return u, [(p[0], p[1]) for p in fr["arc"] if p[2] > NEAR]


def arc_runs(C, f, s0, s1):
    """The projected arc between flight fractions s0 and s1 as unbroken polylines. Samples stay in flight order (indices are
    never shifted by culling), the ends are interpolated exactly, and any sample nearer than NEAR breaks the line."""
    arc = C.fr(f)["arc"]; n = len(arc) - 1; s0, s1 = clamp(s0), clamp(s1)
    if s1 <= s0: return []
    def at(sv):
        x = sv * n; k = min(n - 1, int(x)); t = x - k; a, b = arc[k], arc[k + 1]
        if a[2] <= NEAR or b[2] <= NEAR: return None
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    seq = [at(s0)] + [(p[0], p[1]) if p[2] > NEAR else None for p in arc[int(s0 * n) + 1: int(math.ceil(s1 * n))]] + [at(s1)]
    runs, cur = [], []
    for p in seq:
        if p is None:
            if len(cur) > 1: runs.append(cur)
            cur = []
        else: cur.append(p)
    if len(cur) > 1: runs.append(cur)
    return runs


def check_runs(runs, f, what="tracer"):
    """Hard gate: a drawn flight path may never fold back on itself (Jackson, 2026-12-10). Turns sharper than 75 degrees
    between steps or a crossing of its own line raise TracerFold, which stops the build."""
    for r in runs:
        pts = [r[0]]
        for p in r[1:]:
            if math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) >= 3: pts.append(p)
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            v1 = (b[0] - a[0], b[1] - a[1]); v2 = (c[0] - b[0], c[1] - b[1])
            cs = (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2) + 1e-9)
            if cs < math.cos(math.radians(75)): raise TracerFold(f"{what} folds at frame {f} near {b}")
        segs = list(zip(pts, pts[1:]))
        for i in range(len(segs)):
            for j in range(i + 2, len(segs)):
                if _cross(segs[i], segs[j]): raise TracerFold(f"{what} crosses itself at frame {f}")


def _cross(s1, s2):
    (a, b), (c, d) = s1, s2
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def flight_line(base, C, f, s0, s1, col, width, glow, alpha, what="tracer"):
    runs = arc_runs(C, f, s0, s1); check_runs(runs, f, what)
    for r in runs: glow_line(base, r, col, width, glow, alpha)
    return runs


def flight_dashes(base, C, f, s0, s1, col, width=3, on=12, off=8, what="trail"):
    runs = arc_runs(C, f, s0, s1); check_runs(runs, f, what); d = ImageDraw.Draw(base)
    for r in runs: dashed(d, r, col, width, on, off)


def apex_pt(C, f):
    """The true apex on screen, only where it reads as the top of the arc (above the descending stone, inside the frame)."""
    fr = C.fr(f); a, s = fr.get("apex"), fr["stone"]
    if not (a and a[2]) or not (0 < a[0] < W and 0 < a[1] < H) or (s[2] and a[1] > s[1] - 20): return None
    return (a[0], a[1])


def tracer(base, C, f, col=(255, 214, 64), width=6, glow=12, future=None, tail_fade=False, fade_after=18):
    u, _ = arc_progress(C, f)
    if u <= 0: return
    imp = C.ev["impact"]; a = 1.0 if f <= imp else clamp(1 - (f - imp) / fade_after)
    if a <= 0: return
    check_on_stone(C, f, u)
    if future and u < 1: flight_dashes(base, C, f, u, 1, future + (int(150 * a),), 3, what="future path")
    flight_line(base, C, f, 0, u, col, width, glow, a)


class TracerOffStone(AssertionError): pass


def check_on_stone(C, f, u, tol=None):
    """Hard gate (Jackson 2026-12-11, 'the line isn't following the stone'): while the stone flies and is on screen, the
    head of the drawn line must sit on the stone's own projection, or the build stops."""
    if not (0.02 < u < 0.98): return
    fr = C.fr(f); sx, sy, vis = fr["stone"]
    if not vis or not (0 <= sx <= W and 0 <= sy <= H): return
    arc = fr["arc"]; n = len(arc) - 1; x = u * n; k = min(n - 1, int(x)); t = x - k; a_, b_ = arc[k], arc[k + 1]
    if a_[2] <= NEAR or b_[2] <= NEAR: return
    hx, hy = a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t
    tol = tol or max(18.0, 0.02 * W); d = math.hypot(hx - sx, hy - sy)
    C.m.setdefault("_stone_gap", []).append([f, round(d, 1)])
    if d > tol: raise TracerOffStone(f"tracer head is {d:.0f}px from the stone at frame {f} (stone {sx:.0f},{sy:.0f} head {hx:.0f},{hy:.0f})")


def text(base, xy, s, fnt, col, alpha=1.0, anchor="la", shadow=None, stroke=0, stroke_col=(0, 0, 0)):
    if alpha <= 0: return
    L = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    if shadow: d.text((xy[0] + shadow, xy[1] + shadow), s, font=fnt, fill=(0, 0, 0, int(140 * alpha)), anchor=anchor)
    d.text(xy, s, font=fnt, fill=col + (int(255 * alpha),), anchor=anchor, stroke_width=stroke, stroke_fill=stroke_col + (int(255 * alpha),))
    base.alpha_composite(L)


def typewriter(s, u):  # letters revealed with the narration's pace
    n = int(round(len(s) * clamp(u))); return s[:n]


def rrect(base, box, r, fill, alpha=1.0, outline=None, width=2):
    if alpha <= 0: return
    L = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle(box, r, fill=fill[:3] + (int(fill[3] * alpha) if len(fill) > 3 else int(255 * alpha),),
                        outline=(outline + (int(255 * alpha),)) if outline else None, width=width)
    base.alpha_composite(L)


def leader(base, C, f, anchor, label, lf, col, fnt, f0, f1, side=(1, -1), dist=170, box=True, bg=(20, 22, 26, 210), pad=12):
    """A label joined to a 3D point by a line that draws itself out, then the label slides out of the line's end."""
    fr = C.fr(f); px, py, vis = fr[anchor]
    if not vis: return
    k = life(f, f0, f1, 10, 8)
    if k <= 0: return
    ex, ey = px + side[0] * dist * 0.7, py + side[1] * dist * 0.6
    u = eo3((f - f0) / 9); d = ImageDraw.Draw(base)
    mx, my = px + (ex - px) * u, py + (ey - py) * u
    d.line([(px, py), (mx, my)], fill=col + (int(255 * k),), width=3)
    d.ellipse([px - 6, py - 6, px + 6, py + 6], outline=col + (int(255 * k),), width=3)
    if u > 0.6:
        v = eo3((f - f0 - 6) / 8); tw = d.textlength(label, font=fnt); th = fnt.size
        x0 = ex if side[0] > 0 else ex - tw - 2 * pad; y0 = ey - th / 2 - pad
        if box: rrect(base, [x0 - 0 + (1 - v) * -20 * side[0], y0, x0 + tw + 2 * pad, y0 + th + 2 * pad], 8, bg, k * v)
        text(base, (x0 + pad + (1 - v) * -20 * side[0], y0 + pad - 2), label, fnt, lf, k * v)


def panel_stats(base, C, f, f0, rows, fnt_l, fnt_v, xy, colors, every=6, hold=60, w=330, bg=(12, 14, 18, 215), accent=(255, 214, 64), sound=True):
    """Golf-broadcast stat stack: each row slides in from the left, its number counts up, then the stack slides out."""
    x0, y0 = xy; fend = f0 + every * len(rows) + hold
    for i, (lab, val, unit, dec) in enumerate(rows):
        fs = f0 + i * every; k = life(f, fs, fend + i * 2, 9, 10)
        if k <= 0: continue
        if sound and f == fs: C.sound(f, "swish", dur=0.3, gain=-4)
        cnt = eo3((f - fs) / 16); v = val * cnt
        if sound and f - fs in (4, 8, 12): C.sound(f, "tick", gain=-8)
        y = y0 + i * 66; xs = x0 - (1 - eo3((f - fs) / 9)) * 60
        rrect(base, [xs, y, xs + w, y + 58], 6, bg, k)
        rrect(base, [xs, y, xs + 7, y + 58], 2, accent + (255,), k)
        text(base, (xs + 20, y + 30), lab, fnt_l, colors[0], k, "lm")
        text(base, (xs + w - 16, y + 30), f"{v:.{dec}f}{unit}", fnt_v, colors[1], k, "rm")


# ---------------------------------------------------------------- styles
def rows(st):
    return [("LAUNCH SPEED", st["speed"], " m/s", 0), ("LAUNCH ANGLE", st["angle"], "°", 0),
            ("APEX", st["apex"], " m", 0), ("CARRY", st["carry"], " m", 0), ("HANG TIME", st["flight"], " s", 1)]


def style_lodestone(base, C, f):
    """Combined rules with Primal Space mixed in (2026-12-10): Primal serif place and date typed on over the grass; red
    ink arrow on the pin; golf tracer from the true arc that stays on (Primal), with the broadcast stat stack counting up
    on the clear side; apex dot; impact rings and the strike speed; then the pull-back shows the whole arc with a dashed
    ground line and the carry typed on (Primal)."""
    ev = C.ev; tr, rl, im = ev["trigger"], ev["release"], ev["impact"]; n = C.m["n"]
    k = 0 if C.m.get("no_place") else life(f, 10, tr - 16, 1, 7)
    if k:
        u = (f - 10) / 12; fs = FONTS["fell"](44)
        text(base, (80, H - 122), typewriter("Stirling", u * 1.6), fs, (255, 255, 255), k, "ls", shadow=2)
        text(base, (80, H - 76), typewriter("July 1304", u * 1.6 - 0.6), fs, (238, 236, 230), k, "ls", shadow=2)
    pin = C.fr(f).get("pin")
    if pin and pin[2] and tr - 8 <= f <= tr + 8:
        k = life(f, tr - 8, tr + 8, 4, 4); p2 = C.fr(f)["pin_to"]; dx, dy = p2[0] - pin[0], p2[1] - pin[1]; L = math.hypot(dx, dy) + 1e-6
        ln = 30 + 170 * eo3((f - tr + 8) / 5)
        arrow(base, (pin[0] + dx / L * 30, pin[1] + dy / L * 30), (pin[0] + dx / L * ln, pin[1] + dy / L * ln), (196, 36, 28), 9, 30, k)
    u, _ = arc_progress(C, f)
    if u > 0:
        flash = im <= f < im + 3
        check_on_stone(C, f, u)
        flight_line(base, C, f, 0, u, (255, 255, 255) if flash else (240, 196, 92), 6, 14, 1.0 if f < im + 3 else 0.9)
        if rl <= f < rl + 14 and C.fr(f)["arc"][0][2] > NEAR:
            p0 = C.fr(f)["arc"][0]; r = 10 + 30 * eo3((f - rl) / 10)
            ImageDraw.Draw(base).ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], outline=(255, 214, 140, int(255 * (1 - (f - rl) / 14))), width=3)
    st = C.st; fn = FONTS["oswald"]
    spot = C.clear_spot(rl + 4, im - 20, (360, 340), [(W - 430, 80), (W - 430, H - 420), (70, 80), (70, H - 440)])
    panel_stats(base, C, f, rl + 6, rows(st), fn(24), fn(34), spot, ((214, 200, 170), (255, 246, 226)), every=5, hold=max(20, im - 46 - rl - 30), accent=(240, 196, 92))
    ap = apex_pt(C, f)
    if ap and 0.45 < u and f < im + 4:
        k = life(f, rl + 34, im + 4, 6, 6); sc = eback((f - rl - 34) / 8)
        ImageDraw.Draw(base).ellipse([ap[0] - 8 * sc, ap[1] - 8 * sc, ap[0] + 8 * sc, ap[1] + 8 * sc], fill=(240, 196, 92, int(255 * k)))
        text(base, (ap[0], ap[1] - 40), typewriter(f"apex {st['apex']:.0f} m", (f - rl - 36) / 8), FONTS["hand"](38), (255, 244, 220), k, "mm", shadow=2)
    if im <= n:
        tg = C.fr(f)["target"]
        if im <= f < im + 12 and tg[2]:
            d = ImageDraw.Draw(base)
            for r in range(3):
                u2 = clamp((f - im - r * 2) / 9)
                if 0 < u2 < 1: rad = 30 + 190 * eo3(u2); d.ellipse([tg[0] - rad, tg[1] - rad, tg[0] + rad, tg[1] + rad], outline=(240, 196, 92, int(220 * (1 - u2))), width=4)
        k = life(f, im + 3, im + 15, 3, 3)
        if k:
            sp = C.clear_spot(im + 3, im + 15, (520, 70), [(W - 600, 90), (80, 90), (W - 600, H - 200)])
            text(base, (sp[0], sp[1] + 30), f"strikes at about {st['impact_speed']:.0f} m/s", FONTS["hand"](40), (255, 244, 220), k, "lm", shadow=2)
    if f >= im + 16:  # Primal pull-back: dashed ground line machine -> wall drawn in 0.6 s, then the carry typed on
        fr = C.fr(f); r0, tg = fr["root"], fr["target"]
        if r0[2] and tg[2]:
            uu = eo3((f - im - 16) / 12); d = ImageDraw.Draw(base); x1 = r0[0] + (tg[0] - r0[0]) * uu; y1 = r0[1] + (tg[1] - r0[1]) * uu
            dashed(d, [(r0[0], r0[1]), (x1, y1)], (255, 255, 255, 230), 3, 14, 9)
            for p in ((r0[0], r0[1]), (x1, y1)) if uu >= 1 else ((r0[0], r0[1]),): d.line([(p[0], p[1] - 14), (p[0], p[1] + 14)], fill=(255, 255, 255, 230), width=3)
            if uu >= 1:
                mx, my = (r0[0] + tg[0]) / 2, (r0[1] + tg[1]) / 2 + 46
                text(base, (mx, my), typewriter(f"{st['carry']:.0f} m", (f - im - 28) / 6), FONTS["fell"](44), (255, 255, 255), 1.0, "mm", shadow=2)
    text(base, (W - 40, H - 30), "trajectory and numbers: physics model estimate", FONTS["avenir"](20), (230, 220, 200), 0.6, "rs")


def words_in(base, f, f0, words, xy, fnt, gap=6, hold=36, col=(255, 255, 255)):
    """Heavy caps, word by word (Mustard), then the whole line slides out left with a smear (motion-blur look)."""
    end = f0 + gap * len(words) + hold
    if f < f0 or f > end + 10: return
    x = xy[0]; out = eio((f - end) / 10) if f > end else 0; d = ImageDraw.Draw(base)
    for i, w in enumerate(words):
        k = eo3((f - f0 - i * gap) / 6)
        if k <= 0: break
        dx = -out * 700
        for g in range(4 if out > 0 else 1):  # smear copies while moving out
            text(base, (x + dx + g * 18 * out, xy[1] + (1 - k) * 18), w, fnt, col, k * (1 - out) * (1 if g == 0 else 0.25), "ls", shadow=2)
        x += d.textlength(w + " ", font=fnt)


def style_mustard(base, C, f):
    ev = C.ev; rl, im = ev["release"], ev["impact"]
    tracer(base, C, f, (242, 176, 74), 6, 12, fade_after=10)
    u, pts = arc_progress(C, f)
    if apex_pt(C, f) and 0.45 < u and f < im + 10 and pts:  # apex label, pen-drawn in, out of the stone's path
        ap = apex_pt(C, f); k = life(f, rl + 40, im + 8, 10, 8)
        text(base, (ap[0], ap[1] - 44), typewriter(f"apex ~{C.st['apex']:.0f} m", (f - rl - 40) / 10), FONTS["hand"](40), (255, 240, 210), k, "mm", shadow=2)
    if im <= C.m["n"]:
        words_in(base, f, im + 4, ["STIRLING,", "1304"], (110, H - 120), FONTS["avenir"](64, True), 6, 30)
        if f == im + 4: C.sound(f, "swish", dur=0.3, gain=-6)


def pen_wipe(base, f, f0, f1, s, xy, fnt, col=(40, 28, 20), paper=True):
    """Lower third written on with a pen-stroke wipe left to right, out by fade."""
    k = life(f, f0, f1, 1, 8)
    if not k: return
    d = ImageDraw.Draw(base); tw = d.textlength(s, font=fnt); u = eo3((f - f0) / 10)
    L = Image.new("RGBA", base.size, (0, 0, 0, 0))
    if paper: rrect(L, [xy[0] - 24, xy[1] - fnt.size - 14, xy[0] + tw + 24, xy[1] + 18], 6, (236, 222, 190, 230), 1.0, (120, 90, 50), 2)
    text(L, xy, s, fnt, col, 1.0, "ls")
    mask = Image.new("L", base.size, 0); ImageDraw.Draw(mask).rectangle([0, 0, xy[0] - 30 + (tw + 60) * u, H], fill=int(255 * k))
    base.alpha_composite(Image.composite(L, Image.new("RGBA", base.size, (0, 0, 0, 0)), mask))
    if 0 < u < 1:  # the pen nib
        x = xy[0] - 30 + (tw + 60) * u; d.line([(x, xy[1] - fnt.size), (x - 10, xy[1] + 8)], fill=(40, 28, 20, 200), width=3)


def arrow(base, p, q, col, w=8, head=26, alpha=1.0):
    d = ImageDraw.Draw(base); dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy) + 1e-6; ux, uy = dx / L, dy / L
    e = (q[0] - ux * head * 0.8, q[1] - uy * head * 0.8); c = col + (int(255 * alpha),)
    d.line([p, e], fill=c, width=w)
    d.polygon([q, (e[0] - uy * head * 0.55, e[1] + ux * head * 0.55), (e[0] + uy * head * 0.55, e[1] - ux * head * 0.55)], fill=c)


def style_animagraffs(base, C, f):
    ev = C.ev; tr, rl, im = ev["trigger"], ev["release"], ev["impact"]; fl = FONTS["helv"](30); wh = (255, 255, 255)
    # one label, lower case, tracking the box, never over it; line draws 0.2 s, text fades 0.25 s
    leader(base, C, f, "box", "counterweight", wh, wh, fl, 65, tr - 14, side=(-1, -1), dist=210, bg=(26, 30, 36, 190))
    # the pin's red arrow: in the direction it moves (screen direction of the pin's slide), drawn in 0.2 s, leaves with it
    pin = C.fr(f).get("pin")
    if pin and pin[2] and tr - 10 <= f <= tr + 6:
        k = life(f, tr - 10, tr + 6, 5, 4); p2 = C.fr(f).get("pin_to", pin)
        dx, dy = p2[0] - pin[0], p2[1] - pin[1]; L = math.hypot(dx, dy) + 1e-6; ln = 0.2 * H * eo3((f - tr + 10) / 5)
        arrow(base, (pin[0] - dx / L * 20, pin[1] - dy / L * 20), (pin[0] + dx / L * ln, pin[1] + dy / L * ln), (220, 40, 40), 9, 30, k)
    # golf tracer: white-to-gold ink line, dotted pale trail left behind
    u, pts = arc_progress(C, f)
    if u > 0:
        a = 1.0 if f <= im else clamp(1 - (f - im - 8) / 10); hu = max(0, clamp(u) - 0.1)
        if a > 0:
            flight_dashes(base, C, f, 0, hu, (255, 246, 220, int(170 * a)), 3, 4, 9)
            flight_line(base, C, f, hu, u, (255, 214, 120), 6, 10, a)
    pen_wipe(base, f, rl + 30, rl + 30 + 48, "Stirling Castle, 1304", (90, H - 90), FONTS["fell"](48))
    text(base, (W - 40, H - 30), "physics model estimate", FONTS["helv"](20), (235, 235, 235), 0.6, "rs")


def ink_band(base, f, f0, f1, s, xy, fnt, anchor="mm"):
    """Serif label on a dark ink band, drawn in left to right in 0.3 s, wiped out in 0.25 s (Jared Owen, animated)."""
    if f < f0 or f > f1 + 6: return
    d = ImageDraw.Draw(base); tw = d.textlength(s, font=fnt); x0 = xy[0] - tw / 2 - 18 if anchor == "mm" else xy[0]
    L = Image.new("RGBA", base.size, (0, 0, 0, 0)); rrect(L, [x0, xy[1] - fnt.size / 2 - 12, x0 + tw + 36, xy[1] + fnt.size / 2 + 14], 4, (24, 20, 16, 215))
    text(L, (x0 + 18, xy[1]), s, fnt, (246, 236, 214), 1.0, "lm")
    u_in = eo3((f - f0) / 7); u_out = eio((f - f1) / 6) if f > f1 else 0
    mask = Image.new("L", base.size, 0); ImageDraw.Draw(mask).rectangle([x0 + (tw + 36) * u_out, 0, x0 + (tw + 36) * u_in, H], fill=255)
    base.alpha_composite(Image.composite(L, Image.new("RGBA", base.size, (0, 0, 0, 0)), mask))


def style_jaredowen(base, C, f):
    ev = C.ev; tr, rl, im = ev["trigger"], ev["release"], ev["impact"]; fs = FONTS["fell"](52)
    bx = C.fr(f)["box"]
    if 25 <= f <= 85 and bx[2]:  # teal glow ring on the counterweight (fades in 0.25 s at 1 s)
        k = life(f, 25, 85, 6, 6); L = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(L)
        d.ellipse([bx[0] - 95, bx[1] - 85, bx[0] + 95, bx[1] + 85], outline=(40, 220, 200, int(220 * k)), width=6)
        base.alpha_composite(L.filter(ImageFilter.GaussianBlur(3)))
    f0, f1 = 32, tr + 4  # label while the box is in shot, in the clear top-left; arrow beside the box along its fall
    if f0 <= f <= f1 + 6:
        ink_band(base, f, f0, f1, "Counterweight", (90, 120), fs, anchor="la")
        if bx[2]:
            k = life(f, f0 + 4, f1, 6, 6); arrow(base, (bx[0] + 130, bx[1] - 60), (bx[0] + 130, bx[1] - 60 + 150 * eo3((f - f0 - 4) / 8)), (246, 236, 214), 5, 22, k)
    tracer(base, C, f, (255, 236, 170), 6, 8, fade_after=14)
    u, pts = arc_progress(C, f)
    if apex_pt(C, f) and pts and u > 0.5 and f < im + 6:
        ap = apex_pt(C, f); sc = eback((f - (rl + 40)) / 8) if f >= rl + 40 else 0
        if sc > 0: ImageDraw.Draw(base).ellipse([ap[0] - 9 * sc, ap[1] - 9 * sc, ap[0] + 9 * sc, ap[1] + 9 * sc], fill=(255, 236, 170, 255))
    if im <= C.m["n"] and im <= f < im + 10:  # four pulse rings at the impact
        tg = C.fr(f)["target"]; d = ImageDraw.Draw(base)
        for r in range(4):
            u2 = clamp((f - im - r * 2) / 8)
            if 0 < u2 < 1: rad = 30 + 160 * eo3(u2); d.ellipse([tg[0] - rad, tg[1] - rad, tg[0] + rad, tg[1] + rad], outline=(255, 236, 170, int(220 * (1 - u2))), width=4)
    if im <= C.m["n"]: ink_band(base, f, im + 2, im + 38, "Stirling Castle, 1304", (90, H - 110), FONTS["fell"](48), anchor="la")


def style_realengineering(base, C, f):
    ev = C.ev; tr, rl, im = ev["trigger"], ev["release"], ev["impact"]
    k = life(f, 8, 51, 10, 8)
    if k:  # scene caption: serif caps + tracked date, on the dark ground, fade in 0.4 s, out 0.3 s
        text(base, (110, H - 190), "STIRLING CASTLE", FONTS["fell"](58), (245, 240, 230), k, "ls", shadow=2)
        text(base, (114, H - 145), "  ".join("JULY 1304"), FONTS["din"](22), (220, 215, 205), k, "ls", shadow=2)
    leader(base, C, f, "box", "COUNTERWEIGHT", (40, 28, 20), (240, 230, 210), FONTS["din"](26), tr + 12, rl - 16, side=(1, -1), dist=230, bg=(236, 222, 190, 225))
    # gold ink tracer from the true arc; tapers; holds to the wall; fades 0.5 s after impact
    tracer(base, C, f, (232, 186, 80), 6, 14, fade_after=12)
    u, pts = arc_progress(C, f)
    if apex_pt(C, f) and pts and rl + 60 <= f < im + 10:
        ap = apex_pt(C, f); kk = life(f, rl + 60, im + 10, 5, 5); d = ImageDraw.Draw(base)
        d.ellipse([ap[0] - 6, ap[1] - 6, ap[0] + 6, ap[1] + 6], fill=(232, 186, 80, int(255 * kk)))
        text(base, (ap[0], ap[1] + 40), "APEX", FONTS["din"](26), (245, 240, 230), kk, "mm", shadow=2)
    text(base, (W - 40, H - 30), "trajectory: physics model estimate", FONTS["din"](20), (220, 230, 240), 0.6, "rs")


def shake(img, f, f0, amp=6, frames=8):
    if not (f0 <= f < f0 + frames): return img
    a = amp * (1 - (f - f0) / frames); import random as _r; r = _r.Random(f)
    return img.transform(img.size, Image.AFFINE, (1, 0, r.uniform(-a, a), 0, 1, r.uniform(-a, a)), resample=Image.BILINEAR)


def style_primalspace(base, C, f):
    ev = C.ev; tr, rl, im = ev["trigger"], ev["release"], ev["impact"]; n = C.m["n"]
    k = life(f, 14, 55, 1, 7)
    if k:  # serif small caps typed on over 0.5 s, lower-left on the grass
        u = (f - 14) / 12; fs = FONTS["fell"](40)
        text(base, (80, H - 120), typewriter("Stirling", u * 1.6), fs, (255, 255, 255), k, "ls", shadow=2)
        text(base, (80, H - 76), typewriter("July 1304", u * 1.6 - 0.6), fs, (235, 235, 235), k, "ls", shadow=2)
    bx = C.fr(f)["box"]
    if tr <= f <= tr + 19 and bx[2]:  # cyan outline of the counterweight's path, down
        kk = life(f, tr, tr + 19, 4, 5); d = ImageDraw.Draw(base); ln = 220 * eo3((f - tr) / 8)
        dashed(d, [(bx[0], bx[1] + 40), (bx[0], bx[1] + 40 + ln)], (80, 230, 255, int(230 * kk)), 4, 12, 8)
    u, pts = arc_progress(C, f)
    if u > 0:  # amber ribbon, persists; white flash at impact then fades over 1 s
        flash = im <= f < im + 3; a = 1.0 if f < im + 3 else clamp(1 - (f - im - 3) / 24)
        if f > im + 3 and f > im + 10: a = 0.85  # the last shot shows the whole arc again
        flight_line(base, C, f, 0, u, (255, 255, 255) if flash else (255, 170, 60), 4, 10, a)
        if rl <= f < rl + 14 and C.fr(f)["arc"][0][2] > NEAR:
            r = 10 + 30 * eo3((f - rl) / 10); p0 = C.fr(f)["arc"][0]
            ImageDraw.Draw(base).ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], outline=(255, 200, 120, int(255 * (1 - (f - rl) / 14))), width=3)
    if f >= im + 14:  # dashed ground distance line with end ticks, drawn in 0.6 s, then the carry typed on
        fr = C.fr(f); r0, tg = fr["root"], fr["target"]
        if r0[2] and tg[2]:
            uu = eo3((f - im - 16) / 12); d = ImageDraw.Draw(base); x1 = r0[0] + (tg[0] - r0[0]) * uu; y1 = r0[1] + (tg[1] - r0[1]) * uu
            dashed(d, [(r0[0], r0[1]), (x1, y1)], (255, 255, 255, 230), 3, 14, 9)
            for p in ((r0[0], r0[1]), (x1, y1)) if uu >= 1 else ((r0[0], r0[1]),): d.line([(p[0], p[1] - 14), (p[0], p[1] + 14)], fill=(255, 255, 255, 230), width=3)
            if uu >= 1:
                mx, my = (r0[0] + tg[0]) / 2, (r0[1] + tg[1]) / 2 - 40
                text(base, (mx, my), typewriter(f"{C.st['carry']:.0f} m (model estimate)", (f - im - 28) / 10), FONTS["avenir"](30, True), (255, 255, 255), 1.0, "mm", shadow=2)


def style_build(base, C, f):
    sl = C.m.get("stone_land", 192)  # RULES R6: nothing until f204, then one ink-on-parchment tag lower-left, wiped in
    pen_wipe(base, f, 204, 300, "Warwolf  ·  Stirling, 1304", (80, H - 70), FONTS["fell"](44))


def style_short(base, C, f):
    """Short S002 firing section (vertical): the Lodestone layer without the place card (the opening has it), plus
    labels timed 0.3-0.6 s after the voice names each part, the chronicle claim as a quote, and the historians' doubt."""
    C.m["no_place"] = True; fk = C.m.get("fly_king")
    if fk and f > fk + 8: return                   # the fly back to the king: clean picture, no graphics
    if fk and f > fk:                              # the arc stays through the pause, then fades as the camera leaves
        L = Image.new("RGBA", base.size, (0, 0, 0, 0)); style_lodestone(L, C, f)
        a_ = L.getchannel("A").point(lambda v, k=(fk + 8 - f) / 8: int(v * k)); L.putalpha(a_); base.alpha_composite(L); return
    style_lodestone(base, C, f)
    if fk and f > fk - 40: return
    fn = FONTS["oswald"](40); col = (240, 196, 92)
    for anchor, lab, f0, f1, side in (("box", "counterweight: around 15 tonnes", 88, 150, (1, 1)), ("pivot", "arm", 134, 186, (-1, -1)), ("tip", "sling", 172, 206, (1, -1))):
        leader(base, C, f, anchor, lab, (255, 246, 226), col, fn, f0, f1, side=side, dist=230)
    k = life(f, 240, 326, 8, 8)
    if k:
        text(base, (W // 2, 250), typewriter("\u201ca single stone", (f - 240) / 10), FONTS["fell"](64), (255, 255, 255), k, "mm", shadow=3)
        text(base, (W // 2, 330), typewriter("through two walls\u201d", (f - 250) / 10), FONTS["fell"](64), (255, 255, 255), k, "mm", shadow=3)
        text(base, (W // 2, 400), "chronicle claim", FONTS["avenir"](30), (230, 220, 200), k * 0.9, "mm", shadow=2)
    ev = C.ev                                                            # through two walls, named as it happens
    if "impact2" in ev:
        fnw = FONTS["oswald"](38)
        leader(base, C, f, "target", "wall 1", (255, 246, 226), col, fnw, ev["impact"] - 2, ev["impact2"] + 34, side=(1, 1), dist=170)
        leader(base, C, f, "target2", "wall 2", (255, 246, 226), col, fnw, ev["impact2"] - 2, ev["impact2"] + 34, side=(-1, -1), dist=170)
    k = life(f, 362, 420, 6, 8)
    if k: text(base, (W // 2, 300), typewriter("historians doubt it", (f - 362) / 10), FONTS["hand"](54), (255, 244, 220), k, "mm", shadow=3)


STYLES = dict(short=style_short, build=style_build, lodestone=style_lodestone, mustard=style_mustard, animagraffs=style_animagraffs, jaredowen=style_jaredowen,
              realengineering=style_realengineering, primalspace=style_primalspace, none=lambda b, C, f: None)


def run(frames_dir, clip, style, out_dir, size=(1280, 720)):
    meta = json.load(open(os.path.join(frames_dir, f"{clip}_meta.json"))); C = Ctx(meta); os.makedirs(out_dir, exist_ok=True)
    fs = sorted(glob.glob(os.path.join(frames_dir, f"{clip}_[0-9]*.png")))
    for p in fs:
        f = int(os.path.basename(p).split("_")[-1].split(".")[0])
        im0 = Image.open(p); assert abs(im0.size[0] / im0.size[1] - W / H) < 0.01, f"{p} is {im0.size}, output is {W}x{H}: refusing to stretch"
        base = im0.convert("RGBA").resize((W, H), Image.LANCZOS)
        STYLES[style](base, C, f)
        if style in ("realengineering", "primalspace") and C.ev: base = shake(base, f, C.ev["impact"])
        base.convert("RGB").resize(size, Image.LANCZOS).save(os.path.join(out_dir, f"{f:04d}.png"))
    json.dump(C.ui, open(os.path.join(out_dir, "ui.json"), "w"))


if __name__ == "__main__":
    run(*sys.argv[1:5])
