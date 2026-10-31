#!/usr/bin/env python3
"""chapters.py <job>: outputs/capitulos_youtube.txt from timeline_map.json + KEEP notes (plan_cuts.py).
Chapter = first cut of each block whose note starts with '§' (mark chapter blocks that way in KEEP),
at timeline time. Intro counts as time 0:00 'Introdução'.

timeline_map.json is written by build_otio.py (record_frame per cut, at the point the .otio was
built). It is a snapshot, not a live view: if the timeline is later trimmed in the editor and
re-exported as OTIO, this map goes stale, and there is nothing here that re-derives it from the
export automatically. After a trim + OTIO round-trip, either recompute the chapter times by hand
from the exported OTIO, or rebuild timeline_map.json (re-run build_otio.py against the trimmed
cut list) before running this script again."""
import ast, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
jdir = ROOT / "projects" / sys.argv[1]
src = (jdir / "transcript" / "plan_cuts.py").read_text(encoding="utf-8")
KEEP = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "KEEP")
m = json.load(open(jdir / "transcript" / "timeline_map.json", encoding="utf-8")); fps = m["fps"]
first = {}
for c in m["clips"]:
    if c["kind"] == "cam" and c["block"] not in first:
        first[c["block"]] = c["record_frame"]
lines = ["0:00 Introdução"]
for k, (_, _, note, _, _) in enumerate(KEEP):
    if note.startswith("§") and k in first:
        t = first[k] / fps
        lines.append(f"{int(t // 60)}:{int(t % 60):02d} {note[1:].strip()}")
(jdir / "outputs").mkdir(exist_ok=True)
(jdir / "outputs" / "capitulos_youtube.txt").write_text("\n".join(lines) + "\n", encoding="utf-8"); print("\n".join(lines))
