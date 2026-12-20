#!/usr/bin/env python3
"""cuts.json -> .otio (V1 camera, V2 screen/PIP on screen_v2 cuts, A1 camera audio, intro/outro on V1+A1).

Optional path: the main long-form flow renders without an editor (python -m long.assemble). Use this to finish
the cut in an editor that imports OTIO (DaVinci Resolve: File > Import > Timeline). `python -m long.assemble <job> otio`
writes <job>/long/build/cuts.json from long/cut.json and prints the full command line.

usage: build_otio.py <job> --camera media/CAM_709.mov --screen media/screen_pip.mov
         --out timeline/NAME.otio --name "Título" [--cuts transcript/cuts.json]
         [--intro /path/intro.mp4 --intro-after-block N] [--outro /path/outro.mp4]

The timeline is a file, imported into the video editor (its OTIO import).
Shape = what editors export: Clip.2 + media_references, absolute target_url, source ranges in
TIMECODE-ABSOLUTE frames (camera TC0 = its start timecode). Intro/outro get their own TC0 via
`probe_tc_frames`, same as the camera/screen — it happens to come back 0 for these files today
(they carry no start timecode), but the source_range/available_range math is TC-aware either way,
so this keeps working if a future intro/outro file does carry one.
Media are hard-linked into the OTIO's folder so the editor relinks from one place.
"""
import argparse, json, math, os, pathlib, subprocess
from common import vetools

FP = vetools.FFPROBE
ROOT = vetools.ROOT
FPS, START = 30, 3600 * 30


def probe_frames(p):
    return int(subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                               "stream=nb_read_packets", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.split()[0])


def probe_tc_frames(p):
    tc = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream_tags=timecode",
                         "-of", "default=nw=1:nk=1", str(p)], capture_output=True, text=True).stdout.strip()
    if not tc:
        return 0
    h, m, s, f = (int(x) for x in tc.replace(";", ":").split(":"))
    return ((h * 60 + m) * 60 + s) * FPS + f


rt = lambda v: {"OTIO_SCHEMA": "RationalTime.1", "rate": FPS, "value": v}
tr = lambda s, d: {"OTIO_SCHEMA": "TimeRange.1", "duration": rt(d), "start_time": rt(s)}


def media_url(p):
    """Absolute media location: a plain POSIX path on macOS/Linux, a
    file:///C:/... URL on Windows (OTIO's own convention there; otio_check/timeline_words read both)."""
    p = pathlib.Path(p).resolve()
    return p.as_uri() if os.name == "nt" else str(p)


def clip(path, tc0, src_in, dur, avail):
    name = pathlib.Path(path).name
    return {"OTIO_SCHEMA": "Clip.2", "metadata": {}, "name": name, "source_range": tr(tc0 + src_in, dur),
            "effects": [], "markers": [], "enabled": True, "active_media_reference_key": "DEFAULT_MEDIA",
            "media_references": {"DEFAULT_MEDIA": {"OTIO_SCHEMA": "ExternalReference.1", "metadata": {}, "name": name,
                                                   "target_url": media_url(path), "available_range": tr(tc0, avail),
                                                   "available_image_bounds": None}}}


def gap(d):
    return {"OTIO_SCHEMA": "Gap.1", "metadata": {}, "source_range": tr(0, d), "effects": [], "markers": [], "enabled": True}


def track(name, kind, items):
    kids, rec = [], 0
    for at, c in sorted(items, key=lambda x: x[0]):
        assert at >= rec, f"{name}: overlap at {at}"
        if at > rec:
            kids.append(gap(at - rec))
        kids.append(c); rec = at + c["source_range"]["duration"]["value"]
    return {"OTIO_SCHEMA": "Track.1", "metadata": {}, "name": name, "source_range": tr(0, rec), "effects": [],
            "markers": [], "enabled": True, "children": kids, "kind": kind}


