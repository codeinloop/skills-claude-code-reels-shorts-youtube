"""Plano de corte do vídeo longo (template). Tempos em SEGUNDOS DA CÂMERA. Copie para
projects/<job>/transcript/plan_cuts.py (caminho opcional do OTIO; o principal é long.assemble); rode com o python do venv do whisperx (precisa de numpy).

KEEP: blocos editoriais escritos à mão (retakes já resolvidos; a última tomada boa vence). Nota começando com '§' marca
um capítulo do YouTube (long.chapters).
Dentro de cada bloco: pausas > GAP saem (exceto hold=True ou tela ativa por até MAX_BUSY_GAP), pad PAD nas bordas,
fim de palavra limitado a MAX_WORD (o WhisperX estica o fim sobre o silêncio).
drop_words.json: faixas de palavras removidas (muletas, repetições), corte forçado com pad PAD_DROP, limitado à palavra
removida (o pad nunca recobre uma palavra removida, mesmo curta e colada nas vizinhas).
OVERRIDES: correções por tempo achadas com common.retranscribe_window nas palavras "esticadas" (> 1 s) — o passe do
arquivo inteiro engole gaguejadas/retakes numa palavra só.
screen_act.npy (long.screen_activity) é opcional: com ele, pausas com demo na tela ficam.
Saída: cuts.json (entrada do long.build_otio) + review.md (palavras removidas ~~riscadas~~ + lista para veto).
"""
import json, pathlib
import numpy as np

HERE = pathlib.Path(__file__).parent
JOB = HERE.parent.name
GAP, PAD, PAD_DROP, MAX_WORD = 0.45, 0.12, 0.04, 0.9
MAX_BUSY_GAP = 3.0   # pausa com tela ativa só fica se for curta

# (start, end, nota, hold, screen_v2) — screen_v2=True põe a gravação de tela/PIP na V2 nesse bloco
KEEP = [
    (0.0, 30.0, "Gancho: SUBSTITUA pelos blocos reais", False, False),
    # (31.5, 95.2, "§ Primeiro capítulo", False, True),
]

# (a, b, [(s, e), ...], motivo): dentro de [a, b] o que o algoritmo decidiu é trocado pelos trechos mantidos
OVERRIDES = []

words = json.load(open(HERE / "words.json", encoding="utf-8"))["words"]
CAM_DUR = words[-1]["end"] if words else 0.0
act = np.load(HERE / "screen_act.npy") if (HERE / "screen_act.npy").exists() else None
drops = json.load(open(HERE / "drop_words.json", encoding="utf-8")) if (HERE / "drop_words.json").exists() else []
dropped = {k for d in drops for k in range(d["from"], d["to"] + 1)}


def screen_busy(a, b):
    if act is None:
        return False
    seg = act[int(a * 2):int(b * 2) + 1]
    return len(seg) > 0 and (seg > 0.002).mean() >= 0.3


cuts, report = [], []
for k, (s, e, note, hold, v2) in enumerate(KEEP):
    idx = [i for i, w in enumerate(words) if s <= w["start"] < e]
    spans, cur, last_end, after_drop, drop_end = [], None, s, False, s
    for i in idx:
        w = words[i]
        we = min(w["end"], w["start"] + MAX_WORD)
        if i in dropped:
            if cur is not None:
                spans.append((cur, min(last_end + PAD_DROP, w["start"]))); cur = None
            drop_end = max(drop_end, w["end"]) if after_drop else w["end"]
            after_drop = True
            continue
        gap = w["start"] - last_end
        if cur is None:
            cur = max(w["start"] - PAD_DROP, min(drop_end, w["start"])) if after_drop else w["start"] - PAD
        elif gap > GAP and not hold and not (gap <= MAX_BUSY_GAP and screen_busy(last_end, w["start"])):
            spans.append((cur, last_end + PAD)); cur = w["start"] - PAD
        last_end, after_drop = we, False
    if cur is not None:
        end = e if (hold or (e - last_end <= MAX_BUSY_GAP and screen_busy(last_end, e))) else min(e, last_end + PAD)
        spans.append((cur, end))
    for a, b in spans:
        a, b = max(a, s), min(b, e)
        if b - a > 0.1:
            cuts.append({"start": round(a, 3), "end": round(b, 3), "block": k, "screen_v2": v2})
    report.append((k, s, e, note, v2, idx))

