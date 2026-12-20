#!/usr/bin/env python3
"""Find stumbles (false starts, repeated words, garbled words) that Whisper smooths over, with the wav2vec2 CTC model
WhisperX uses for alignment, decoded greedily: no language model, so "pa… palestra" or "de de" stays in the output.

usage: python -m common.stumble_scan <media> <words_base.json> <out.json> [--max 6] [--lang pt]
  words_base.json: [{i, word, t, e, seg}] in the media's time (yt/build/words_base.json or a social script).
Flags per window: a raw token that is a prefix of the next one (false start), the same token twice, raw tokens with no
counterpart in the kept words, kept words with no raw counterpart. Review the flagged windows by ear/eye: the CTC output
is phonetic and misspells freely, so only structural differences matter.
Run with the whisperx venv python from the repo root: python -m common.stumble_scan ...
"""
import difflib, json, re, subprocess, sys
import numpy as np
import torch, whisperx
from common import vetools

media, wb_path, out_path = sys.argv[1:4]
MAXW = float(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 6.0
LANG = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "pt"
WB = json.load(open(wb_path, encoding="utf-8"))
norm = lambda s: re.sub(r"[^a-zà-úç]", "", s.lower())

wins, cur = [], [WB[0]]
for a, b in zip(WB, WB[1:]):
    if (b["t"] - a["e"] > 0.35 and b["t"] - cur[0]["t"] > MAXW * 0.5) or b["t"] - cur[0]["t"] > MAXW:
        wins.append(cur); cur = []
    cur.append(b)
wins.append(cur)

dev = "cuda" if torch.cuda.is_available() else "cpu"
model, meta = whisperx.load_align_model(language_code=LANG, device=dev)
vocab = {v: k for k, v in meta["dictionary"].items()}
blank = 0
sep = meta["dictionary"].get("|", None)


def ctc(audio):
    with torch.inference_mode():
        x = torch.from_numpy(audio).to(dev)[None]
        lg = model(x).logits[0].argmax(-1).cpu().numpy()
    out, prev = [], -1
    for k in lg:
        if k != prev and k != blank:
            out.append(vocab.get(int(k), ""))
        prev = k
    txt = "".join(" " if c in ("|", " ") else c for c in out)
    return [w for w in (norm(t) for t in txt.split()) if w]


def close(a, b):
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


res, flags = [], []
for k, ws in enumerate(wins):
    s, e = max(0.0, ws[0]["t"] - 0.05), ws[-1]["e"] + 0.05
    raw = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", f"{s}", "-t", f"{e - s}", "-i", media, "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.float32).copy()
    R = ctc(audio)
    K = [norm(w["word"]) for w in ws if norm(w["word"])]
    why = []
    for a, b in zip(R, R[1:]):
        if a == b and len(a) >= 1:
            why.append(f"repete '{a} {b}'")
        elif 2 <= len(a) < len(b) and b.startswith(a) and not any(close(a, x) for x in K):
            why.append(f"falso começo '{a} {b}'")
    sm = difflib.SequenceMatcher(None, K, R, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        kk, rr = K[i1:i2], R[j1:j2]
        if op == "insert" and sum(len(x) for x in rr) >= 3:
            why.append(f"a mais '{' '.join(rr)}'")
        elif op == "replace":
            # tolerate misspellings: compare the joined letters
            ratio = difflib.SequenceMatcher(None, "".join(kk), "".join(rr)).ratio()
            extra = sum(len(x) for x in rr) - sum(len(x) for x in kk)
            if ratio < 0.55 or extra >= 4:
                why.append(f"troca '{' '.join(kk)}' → '{' '.join(rr)}'")
    r = dict(k=k, s=round(s, 2), e=round(e, 2), first=ws[0]["i"], last=ws[-1]["i"], seg=ws[0].get("seg"),
             kept=" ".join(w["word"] for w in ws), raw=" ".join(R), why=why)
    res.append(r)
    if why:
        flags.append(r)
        print(f"[{k:3d}] {s:7.2f}-{e:7.2f} #{ws[0]['i']}-{ws[-1]['i']} {ws[0].get('seg', '')}\n   kept: {r['kept']}\n   raw : {r['raw']}\n"
              f"   {'; '.join(why)}", flush=True)
json.dump(res, open(out_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(f"{len(wins)} janelas, {len(flags)} marcadas")
