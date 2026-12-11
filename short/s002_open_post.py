"""S002 opening overlays (vertical 1080x1920): typed serif labels in the sky, each 0.3-1.0 s after the voice says it.
  python short/s002_open_post.py <render_dir> <out_dir>"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "clips"))
from post import FONTS
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
FPS = 24; W, H = 1080, 1920
# (text, start s, end s, y, size, font)
SETS = {
 "open": [("July 1304", 0.55, 3.5, 300, 92, "fell"), 
          ("four months", 6.95, 10.1, 280, 64, "hand"), ("30 defenders", 8.45, 10.1, 360, 64, "hand"),   # "Stirling Castle" is 3D in the scene now
          ("Edward I", 10.35, 12.5, 300, 92, "fell")],
 "build": [("54 men", 3.4, 6.2, 260, 84, "hand"), ("30 wagons", 6.95, 8.8, 260, 84, "hand"),
           ("THE WARWOLF", 9.0, 10.0, 300, 110, "fell")],
}
LABELS = SETS[sys.argv[3] if len(sys.argv) > 3 else "open"]
def typed(s, u): n = max(0, min(len(s), int(len(s) * u + 0.999))); return s[:n]
frames = sorted(x for x in os.listdir(src) if x.endswith(".png") and x[-8:-4].isdigit())
for name in frames:
    f = int(name[-8:-4]); t = (f - 1) / FPS
    im = Image.open(os.path.join(src, name)); assert abs(im.size[0] / im.size[1] - W / H) < 0.01, f"{name} is {im.size}: refusing to stretch to {W}x{H}"
    im = im.convert("RGB").resize((W, H), Image.LANCZOS)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); tx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds, dt = ImageDraw.Draw(sh), ImageDraw.Draw(tx)
    for s, t0, t1, y, size, fk in LABELS:
        if not (t0 <= t < t1): continue
        u = (t - t0) / 0.45; a = min(1.0, (t1 - t) / 0.25)
        fn = FONTS[fk](size); txt = typed(s, u)
        if not txt: continue
        full = dt.textbbox((0, 0), s, font=fn); x = (W - (full[2] - full[0])) // 2
        ds.text((x + 3, y + 4), txt, font=fn, fill=(0, 0, 0, int(200 * a)))
        dt.text((x, y), txt, font=fn, fill=(255, 246, 228, int(255 * a)))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    im = Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), sh), tx).convert("RGB")
    im.save(os.path.join(out, "%04d.png" % f))
print("POSTDONE", len(frames))
