# Sourced by the .sh scripts: per-machine tool locations (Mac/Homebrew or Windows/Git Bash).
# Same overrides as vetools.py: VE_FFMPEG, VE_FFPROBE, VE_HWENC=videotoolbox|nvenc|sw
_ve_tool() { if [ -n "${!2:-}" ]; then echo "${!2}"; elif [ -x "/opt/homebrew/bin/$1" ]; then echo "/opt/homebrew/bin/$1"; else command -v "$1" || echo "$1"; fi; }
FF=$(_ve_tool ffmpeg VE_FFMPEG); FP=$(_ve_tool ffprobe VE_FFPROBE)
# ~/.cache/video-editor/<venv>/bin/python or Scripts/python.exe
ve_python() { local b="$HOME/.cache/video-editor/$1"; if [ -x "$b/Scripts/python.exe" ]; then echo "$b/Scripts/python.exe"; else echo "$b/bin/python"; fi; }
ve_hwenc() {
  if [ -n "${VE_HWENC:-}" ]; then echo "$VE_HWENC"
  elif [ "$(uname -s)" = Darwin ]; then echo videotoolbox
  elif "$FF" -hide_banner -encoders 2>/dev/null | grep -q hevc_nvenc; then echo nvenc
  else echo sw; fi
}
HWENC=$(ve_hwenc)
# h264_metadata bsf: nvenc (like hevc_videotoolbox) leaves the bt709 VUI tags out of the bitstream; force them.
H264_TAGS=(-bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1)
case $HWENC in
  videotoolbox) ENC_H264=(-c:v h264_videotoolbox -profile:v high "${H264_TAGS[@]}"); ENC_HEVC10=(-c:v hevc_videotoolbox -profile:v main10); PIX10=p010le; HWDEC=(-hwaccel videotoolbox);;
  nvenc)        ENC_H264=(-c:v h264_nvenc -profile:v high -preset p5 "${H264_TAGS[@]}"); ENC_HEVC10=(-c:v hevc_nvenc -profile:v main10 -preset p5); PIX10=p010le; HWDEC=();;
  *)            ENC_H264=(-c:v libx264 -preset medium "${H264_TAGS[@]}"); ENC_HEVC10=(-c:v libx265 -preset medium); PIX10=yuv420p10le; HWDEC=();;
esac
# A path inside a filter option (lut3d=file='...'): Windows form with the drive colon escaped.
ve_fpath() { local p="$1"; if command -v cygpath >/dev/null 2>&1; then p=$(cygpath -m "$p"); fi; printf '%s' "${p//:/\\:}"; }
