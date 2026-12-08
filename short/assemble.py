#!/usr/bin/env python3
"""Assemble the S001 Warwolf Short from rendered PNG sequences (DRAFT v1). Runs in GitHub Actions.
   python3 short/assemble.py <frames_dir> <episode_dir> <out.mp4>
episode_dir holds voice/narration.wav and voice/words.json (word timings from Fish ASR)."""
import json, subprocess, sys, os
from pathlib import Path

FR, EP, OUT = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
FPS = 24; W, H = 1080, 1920; WORK = Path("work"); WORK.mkdir(exist_ok=True)
# edit list: (shot, first, last). sh4 is ink -> clay with a wipe ("the drawing becomes the machine").
EDL = [("sh1", 100, 258), ("sh2", 1, 161), ("sh3", 1, 118), ("sh4", 0, 0), ("sh4x", 1, 79),
       ("sh5", 1, 326), ("sh6", 1, 125), ("sh7", 1, 82), ("sh8", 40, 99)]
KEY = {"warwolf", "1304", "30", "49", "two", "watch", "counterweight", "sling", "arm"}

def ff(*a): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)
ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", FPS]
SCALE = f"scale={W}:{H}:flags=lanczos"

def seq(shot, f0, f1, out):
    ff("-framerate", FPS, "-start_number", f0, "-i", FR / f"{shot}_%04d.png", "-frames:v", f1 - f0 + 1,
       "-vf", SCALE, *ENC, out)

segs = []
for shot, f0, f1 in EDL:
    o = WORK / f"{shot}.mp4"
    if shot == "sh4":
        seq("sh4ink", 1, 100, WORK / "ink.mp4"); seq("sh4clay", 76, 156, WORK / "clay.mp4")
        ff("-i", WORK / "ink.mp4", "-i", WORK / "clay.mp4", "-filter_complex",
           f"[0][1]xfade=transition=wipeup:duration={25/FPS:.4f}:offset={75/FPS:.4f}", *ENC, o)
    else:
        seq(shot, f0, f1, o)
    segs.append(o)
(WORK / "list.txt").write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
ff("-f", "concat", "-safe", "0", "-i", WORK / "list.txt", "-c", "copy", WORK / "picture.mp4")

# ---- captions: 1-3 words, break on pauses; key words in brass
words = json.loads((EP / "voice" / "words.json").read_text())
for i in range(len(words) - 1):  # ASR splits the name
    if words[i]["text"] == "War" and words[i + 1]["text"].startswith("Wolf"):
        words[i]["text"] = "Warwolf"; words[i]["end"] = words[i + 1]["end"]; words[i + 1]["text"] = ""
words = [w for w in words if w["text"]]
groups, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    gap = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 9
    if len(cur) == 3 or gap > 0.22 or w["text"][-1:] in ".,?!":
        groups.append(cur); cur = []
if cur: groups.append(cur)

def t(s): return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"
def word(w):
    txt = w["text"].upper().strip(".,")
    return "{\\c&H3A8CC8&}" + txt + "{\\c&HFFFFFF&}" if txt.lower() in KEY else txt
ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
       "[V4+ Styles]",
       "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
       "Style: Cap,DejaVu Sans,82,&H00FFFFFF,&H00FFFFFF,&H00101418,&H64000000,1,0,0,0,100,100,1,0,1,7,3,2,60,60,560,1",
       "Style: Card,DejaVu Serif,56,&H00E6F2F5,&H00FFFFFF,&H00101418,&H64000000,1,0,0,0,100,100,4,0,1,4,2,8,60,60,260,1",
       "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
for g in groups:
    end = max(g[-1]["end"] + 0.08, g[0]["start"] + 0.35)
    ass.append(f"Dialogue: 0,{t(g[0]['start'])},{t(end)},Cap,,0,0,0,,{{\\fad(40,0)}}" + " ".join(word(w) for w in g))
ass.append(f"Dialogue: 1,{t(6.7)},{t(12.9)},Card,,0,0,0,,{{\\fad(300,300)}}STIRLING CASTLE\\N{{\\fs40}}JULY 1304")
(WORK / "caps.ass").write_text("\n".join(ass) + "\n")

# ---- sound: narration + a quiet low drone bed + whoosh at the release + two impacts
dur = sum((f1 - f0 + 1) if s != "sh4" else 156 for s, f0, f1 in EDL) / FPS
sh6_start = sum((f1 - f0 + 1) if s != "sh4" else 156 for s, f0, f1 in EDL[:6]) / FPS
hits = [sh6_start + 30 / FPS, sh6_start + 58 / FPS]; whoosh = 28 / FPS
bed = "aevalsrc='0.20*sin(2*PI*55*t)+0.12*sin(2*PI*82.41*t)+0.07*sin(2*PI*110*t)+0.04*sin(2*PI*164.8*t)':s=44100:d=%.2f" % dur
fc = (f"[2:a]lowpass=f=400,tremolo=f=0.15:d=0.4,volume=0.16,afade=t=in:d=1.5,afade=t=out:st={dur-2:.2f}:d=2[bed];"
      f"[3:a]lowpass=f=160,volume=2.2,afade=t=out:st=0:d=0.9,asplit=2[i1][i2];"
      f"[i1]adelay={int(hits[0]*1000)}|{int(hits[0]*1000)}[h1];[i2]adelay={int(hits[1]*1000)}|{int(hits[1]*1000)}[h2];"
      f"[4:a]bandpass=f=900:w=700,volume=0.6,afade=t=in:d=0.15,afade=t=out:st=0.2:d=0.4,adelay={int(whoosh*1000)}|{int(whoosh*1000)}[wh];"
      f"[1:a]volume=1.0[vo];[vo][bed][h1][h2][wh]amix=inputs=5:normalize=0,alimiter=limit=0.89,loudnorm=I=-14:TP=-1.5:LRA=9[a]")
ff("-i", WORK / "picture.mp4", "-i", EP / "voice" / "narration.wav", "-f", "lavfi", "-i", bed,
   "-f", "lavfi", "-i", "anoisesrc=c=brown:d=1:a=0.9", "-f", "lavfi", "-i", "anoisesrc=c=pink:d=0.6:a=0.8",
   "-filter_complex", fc
   + f";[0:v]ass={WORK / 'caps.ass'}[v]",
   "-map", "[v]", "-map", "[a]", *ENC, "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", OUT)
print("wrote", OUT, f"{dur:.2f}s")
