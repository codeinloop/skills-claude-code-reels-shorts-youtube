#!/usr/bin/env bash
# Intake: copy a raw clip into a job folder. Never moves or modifies the original.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
[ $# -eq 2 ] || { echo "usage: new_job.sh <raw-file> <kebab-case-job-name>"; exit 1; }
SRC="$1"; JOB="$2"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIR="$ROOT/projects/$JOB"
[ -f "$SRC" ] || { echo "no such file: $SRC"; exit 1; }
mkdir -p "$DIR"/{raw,transcript,graphics,outputs}
DEST="$DIR/raw/$(basename "$SRC")"
if [ -e "$DEST" ]; then echo "already in place: $DEST"; else cp -p "$SRC" "$DEST"; echo "copied -> $DEST"; fi
echo "--- ffprobe ---"
"$FP" -v error -select_streams v:0 \
  -show_entries stream=r_frame_rate,avg_frame_rate,width,height,nb_frames \
  -show_entries format=duration -of default=noprint_wrappers=1 "$DEST"
