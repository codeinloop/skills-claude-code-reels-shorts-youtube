#!/usr/bin/env python3
"""otio_check.py <file.otio>: prints each track's item count and duration, flags any clip whose media
file is missing on disk, and checks that every clip's source_range lies inside its own
available_range. It does not verify the media's timecode (e.g. that camera/screen/intro/outro TC0
values agree with each other) -- that is on the caller, before or separately from this check."""
import json, pathlib, sys
from common import vetools
d = json.load(open(sys.argv[1], encoding="utf-8")); fps = 30; ok = True
for t in d["tracks"]["children"]:
    rec = 0
    for c in t["children"]:
        dur = c["source_range"]["duration"]["value"]
        if c["OTIO_SCHEMA"].startswith("Clip"):
            ref = c["media_references"]["DEFAULT_MEDIA"]; p = vetools.url_to_path(ref["target_url"])
            s0, a0, an = c["source_range"]["start_time"]["value"], ref["available_range"]["start_time"]["value"], ref["available_range"]["duration"]["value"]
            if not pathlib.Path(p).exists(): print("MISSING", p); ok = False
            if not (a0 <= s0 and s0 + dur <= a0 + an): print("RANGE", t["name"], c["name"], s0, dur, "avail", a0, an); ok = False
        rec += dur
    print(f"{t['name']:8s} {t['kind']:5s} {len(t['children']):4d} items  {rec} f = {rec / fps / 60:.2f} min")
print("OK" if ok else "PROBLEMS"); sys.exit(0 if ok else 1)
