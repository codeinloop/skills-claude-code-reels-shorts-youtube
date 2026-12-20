#!/usr/bin/env python3
"""words.json -> transcript_with_times.txt: one segment per line with camera time and the index
of its first word (the indexes are the ones the seq of cut.json uses).  usage: python -m common.transcript_txt <job>"""
import json, pathlib, sys

from common import vetools

ROOT = vetools.ROOT
t = vetools.job_dir(sys.argv[1]) / "transcript"
d = json.load(open(t / "words.json", encoding="utf-8"))
words = d["words"]
mmss = lambda s: f"{int(s // 60)}:{s % 60:04.1f}"
lines, wi = [], 0
for s in d["segments"]:
    if s["start"] is None:
        continue
    while wi < len(words) and words[wi]["start"] < s["start"] - 0.01:
        wi += 1
    lines.append(f"[{mmss(s['start'])}-{mmss(s['end'])}] #{wi:<5d} {s['text']}")
(t / "transcript_with_times.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(len(lines), "segmentos,", len(words), "words")
