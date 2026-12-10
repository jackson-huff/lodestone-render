#!/bin/zsh
# make.sh <CLIP> <style> [res%=50] [samples=16]  -> renders, overlays, sound, mp4 in $OUT (default scratch clips dir)
set -e
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."
CLIP=$1; STYLE=$2; RES=${3:-50}; SMP=${4:-16}
OUT=${OUT:-/private/tmp/claude-501/s/040458446092/scratchpad/clips}; mkdir -p "$OUT/$CLIP"
PY="/Users/jacksonbeach/Downloads/AI Stuff/AI Films/Autonomous Channel/.tools/pyenv/bin/python"
NP=/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13
LODESTONE_ENGINE=EEVEE LODESTONE_SAMPLES=$SMP /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
  -P clips/clips.py -- "$PWD/assets" "$OUT/$CLIP" $CLIP $RES 1 240 2>&1 | grep -E "Error|Traceback|line [0-9]+,|AIM|IMPACT|PLACED|EVENTS|Assert" | grep -v "Not freed" || true
ls "$OUT/$CLIP/${CLIP}_0240.png" >/dev/null
"$PY" clips/post.py "$OUT/$CLIP" $CLIP $STYLE "$OUT/$CLIP/post"
$NP clips/sfx.py "$OUT/$CLIP/${CLIP}_meta.json" "$OUT/$CLIP/post/ui.json" $STYLE "$OUT/$CLIP/sound.wav"
ffmpeg -loglevel error -y -framerate 24 -start_number 1 -i "$OUT/$CLIP/post/%04d.png" -i "$OUT/$CLIP/sound.wav" \
  -c:v libx264 -crf 22 -preset medium -pix_fmt yuv420p -c:a aac -b:a 160k -shortest "$OUT/${CLIP}.mp4"
echo "MADE $OUT/${CLIP}.mp4"
