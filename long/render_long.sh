#!/bin/bash
# Render the long video's 3D shots on the Mac mini (EEVEE).  usage: render_long.sh <out_dir> <res_pct> <samples> [shots...]
# LODESTONE_DRYRUN=1 builds each scene without rendering (a fast error check). PREVIEW=1 renders one middle frame per shot.
cd "$(dirname "$0")/.."
OUT="$1"; RES="$2"; SAMP="$3"; shift 3; mkdir -p "$OUT"
BL=/Applications/Blender.app/Contents/MacOS/Blender
SHOTS="${*:-$(python3 long/edl_long.py | awk '$2=="3d"{print $1}')}"
for s in $SHOTS; do
  n=$(python3 long/edl_long.py | awk -v s=$s '$1==s{print $4+0}')
  f0=1; f1=$n; STEP="${DRAFTSTEP:-}"; if [ "$PREVIEW" = "1" ]; then STEP=$(( (n-1)/2 )); f1=$(( 1 + 2*STEP )); fi
  t0=$(date +%s)
  LODESTONE_STEP=$STEP LODESTONE_ENGINE=EEVEE LODESTONE_SAMPLES=$SAMP $BL -b --factory-startup -P long/warwolf_long.py -- "$PWD/assets" "$OUT" $s $RES $f0 $f1 2>&1 | grep -E "Error|Traceback|line [0-9]+,|DRYRUN_OK|word not found" | grep -v "Not freed" | head -6 | sed "s/^/$s: /"
  echo "$s ${n}f $(( $(date +%s) - t0 ))s"
done
echo ALLDONE
