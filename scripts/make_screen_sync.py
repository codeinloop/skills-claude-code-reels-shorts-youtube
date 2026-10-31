#!/usr/bin/env python3
"""Screen recording -> media/tela_sync_30p.mov, re-timed to camera t=0, 30p CFR, 3840x2160,
menu bar cropped, stamped with the camera's start TC. Same frame numbers as the camera.

usage: make_screen_sync.py <job> [--offset S] [--dry-run] [--force]
       (reads transcript/screen_sync.json)
Negative offset (screen started after the camera): black is padded at the start instead of seeking.
--offset overrides the json (tests); --dry-run prints the ffmpeg command and exits (guards still run first).

Guards (exit 1, message to stderr, unless noted):
- Geometry follows the recording's aspect: 16:10 (Mac display) is scaled to 3840x2400 and the 120 px
  menu bar cropped; 16:9 (e.g. OBS on Windows) is scaled straight to 3840x2160; anything else is
  refused unless --force, which letterboxes it into 3840x2160.
- The camera clip must carry a start timecode (`stream_tags=timecode`); an empty tag means there is
  nothing to stamp the output with.
- The offset and the computed duration must make sense: `off >= scr_dur` (screen recording shorter than
  the offset into it) or a computed `dur <= 0` both mean there is no overlap to sync.
"""
import argparse, json, pathlib, subprocess, sys
import vetools

FF, FP = vetools.FFMPEG, vetools.FFPROBE
ROOT = pathlib.Path(__file__).resolve().parent.parent


def probe(path, entries):
    return subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", entries, "-of", "default=nw=1:nk=1", str(path)],
                          capture_output=True, text=True, check=True).stdout.split()


def duration(path):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job"); ap.add_argument("--offset", type=float); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="letterbox a recording that is neither 16:10 nor 16:9")
    a = ap.parse_args()
    jdir = ROOT / "projects" / a.job
    s = json.load(open(jdir / "transcript" / "screen_sync.json", encoding="utf-8"))
    cam, scr = jdir / s["camera"], jdir / s["screen"]
    off = s["screen_offset_s"] if a.offset is None else a.offset

    scr_w, scr_h = (int(x) for x in probe(scr, "stream=width,height"))
    if scr_w * 10 == scr_h * 16:        # 16:10 Mac display: scale to 3840x2400, crop the 120 px menu bar
        geo = "scale=3840:2400:flags=lanczos,crop=3840:2160:0:120"
    elif scr_w * 9 == scr_h * 16:       # 16:9 (e.g. OBS on Windows): straight fit, nothing to crop
        geo = "scale=3840:2160:flags=lanczos"
    elif a.force:                       # anything else: letterbox/pillarbox into 3840x2160
        geo = "scale=3840:2160:flags=lanczos:force_original_aspect_ratio=decrease,pad=3840:2160:(ow-iw)/2:(oh-ih)/2"
    else:
        print(f"screen is {scr_w}x{scr_h} (neither 16:10 nor 16:9): pass --force to letterbox it into 3840x2160",
              file=sys.stderr)
        sys.exit(1)

    tc_list = probe(cam, "stream_tags=timecode")
    tc = tc_list[0] if tc_list else ""
    if not tc:
        print(f"camera clip {cam} has no start timecode tag -- nothing to stamp the output with", file=sys.stderr)
        sys.exit(1)

    cam_dur, scr_dur = duration(cam), duration(scr)
    if off >= scr_dur:
        print(f"offset {off:.4f}s >= screen duration {scr_dur:.4f}s -- no overlap to sync", file=sys.stderr)
        sys.exit(1)
    dur = min(cam_dur, scr_dur - off)
    if dur <= 0:
        print(f"computed duration {dur:.4f}s <= 0 -- no overlap to sync", file=sys.stderr)
        sys.exit(1)
    vf = f"fps=30,{geo},setsar=1,format=yuv420p"
    pre = ["-ss", f"{off:.4f}"] if off >= 0 else []
    if off < 0:
        vf = f"tpad=start_duration={-off:.4f}:color=black," + vf
    out = jdir / "media" / "tela_sync_30p.mov"
    cmd = [FF, "-nostdin", "-hide_banner", "-loglevel", "error", "-stats", "-y", *pre, "-i", str(scr), "-t", f"{dur:.4f}",
           "-vf", vf, "-an", "-r", "30", *vetools.h264_args("24M"),
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-timecode", tc, "-movflags", "+faststart", str(out)]
    print(" ".join(cmd))
    if a.dry_run:
        return
    subprocess.run(cmd, check=True)
    n = probe(out, "stream=nb_frames")
    print(out, "frames", n, "expected ~", round(dur * 30))


if __name__ == "__main__":
    main()
