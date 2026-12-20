#!/usr/bin/env python3
"""Suggest retakes: a phrase that restarts with the same 4+ words within 30 s -> drop the first try.
Writes transcript/retakes_suggested.json [{from,to,why,removed,kept}] (word indexes, inclusive).
Review by hand; the confirmed ones leave the seq of the job's cut.json.  usage: python -m common.suggest_retakes <job>"""
import json, pathlib, re, sys, unicodedata

from common import vetools

ROOT = vetools.ROOT
t = vetools.job_dir(sys.argv[1]) / "transcript"
words = json.load(open(t / "words.json", encoding="utf-8"))["words"]
STOP = {"a", "o", "as", "os", "e", "de", "do", "da", "que", "um", "uma", "em", "no", "na", "pra", "para", "com",
        "se", "eu", "ele", "gente", "vai", "vamos", "entao", "aqui", "isso", "esse", "essa", "ou", "mas", "por",
        "nao", "ja", "only", "tem", "voce", "nosso", "nossa", "ao", "como", "quando", "mais", "muito", "agora", "ne"}
norm = lambda w: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", w.lower()).encode("ascii", "ignore").decode())
toks = [norm(w["word"]) for w in words]
out, i = [], 0
while i < len(words):
    hit = None
    for j in range(i + 2, min(len(words), i + 45)):
        if words[j]["start"] - words[i]["start"] > 30:
            break
        k = 0
        while i + k < j and j + k < len(words) and toks[i + k] == toks[j + k] and toks[i + k]:
            k += 1
        if k >= 4 and any(len(x) >= 4 and x not in STOP for x in toks[i:i + k]):
            hit = j; break
    if hit is None:
        i += 1; continue
    out.append({"from": i, "to": hit - 1, "why": "retake (frase recomeçada)",
                "removed": " ".join(w["word"] for w in words[i:hit]),
                "kept": " ".join(w["word"] for w in words[hit:hit + 12])})
    i = hit
json.dump(out, open(t / "retakes_suggested.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(len(out), "sugestões")
