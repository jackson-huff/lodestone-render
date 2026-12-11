"""Gate: find single frames that are much blurrier than their neighbours (a camera flip inside the shutter) in a
rendered frame folder. Usage: blur_scan.py <dir> [prefix]. Exits 1 and names the frames if any spike is found."""
import sys, glob, os
from PIL import Image, ImageFilter, ImageStat
fs = sorted(glob.glob(os.path.join(sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "") + "*[0-9][0-9][0-9][0-9].png")))
e = [ImageStat.Stat(Image.open(f).convert("L").resize((270, 480)).filter(ImageFilter.FIND_EDGES)).mean[0] for f in fs]
bad = [os.path.basename(fs[i]) for i in range(1, len(e) - 1) if e[i] < 0.65 * min(e[i - 1], e[i + 1])]
print("BLUR SCAN", len(fs), "frames, spikes:", bad or "none")
sys.exit(1 if bad else 0)
