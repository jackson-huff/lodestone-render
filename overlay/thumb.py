"""Thumbnail composer (DRAFT): a rendered plate + up to three words + the channel's ink marks.
  python overlay/thumb.py <plate.png> <anchors.json|-> <out_dir> "LINE1|LINE2|STYLE" ...
STYLE: block (white + brass lines), stamp (white line + red seal stamp), seal (one big stamp).
Also writes feed.jpg: every option at phone home-feed size (360 px) and sidebar size (168 px), the size people judge it at."""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ink as I
W, H = 1280, 720

def grade(im):
    im = ImageEnhance.Contrast(im).enhance(1.12); im = ImageEnhance.Color(im).enhance(1.18)
    v = Image.new("L", (W, H), 0); ImageDraw.Draw(v).ellipse((-W * 0.25, -H * 0.3, W * 1.25, H * 1.3), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(160)); dark = ImageEnhance.Brightness(im).enhance(0.55)
    return Image.composite(im, dark, v)

def fit(text, fnt, maxw, size):
    while size > 30 and ImageDraw.Draw(Image.new("L", (1, 1))).textlength(text, font=fnt(size)) > maxw: size -= 4
    return size

def outlined(base, xy, text, size, fill, stroke=(20, 14, 10), sw=None, anchor="la", fnt=I.CAP):
    f = fnt(size); sw = sw or max(6, size // 11); sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + 6, xy[1] + 8), text, font=f, fill=(0, 0, 0, 150), anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, 150))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(base).text(xy, text, font=f, fill=fill + (255,), anchor=anchor, stroke_width=sw, stroke_fill=stroke + (255,))
    return ImageDraw.Draw(base).textbbox(xy, text, font=f, anchor=anchor, stroke_width=sw)

def stamp(base, cxy, text, size, rot=-8, seed=3, left=None):
    """A red ink stamp with a double border and worn edges (the channel's seal colour)."""
    f = I.CAP(size); d0 = ImageDraw.Draw(Image.new("L", (1, 1))); tw = d0.textlength(text, font=f)
    pw, ph = int(tw + size * 0.9), int(size * 1.55); im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = I.SEAL + (255,); b = max(6, size // 12)
    d.rounded_rectangle((b, b, pw - b, ph - b), radius=size // 6, outline=c, width=b)
    d.rounded_rectangle((b * 2.6, b * 2.6, pw - b * 2.6, ph - b * 2.6), radius=size // 8, outline=c, width=max(3, b // 2))
    d.text((pw / 2, ph / 2 + size * 0.04), text, font=f, fill=c, anchor="mm")
    import random; r = random.Random(seed); wear = Image.new("L", im.size, 255); dw = ImageDraw.Draw(wear)
    for _ in range(int(pw * ph / 900)):  # worn ink: small gaps in the stamp
        x, y = r.uniform(0, pw), r.uniform(0, ph); s = r.uniform(1, 4); dw.ellipse((x - s, y - s, x + s, y + s), fill=r.choice((0, 90, 160)))
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), wear))
    back = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(back).rounded_rectangle((b, b, pw - b, ph - b), radius=size // 6, fill=I.WHITE + (215,))
    back.alpha_composite(im); im = back.rotate(rot, expand=True, resample=Image.BICUBIC)
    if left is not None: cxy = (left + im.width / 2, cxy[1])
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 120), (int(cxy[0] - im.width / 2 + 8), int(cxy[1] - im.height / 2 + 10)), im)
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    base.alpha_composite(im, (int(cxy[0] - im.width / 2), int(cxy[1] - im.height / 2)))

def ink_marks(base, A, sx):
    """Teal throw arc from the arm tip to the castle + a small ink-drawn white flag on the keep."""
    if not A: return
    tip, castle = A.get("arm_tip"), A.get("castle")
    if tip and castle and abs(tip[0] - castle[0]) * sx > 220:  # an arc only reads when the throw crosses the frame
        (x0, y0), (x1, y1) = (tip[0] * sx, tip[1] * sx), (castle[0] * sx, castle[1] * sx - 40)
        peak = min(y0, y1) - 150; pts = []
        for i in range(31):
            u = i / 30; pts.append((x0 + (x1 - x0) * u, (1 - u) ** 2 * y0 + 2 * (1 - u) * u * peak + u * u * y1))
        I.arc_trail(base, 0, pts, I.TEAL, 8)
    if castle:
        x, y = castle[0] * sx + 22, castle[1] * sx - 72; d = ImageDraw.Draw(base)
        d.line((x, y + 70, x, y - 6), fill=I.INK + (255,), width=6)
        flag = [(x, y), (x + 54, y + 6), (x + 46, y + 20), (x + 58, y + 34), (x, y + 32)]
        d.polygon(flag, fill=I.WHITE + (255,), outline=I.INK + (255,), width=4)

def compose(plate, A, sx, line1, line2, style):
    base = grade(plate.copy()).convert("RGBA"); ink_marks(base, A, sx)
    if style == "block":
        s1 = fit(line1, I.CAP, 700, 150); bb = outlined(base, (56, 30), line1, s1, I.WHITE)
        if line2: outlined(base, (56, bb[3] + 2), line2, fit(line2, I.CAP, 700, 150), I.BRASS)
    elif style == "stamp":
        bb = outlined(base, (56, 30), line1, fit(line1, I.CAP, 680, 140), I.WHITE) if line1 else (0, 0, 0, 40)
        ss = min(130, fit(line2, I.CAP, 420, 170)); stamp(base, (0, bb[3] + 30 + ss * 0.8), line2, ss, left=40)
    elif style == "seal":
        stamp(base, (400, 200), line2 or line1, 150, -6)
    return base.convert("RGB")

if __name__ == "__main__":
    plate = Image.open(sys.argv[1]).convert("RGB"); sx = W / 1920; plate = plate.resize((W, H), Image.LANCZOS)
    A = {}
    if sys.argv[2] != "-":
        raw = json.load(open(sys.argv[2])); fr = raw[sorted(raw, key=int)[0]]
        A = {k: v for k, v in fr.items() if v and (len(v) < 3 or v[2])}
    out = sys.argv[3]; os.makedirs(out, exist_ok=True); outs = []
    for i, spec in enumerate(sys.argv[4:], 1):
        l1, l2, st = (spec.split("|") + ["", "block"])[:3]
        im = compose(plate, A, sx, l1, l2, st); p = os.path.join(out, f"thumb_{i}.jpg"); im.save(p, quality=92); outs.append((im, spec))
    cols = 2; rows = math.ceil(len(outs) / cols); cw = 360 + 168 + 30
    sheet = Image.new("RGB", (cols * cw + 20, rows * 240 + 20), (15, 15, 15)); d = ImageDraw.Draw(sheet)
    for k, (im, spec) in enumerate(outs):
        x, y = 20 + (k % cols) * cw, 20 + (k // cols) * 240
        sheet.paste(im.resize((360, 202), Image.LANCZOS), (x, y)); sheet.paste(im.resize((168, 94), Image.LANCZOS), (x + 370, y))
        d.text((x, y + 206), f"{k + 1}. " + spec.split("|")[0] + " " + spec.split("|")[1], fill=(200, 200, 200))
    sheet.save(os.path.join(out, "feed.jpg"), quality=90); print("wrote", len(outs), "thumbnails ->", out)
