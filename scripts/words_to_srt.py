#!/usr/bin/env python3
"""words_to_srt.py <job>: overlays/words_timeline.json -> transcript/legenda.srt (≤42 chars, ≤3.5 s, breaks on gaps > 0.5 s).
WhisperX stretches some word ends over silence, which can blow a cue's end far past its real
audio; each word's end is clamped to min(e, t + 0.9) on load (same MAX_WORD as plan_cuts.py).
After grouping, each cue's end is clamped to min(computed_end, cue_start + 3.5, next_cue_start - 0.04)
(no such-next clamp for the last cue) — keeps the 0.8 s minimum cue length but never lets a cue
cross into the next one's start. Every cue end (including the 0.8 s minimum bump) is also clamped
to end_limit = max(e) over every word on the timeline, so the 0.8 s floor can never push a cue past
the last word's clip end. Prints a one-line summary (cue count, max cue duration) at the end."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
jdir = ROOT / "projects" / sys.argv[1]
ws = json.load(open(jdir / "overlays" / "words_timeline.json", encoding="utf-8"))
for w in ws:
    w["e"] = min(w["e"], w["t"] + 0.9)
ts = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(round(s % 1 * 1000)):03d}"
blocks, cur = [], []
for i, w in enumerate(ws):
    cur.append(w); txt = " ".join(x["w"] for x in cur)
    nxt = ws[i + 1] if i + 1 < len(ws) else None
    if nxt is None or len(txt) + len(nxt["w"]) + 1 > 42 or nxt["e"] - cur[0]["t"] > 3.5 or nxt["t"] - w["e"] > 0.5 or w["w"].endswith((".", "?", "!")):
        blocks.append(cur); cur = []
starts = [b[0]["t"] for b in blocks]
end_limit = max(w["e"] for w in ws)
ends = []
for n, b in enumerate(blocks):
    end = max(b[-1]["e"], b[0]["t"] + 0.8)
    end = min(end, b[0]["t"] + 3.5, end_limit)
    if n + 1 < len(blocks):
        end = min(end, starts[n + 1] - 0.04)
    ends.append(end)
out = [f"{n}\n{ts(b[0]['t'])} --> {ts(e)}\n{' '.join(x['w'] for x in b)}\n" for n, (b, e) in enumerate(zip(blocks, ends), 1)]
(jdir / "transcript" / "legenda.srt").write_text("\n".join(out), encoding="utf-8")
max_dur = max(e - b[0]["t"] for b, e in zip(blocks, ends))
print(len(blocks), "cues, max duration", f"{max_dur:.2f}s")