for a, b, keep, why in OVERRIDES:
    blk = next(c for c in cuts if c["end"] > a - 5 and c["start"] < b + 5)
    out = []
    for c in cuts:
        if c["end"] <= a or c["start"] >= b:
            out.append(c); continue
        if c["start"] < a: out.append(dict(c, end=round(a, 3)))
        if c["end"] > b: out.append(dict(c, start=round(b, 3)))
    out += [{"start": s_, "end": e_, "block": blk["block"], "screen_v2": blk["screen_v2"]} for s_, e_ in keep]
    cuts = sorted(out, key=lambda c: c["start"])

# pads de vizinhos que se cruzam: divide no meio (nunca deixa um trecho removido voltar)
for x, y in zip(cuts, cuts[1:]):
    if x["end"] > y["start"]:
        m = round((x["end"] + y["start"]) / 2, 3); x["end"], y["start"] = m, m
cuts = [c for c in cuts if c["end"] - c["start"] >= 0.1]
assert all(y["start"] >= x["end"] for x, y in zip(cuts, cuts[1:])), "cortes fora de ordem"

json.dump({"unit": "camera seconds", "gap": GAP, "pad": PAD, "pad_drop": PAD_DROP, "max_busy_gap": MAX_BUSY_GAP, "cuts": cuts},
          open(HERE / "cuts.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)

kept = sum(c["end"] - c["start"] for c in cuts)
in_blocks = {i for r in report for i in r[5]}
drop_in = len(dropped & in_blocks)
outside = [d for d in drops if not any(i in in_blocks for i in range(d["from"], d["to"] + 1))]
drop_out = sum(d["to"] - d["from"] + 1 for d in outside)
mmss = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"
lines = [f"# Revisão do corte — {JOB}\n",
         f"Original: {CAM_DUR / 60:.1f} min · mantido: {kept / 60:.1f} min · {len(cuts)} trechos · {drop_in} palavras removidas nos blocos · "
         f"{len(outside)} retakes inteiros excluídos ({drop_out} palavras)\n",
         "Tela/PIP na V2 nos blocos marcados [tela]. Áudio só da câmera. Palavras ~~riscadas~~ saem.\n"]
for k, s, e, note, v2, idx in report:
    txt = " ".join(f"~~{words[i]['word']}~~" if i in dropped else words[i]["word"] for i in idx)
    lines.append(f"## {k:02d} · {mmss(s)}–{mmss(e)} {'[tela] ' if v2 else ''}{note}\n\n{txt or '(sem fala)'}\n")
if OVERRIDES:
    lines.append("## Correções por tempo (gaguejadas escondidas pelo ASR)\n")
    for a, b, keep, why in OVERRIDES:
        lines.append(f"- {mmss(a)}–{mmss(b)} → mantém " + ", ".join(f"{mmss(s_)}–{mmss(e_)}" for s_, e_ in keep) + f" — {why}")
    lines.append("")
lines.append("## Palavras removidas (veto aqui)\n")
for d in drops:
    lines.append(f"- #{d['from']}–{d['to']} {mmss(words[d['from']]['start'])} «{' '.join(w['word'] for w in words[d['from']:d['to'] + 1])}» — {d['why']}")
(HERE / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{len(cuts)} cuts, {kept:.1f}s kept of {CAM_DUR:.1f}s, {len(dropped)} words dropped "
      f"({drop_in} inside blocks, {drop_out} in {len(outside)} whole retakes outside blocks)")
