#!/usr/bin/env bash
# render_pip.sh <camera.mov> <screen_sync_30p.mov> <lut.cube> <out.mov> <CX> <CY> <SQ> [seek_s duration_s]
# Screen filled to 3840x2160 + camera (same LUT as the 709 bake) in a white-ringed circle, bottom-right.
# Same TC and frame numbers as the camera -> drops on V2 and every cut stays trimmable.
# Encoder/decoder per machine (_env.sh): VideoToolbox on a Mac, NVENC (software decode) with an NVIDIA GPU, x264 otherwise.
set -e
. "$(dirname "${BASH_SOURCE[0]}")/../common/_env.sh"
CAM=$1; SCR=$2; LUT=$3; OUT=$4; CX=$5; CY=$6; SQ=$7; SS=${8:-0}
TC=$("$FP" -v error -select_streams v:0 -show_entries stream_tags=timecode -of default=nw=1:nk=1 "$CAM")
T=${9:-$("$FP" -v error -show_entries format=duration -of csv=p=0 "$SCR")}
D=600; B=12; M=90; R=$(( (D+2*B)/2 )); X=$(( 3840 - M - D - 2*B )); Y=$(( 2160 - M - D - 2*B ))
"$FF" -nostdin -hide_banner -loglevel error -stats -y -ss "$SS" -i "$SCR" ${HWDEC[@]+"${HWDEC[@]}"} -ss "$SS" -i "$CAM" \
  -filter_complex "
    [0:v]setsar=1[bg];
    [1:v]crop=${SQ}:${SQ}:$((CX-SQ/2)):$((CY-SQ/2)),scale=${D}:${D}:flags=lanczos:in_color_matrix=bt2020:in_range=tv:out_range=pc,format=gbrpf32le,lut3d=file='$(ve_fpath "$LUT")':interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[cam];
    color=white:s=$((D+2*B))x$((D+2*B)):r=30,format=yuva420p,geq=lum='lum(X,Y)':cb=128:cr=128:a='clip(255*($R-0.5-hypot(X-$R+0.5,Y-$R+0.5)),0,255)'[ring];
    color=black:s=${D}x${D}:r=30,format=gray,geq=lum='clip(255*($D/2-0.5-hypot(X-$D/2+0.5,Y-$D/2+0.5)),0,255)'[mask];
    [cam][mask]alphamerge[camc];[ring][camc]overlay=${B}:${B}:shortest=1[pip];
    [bg][pip]overlay=${X}:${Y}:shortest=1,format=yuv420p[v]" \
  -map "[v]" -an -t "$T" -r 30 "${ENC_H264[@]}" -b:v 24M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -timecode "$TC" -movflags +faststart "$OUT"
echo "$OUT frames: $("$FP" -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$OUT")"
