#!/usr/bin/env python3
"""timeline_words.py <job> <file.otio> <camera-file-name> -> overlays/words_timeline.json + overlays/<stem>_timeline.txt
Maps every transcript word (camera seconds) to timeline seconds through the V1 camera clips of the OTIO
(exported from the editor or built by build_otio.py). Words not on the timeline are dropped."""
import json, pathlib, sys
import vetools
FPS = 30
ROOT = pathlib.Path(__file__).resolve().parent.parent
jdir = ROOT / "projects" / sys.argv[1]; otio = pathlib.Path(sys.argv[2]); cam_name = sys.argv[3]
d = json.load(open(otio, encoding="utf-8")); tracks = d["tracks"]["children"]
v1 = [t for t in tracks if t["kind"] == "Video"][0]; v2 = [t for t in tracks if t["kind"] == "Video"][1]
tc0 = json.load(open(jdir / "transcript" / "timeline_map.json", encoding="utf-8"))["tc0_frame"]


def media_name(c):
    return pathlib.Path(vetools.url_to_path(c["media_references"]["DEFAULT_MEDIA"]["target_url"])).name


def spans(track, only=None):
    """(rec_in, rec_out, src_in_rel_to_tc0, media file name) per clip; editors rename clips, files don't change."""
    out, rec = [], 0
    for c in track["children"]:
        dur = c["source_range"]["duration"]["value"]
        if c["OTIO_SCHEMA"].startswith("Clip") and (only is None or media_name(c) == only):
            out.append((rec, rec + dur, c["source_range"]["start_time"]["value"] - tc0, media_name(c)))
        rec += dur
    return out


cam = spans(v1, cam_name); scr = spans(v2); others = [s for s in spans(v1) if s[3] != cam_name]
words = json.load(open(jdir / "transcript" / "words.json", encoding="utf-8"))["words"]
out = []
for w in words:
    f = round(w["start"] * FPS)
    for r0, r1, s0, _ in cam:
        if s0 <= f < s0 + (r1 - r0):
            t = (r0 + f - s0) / FPS
            out.append({"w": w["word"], "t": round(t, 3), "e": round(t + (w["end"] - w["start"]), 3)}); break
(jdir / "overlays").mkdir(exist_ok=True)
json.dump(out, open(jdir / "overlays" / "words_timeline.json", "w", encoding="utf-8"), ensure_ascii=False)
mmss = lambda s: f"{int(s // 60)}:{s % 60:05.2f}"
on_screen = lambda t: any(r0 / FPS <= t < r1 / FPS for r0, r1, _, _ in scr)
lines, cur = [], []
marks = [(r0 / FPS, f"[{mmss(r0 / FPS)}-{mmss(r1 / FPS)}] [{pathlib.Path(n).stem.upper()}]") for r0, r1, _, n in others]
for i, w in enumerate(out):
    cur.append(w)
    nxt = out[i + 1] if i + 1 < len(out) else None
    if nxt is None or nxt["t"] - w["e"] > 0.6 or on_screen(nxt["t"]) != on_screen(w["t"]):
        lines.append((cur[0]["t"], f"[{mmss(cur[0]['t'])}-{mmss(cur[-1]['e'])}] {'🖥 ' if on_screen(cur[0]['t']) else ''}{' '.join(x['w'] for x in cur)}"))
        cur = []
lines = [l for _, l in sorted(lines + marks)]
(jdir / "overlays" / f"{otio.stem}_timeline.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(len(out), "palavras na timeline;", len(lines), "linhas")
