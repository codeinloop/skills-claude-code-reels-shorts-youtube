#!/usr/bin/env bash
# bake_grade.sh <camera.mov> <lut.cube> <out.mov> [seek_s duration_s]   (bash common/bake_grade.sh …)
# Apple Log 2 camera -> Rec.709 file: same TC, same frame count, audio copied. No LUT needed downstream.
# Encoder per machine (_env.sh): hevc_videotoolbox on a Mac, hevc_nvenc with an NVIDIA GPU, libx265 otherwise.
set -e
. "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
CAM=$1; LUT=$2; OUT=$3; SS=${4:-0}
TC=$("$FP" -v error -select_streams v:0 -show_entries stream_tags=timecode -of default=nw=1:nk=1 "$CAM")
# sem timecode (celular, OBS): segue sem; com timecode, o arquivo graduado carrega o mesmo TC (mesmos números de quadro)
TCARG=(); [ -n "$TC" ] && TCARG=(-timecode "$TC")
T=${5:-$("$FP" -v error -show_entries format=duration -of csv=p=0 "$CAM")}
# hevc_metadata bsf below: hevc_videotoolbox silently drops primaries/transfer VUI tags
# when the Apple Log 2 source itself is untagged, so force them into the bitstream here.
"$FF" -nostdin -hide_banner -loglevel error -stats -y -ss "$SS" -i "$CAM" -t "$T" -map 0:v:0 -map 0:a:0 \
  -vf "scale=in_color_matrix=bt2020:in_range=tv:out_range=pc,format=gbrp16le,lut3d=file='$(ve_fpath "$LUT")':interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,format=$PIX10" \
  "${ENC_HEVC10[@]}" -b:v 60M -tag:v hvc1 \
  -bsf:v hevc_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a copy "${TCARG[@]}" -movflags +faststart "$OUT"
echo "$OUT frames: $("$FP" -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$OUT")"
