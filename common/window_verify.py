"""Re-transcribe a final render in short windows (split at pauses between kept words) and diff each window
against the kept words. Short windows expose restarts that a whole-file pass smooths over.

usage: python -m common.window_verify <final.mp4> <words_base.json> <out.json> [--max 10]
Run with the whisperx venv python from the repo root: python -m common.window_verify ...
"""
import difflib, json, re, subprocess, sys
import numpy as np
import torch, whisperx
from common import vetools

final, wb_path, out_path = sys.argv[1:4]
MAXW = float(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 10.0
WB = json.load(open(wb_path, encoding="utf-8"))
n = lambda s: re.sub(r"[^\wà-úç]", "", s.lower())

# janelas: corta em pausas > 0.35 s entre palavras mantidas, no máximo MAXW s
wins, cur = [], [WB[0]]
for a, b in zip(WB, WB[1:]):
    if (b["t"] - a["e"] > 0.35 and b["t"] - cur[0]["t"] > MAXW * 0.5) or b["t"] - cur[0]["t"] > MAXW:
        wins.append(cur); cur = []
    cur.append(b)
wins.append(cur)

dev = "cuda" if torch.cuda.is_available() else "cpu"
model = whisperx.load_model("large-v3", dev, compute_type="float16" if dev == "cuda" else "int8", language="pt")
align, meta = whisperx.load_align_model(language_code="pt", device=dev)
res, flags = [], []
for k, ws in enumerate(wins):
    s = max(0.0, ws[0]["t"] - 0.25)
    e = ws[-1]["e"] + 0.25
    raw = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", f"{s}", "-t", f"{e - s}", "-i", final, "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.float32)
    seg = model.transcribe(audio, batch_size=8, language="pt")["segments"]
    heard = " ".join(x["text"].strip() for x in seg)
    A = [n(w["word"]) for w in ws if n(w["word"])]
    B = [n(x) for x in heard.split() if n(x)]
    sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
    bad = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        extra = j2 - j1
        if op == "insert" and extra >= 2 or op == "replace" and extra - (i2 - i1) >= 2 or op == "delete" and i2 - i1 >= 3:
            bad.append(dict(op=op, kept=" ".join(A[i1:i2]), heard=" ".join(B[j1:j2])))
    r = dict(k=k, s=round(s, 2), e=round(e, 2), kept=" ".join(w["word"] for w in ws), heard=heard, ratio=round(sm.ratio(), 3), bad=bad)
    res.append(r)
    if bad or sm.ratio() < 0.8:
        flags.append(r)
        print(f"[{k:3d}] {s:7.2f}-{e:7.2f} ratio {sm.ratio():.2f}\n   kept : {r['kept']}\n   heard: {heard}\n   {bad}", flush=True)
json.dump(res, open(out_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"{len(wins)} janelas, {len(flags)} marcadas")
