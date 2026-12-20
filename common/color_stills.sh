#!/usr/bin/env bash
# color_stills.sh <job> <camera.mov> <t1> <t2> <t3>  -> luts/<job>_cand_{A,B,C}.cube + graphics/color_stills.png
set -e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; . "$HERE/_env.sh"
ROOT="$(dirname "$HERE")"; JOB=$1; CAM=$2; shift 2
PY=$(ve_python ocio-venv)
G=$ROOT/projects/$JOB/graphics; L=$ROOT/luts; mkdir -p "$G"
(cd "$ROOT" && "$PY" -m common.make_applelog2_lut "$L/${JOB}_cand_A.cube" --exposure 0.50 --wb 0.998 1.0 1.245)
(cd "$ROOT" && "$PY" -m common.make_applelog2_lut "$L/${JOB}_cand_B.cube" --exposure 0.25 --wb 0.998 1.0 1.245)
(cd "$ROOT" && "$PY" -m common.make_applelog2_lut "$L/${JOB}_cand_C.cube" --exposure 0.50 --wb 1.0 1.0 1.18)
rows=()
for T in "$@"; do
  cols=()
  for V in A B C; do
    "$FF" -nostdin -v error -y -ss "$T" -i "$CAM" -frames:v 1 -vf "scale=in_color_matrix=bt2020:in_range=tv:out_range=pc,format=gbrp16le,lut3d=file='$(ve_fpath "$L/${JOB}_cand_$V.cube")':interp=tetrahedral,scale=640:360:out_color_matrix=bt709:out_range=tv" "$G/_s_${T}_$V.png"
    cols+=("$G/_s_${T}_$V.png")
  done
  "$FF" -nostdin -v error -y -i "${cols[0]}" -i "${cols[1]}" -i "${cols[2]}" -filter_complex hstack=3 "$G/_row_$T.png"; rows+=("$G/_row_$T.png")
done
"$FF" -nostdin -v error -y -i "${rows[0]}" -i "${rows[1]}" -i "${rows[2]}" -filter_complex vstack=3 "$G/color_stills.png"
rm -f "$G"/_s_*.png "$G"/_row_*.png; echo "$G/color_stills.png"
