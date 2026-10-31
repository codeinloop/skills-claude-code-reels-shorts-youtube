#!/usr/bin/env python3
"""Re-transcribe short camera windows with WhisperX to expose disfluencies the full-file pass swallowed.

usage: retranscribe_window.py <job> <camera.mov> <start_s> <end_s> [<start_s> <end_s> ...] [--json out.json]

The full-length pass tends to collapse a repeat ("fazer gov… fazer governança") into ONE word whose timestamp
stretches over the stammer. A pass over just a few seconds transcribes each attempt (no initial_prompt: a verbatim example prompt gets hallucinated into the output).
Prints the window's words in camera seconds. Run with the whisperx venv's python (CUDA when the venv's torch sees a GPU).
"""
import json, subprocess, sys
import numpy as np
import torch, whisperx
import vetools

args = [a for a in sys.argv[1:] if not a.startswith("--")]
out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
if out_json:
    args.remove(out_json)
job, cam, nums = args[0], args[1], [float(x) for x in args[2:]]
wins = list(zip(nums[0::2], nums[1::2]))
dev = "cuda" if torch.cuda.is_available() else "cpu"
model = whisperx.load_model("large-v3", dev, compute_type="float16" if dev == "cuda" else "int8", language="pt")
align, meta = whisperx.load_align_model(language_code="pt", device=dev)
res = []
for s, e in wins:
    raw = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", f"{s}", "-t", f"{e - s}", "-i", cam, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.float32)
    seg = model.transcribe(audio, batch_size=8, language="pt")["segments"]
    al = whisperx.align(seg, align, meta, audio, dev, return_char_alignments=False)
    words = [dict(word=w["word"], start=round(s + w["start"], 3), end=round(s + w["end"], 3), score=round(w.get("score", 0), 3))
             for w in al["word_segments"] if "start" in w]
    print(f"== {s:.2f}–{e:.2f}")
    for w in words:
        print(f'   {w["start"]:8.2f}-{w["end"]:8.2f}  {w["score"]:.2f}  {w["word"]}')
    res.append(dict(start=s, end=e, words=words))
if out_json:
    json.dump(res, open(out_json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
