#!/bin/bash
# Render every 3D shot of the Warwolf Short v2 on the Mac mini (EEVEE).  usage: render2.sh <out_dir> <res_pct> <samples> [shots...]
cd "$(dirname "$0")/.."
OUT="$1"; RES="$2"; SAMP="$3"; shift 3; mkdir -p "$OUT"
BL=/Applications/Blender.app/Contents/MacOS/Blender
SHOTS="${*:-$(python3 short/edl2.py | awk '$2=="3d"{print $1}')}"
for s in $SHOTS; do
  n=$(python3 short/edl2.py | awk -v s=$s '$1==s{print $4+0}')
  t0=$(date +%s)
  LODESTONE_ENGINE=EEVEE LODESTONE_SAMPLES=$SAMP $BL -b --factory-startup -P short/warwolf2.py -- "$PWD/assets" "$OUT" $s $RES 1 $n 2>&1 | grep -E "Error|Traceback|line [0-9]+," | grep -v "Not freed" | head -5 | sed "s/^/$s: /"
  if [ "$s" = "s10" ]; then
    S10_INK=1 LODESTONE_ENGINE=EEVEE LODESTONE_SAMPLES=$SAMP $BL -b --factory-startup -P short/warwolf2.py -- "$PWD/assets" "$OUT" $s $RES 1 $n 2>&1 | grep -E "Error|Traceback|line [0-9]+," | grep -v "Not freed" | head -5 | sed "s/^/s10ink: /"
  fi
  echo "$s ${n}f $(( $(date +%s) - t0 ))s"
done
echo ALLDONE
