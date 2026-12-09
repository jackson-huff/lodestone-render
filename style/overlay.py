#!/usr/bin/env python3
"""Text overlays for style frames (DRAFT): thumbnail words and a Short caption mock.
   python3 overlay.py thumb <in.png> <out.jpg> "WORD WORD" ["HIGHLIGHT"]
   python3 overlay.py caption <in.png> <out.jpg> "two or three words" ["HIGHLIGHT"]"""
import sys
from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
WHITE, BRASS, INK = (250, 246, 236), (200, 140, 58), (16, 20, 24)

def draw_words(im, words, hi, size, xy, align="left"):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, size); x, y = xy
    widths = [d.textlength(w + " ", font=f) for w in words]
    if align == "center": x = (im.width - sum(widths)) / 2
    for w, wd in zip(words, widths):
        d.text((x, y), w, font=f, fill=BRASS if w.strip(".,!?") in hi else WHITE,
               stroke_width=max(4, size // 14), stroke_fill=INK)
        x += wd

mode, src, out, text = sys.argv[1:5]; hi = set(sys.argv[5].split()) if len(sys.argv) > 5 else set()
im = Image.open(src).convert("RGB")
if mode == "thumb":
    im = im.resize((1280, 720), Image.LANCZOS)
    lines = text.split("|")  # "|" breaks lines; 2-3 words in total is the rule
    for i, ln in enumerate(lines): draw_words(im, ln.split(), hi, 112, (60, 50 + i * 125))
else:
    draw_words(im, text.upper().split(), {h.upper() for h in hi}, int(im.width * 0.075), (0, int(im.height * 0.66)), "center")
im.save(out, quality=92)
