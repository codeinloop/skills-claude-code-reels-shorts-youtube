#!/usr/bin/env python3
"""words.json -> transcricao_com_tempos.txt: one segment per line with camera time and the index
of its first word (indexes feed drop_words.json).  usage: transcript_txt.py <job>"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
t = ROOT / "projects" / sys.argv[1] / "transcript"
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
(t / "transcricao_com_tempos.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(len(lines), "segmentos,", len(words), "palavras")