def link(src, dst_dir):
    src, dst = pathlib.Path(src).resolve(), dst_dir / pathlib.Path(src).name
    if dst.exists() and not dst.samefile(src):
        dst.unlink()
    if not dst.exists():
        try:
            os.link(src, dst)
        except OSError:            # other volume (samba): copy
            import shutil; shutil.copy2(src, dst)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job"); ap.add_argument("--camera", required=True); ap.add_argument("--screen", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--name", required=True)
    ap.add_argument("--cuts", default="transcript/cuts.json")
    ap.add_argument("--intro"); ap.add_argument("--intro-after-block", type=int); ap.add_argument("--outro")
    a = ap.parse_args()
    jdir = vetools.job_dir(a.job)
    out = jdir / a.out; out.parent.mkdir(exist_ok=True)
    cam = link(jdir / a.camera, out.parent); scr = link(jdir / a.screen, out.parent)
    cam_n, scr_n, tc0 = probe_frames(cam), probe_frames(scr), probe_tc_frames(cam)
    assert probe_tc_frames(scr) == tc0, "screen TC != camera TC"
    intro = outro = None
    intro_tc0 = outro_tc0 = 0
    if a.intro:
        intro = link(a.intro, out.parent); intro_n = probe_frames(intro); intro_tc0 = probe_tc_frames(intro)
    if a.outro:
        outro = link(a.outro, out.parent); outro_n = probe_frames(outro); outro_tc0 = probe_tc_frames(outro)

    cuts = json.load(open(jdir / a.cuts, encoding="utf-8"))["cuts"]
    v1, v2, a1, rows, rec, intro_at = [], [], [], [], 0, None
    for i, c in enumerate(cuts):
        sf = int(math.floor(c["start"] * FPS + 1e-6)); ef = min(int(math.ceil(c["end"] * FPS - 1e-6)), cam_n)
        d = ef - sf
        if d <= 0:
            continue
        if c.get("screen_v2"):
            assert ef <= scr_n, f"cut {i} ({c['start']}-{c['end']}s) needs screen frames past the end of {scr.name} ({scr_n})"
            v2.append((rec, clip(scr, tc0, sf, d, scr_n)))
        v1.append((rec, clip(cam, tc0, sf, d, cam_n))); a1.append((rec, clip(cam, tc0, sf, d, cam_n)))
        rows.append({"record_frame": rec, "src_start": sf, "src_end": ef, "block": c["block"], "screen_v2": bool(c.get("screen_v2")), "kind": "cam"})
        rec += d
        nxt = cuts[i + 1]["block"] if i + 1 < len(cuts) else None
        if intro is not None and intro_at is None and c["block"] == a.intro_after_block and nxt != c["block"]:
            v1.append((rec, clip(intro, intro_tc0, 0, intro_n, intro_n))); a1.append((rec, clip(intro, intro_tc0, 0, intro_n, intro_n)))
            rows.append({"record_frame": rec, "src_start": 0, "src_end": intro_n, "block": None, "screen_v2": False, "kind": "intro"})
            intro_at = rec; rec += intro_n
    if outro is not None:
        v1.append((rec, clip(outro, outro_tc0, 0, outro_n, outro_n))); a1.append((rec, clip(outro, outro_tc0, 0, outro_n, outro_n)))
        rows.append({"record_frame": rec, "src_start": 0, "src_end": outro_n, "block": None, "screen_v2": False, "kind": "outro"})
        rec += outro_n
    assert intro is None or intro_at is not None, "intro-after-block never matched a cut"

    tracks = [track("Video 1", "Video", v1), track("Video 2", "Video", v2), track("Audio 1", "Audio", a1)]
    doc = {"OTIO_SCHEMA": "Timeline.1", "metadata": {}, "name": a.name, "global_start_time": rt(START),
           "tracks": {"OTIO_SCHEMA": "Stack.1", "metadata": {}, "name": "tracks", "source_range": tr(0, rec),
                      "effects": [], "markers": [], "enabled": True, "children": tracks}}
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    json.dump({"fps": FPS, "tc0_frame": tc0, "intro_frames": intro_n if intro else 0, "intro_at": intro_at, "clips": rows},
              open(jdir / "transcript" / "timeline_map.json", "w", encoding="utf-8"), indent=1)
    print(f"{out}: V1 {len(v1)} · V2 {len(v2)} · A1 {len(a1)} · {rec} frames = {rec / FPS / 60:.2f} min")


if __name__ == "__main__":
    main()
