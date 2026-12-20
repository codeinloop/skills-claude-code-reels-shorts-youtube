#!/usr/bin/env python3
"""Varredura do que a transcrição esconde e das bordas de corte que caem em voz.

A passada inteira do WhisperX cola uma retomada na tomada seguinte e estica uma palavra por cima das duas: o verify_cut
passa (usa o mesmo modelo) e o erro vai ao ar. Este script procura com sinais que não vêm da transcrição:

  sem seq (ou --all)  o bruto inteiro: palavra esticada (> 0,75 s), voz numa pausa > 0,5 s, notas baixas em sequência,
                       os últimos 15 s (o trecho menos confiável) → janelas curtas
  com seq              só o que fica no vídeo:
                       - palavras mantidas suspeitas: > 0,75 s, buraco com voz > 0,5 s até a próxima, queda < −45 dB de
                         ≥ 0,12 s dentro da palavra → janelas de 1,5 a 3 s
                       - fatias de 3,5 s sobre tudo o que fica, e cada trecho do seq inteiro
                       - repetição de 1 a 8 palavras seguidas dentro de um trecho ou na emenda entre dois
                       - bordas dos pedaços: voz nos 30 ms do lado de dentro do corte (soa como "erro de pronúncia") e
                         voz entre a borda e a 1ª/última palavra (estalo ou sobra da tomada vizinha)
  --run              retranscreve todas as janelas de uma vez (WhisperX no audio.wav; recusa se outro trabalho estiver
                       na GPU) e compara com o words.json: sai só o que difere (palavra a mais = tomada escondida ou
                       gagueira, palavra a menos = palavra que não existe); variantes de grafia são ignoradas

uso (python do venv do WhisperX, raiz do repo):
    python -m common.retake_scan <job> [--cut reels] [--run] [--all] [--out file.json]
saída: <product>/retake_scan.json (sem corte: transcript/retake_scan.json) (janelas, diferenças, bordas, repetições) e um resumo no terminal.
Depois: confira cada aviso com cut_audit.Audio.voiced_runs ou ouvindo, e ajuste seq / word_fix / start / end / tail.
"""
import difflib, json, os, pathlib, re, subprocess, sys, time

from common import cut_audit, vetools
from common.cut import Cut

ROOT = vetools.ROOT
args = [a for a in sys.argv[1:] if not a.startswith("--")]
output = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
if output:
    args.remove(output)
CUT = sys.argv[sys.argv.index("--cut") + 1] if "--cut" in sys.argv else None
if CUT:
    args.remove(CUT)
if len(args) != 1:
    raise SystemExit(__doc__)
JOB = args[0]
JDIR = vetools.job_dir(JOB)
WAV = JDIR / "transcript" / "audio.wav"

# word_fix, sil_db e o plano de pedaços do cut.json; sem cut.json, o bruto inteiro
_tem = CUT or list(JDIR.glob("*/cut.json"))
J = Cut(JDIR, CUT) if _tem else Cut(JDIR, "cut.json", spec={"seq": []})
if J.SPLITS:                     # as partes (Stories > 59 s) renomeiam os trechos (x.2): varre o corte sem dividir
    J.PIECES, J.SEGS, J.MAIN = J.plan()
OUT = pathlib.Path(output) if output else (J.PROD if J.SEQ else JDIR / "transcript") / "retake_scan.json"
W, A = J.WORDS, J.A
SEQ = [s for s in J.SEQ if "w" in s]
END = len(A.db) * cut_audit.HOP
LONG, HOLE, DIP, DIP_LEN = 0.75, 0.5, -45.0, 0.12
TILE, TM = 3.5, 0.5           # fatia (s) e a margem de cada lado que não conta: o Whisper perde a palavra colada na borda
VOICE = A.thr + 15            # voz de verdade (≈ −18 a −30 dB), acima de respiração e sala
norm = lambda w: re.sub(r"[^\wà-ú]", "", w.lower())                  # = verify_cut


def wtxt(a, b):
    return " ".join(W[i]["word"] for i in range(a, b + 1))


def dips(i):
    """trechos < −45 dB de ≥ 0,12 s dentro da palavra i (palavra esticada por cima de uma pausa)"""
    w = W[i]
    a, b = A.fr(w["start"] + 0.05), A.fr(w["end"] - 0.05)
    out, run = [], 0
    for k in range(a, b + 1):
        if A.db[k] < DIP:
            run += 1
        else:
            if run * cut_audit.HOP >= DIP_LEN:
                out.append(round((k - run) * cut_audit.HOP, 2))
            run = 0
    if run * cut_audit.HOP >= DIP_LEN:
        out.append(round((b + 1 - run) * cut_audit.HOP, 2))
    return out


def voiced(t0, t1, min_len=0.06, loud=None):
    runs = A.voiced_runs(t0, t1, min_len)
    if loud is not None:
        runs = [(x, y) for x, y in runs if A.db[A.fr(x):A.fr(y) + 1].max() > loud]
    return runs


def window(t0, t1, why, kind="suspect"):
    t0, t1 = max(0.0, t0), min(END, t1)
    if t1 - t0 < 1.5:                                    # janelas curtas, mas não menores que 1,5 s
        c = (t0 + t1) / 2
        t0, t1 = max(0.0, c - 0.75), min(END, c + 0.75)
    return dict(t0=round(t0, 2), t1=round(t1, 2), kind=kind, why=[why])


def merge(wins):
    wins = sorted(wins, key=lambda w: w["t0"])
    out = []
    for w in wins:
        if out and w["kind"] == out[-1]["kind"] == "suspect" and w["t0"] <= out[-1]["t1"]:
            out[-1]["t1"] = max(out[-1]["t1"], w["t1"]); out[-1]["why"] += w["why"]
        else:
            out.append(w)
    return out


# ------------------------------------------------------------------ janelas
def whole_file():
    out = []
    for i in range(len(W) - 1):
        e, s = W[i]["end"], W[i + 1]["start"]
        if s - e > HOLE:
            v = sum(y - x for x, y in voiced(e + 0.1, s - 0.1, 0.06, VOICE))
            if v > 0.3:
                out.append(window(e - 0.8, s + 0.5, f"{v:.1f} s de voz entre #{i} '{W[i]['word']}' e #{i + 1} '{W[i + 1]['word']}'"))
    for i, w in enumerate(W):
        if w["end"] - w["start"] > LONG:
            out.append(window(w["start"] - 0.6, w["end"] + 0.6, f"#{i} '{w['word']}' esticada {w['start']:.2f}-{w['end']:.2f}"))
    run = []
    for i, w in enumerate(W + [dict(score=1)]):
        if w.get("score", 1) < 0.5:
            run.append(i); continue
        if len(run) >= 3:
            out.append(window(W[run[0]]["start"] - 0.8, W[run[-1]]["end"] + 0.8, f"notas baixas #{run[0]}-#{run[-1]}"))
        run = []
    t = max(0.0, END - 15)
    while t < END - 0.5:
        out.append(window(t, t + 3.0, "fim do arquivo"))
        t += 2.5
    return out


def kept():
    out = []
    for s in SEQ:
        a, b = s["w"]
        for i in range(a, b + 1):
            w, why = W[i], []
            if w["end"] - w["start"] > LONG:
                why.append(f"{w['end'] - w['start']:.2f} s")
            d = dips(i)
            if d:
                why.append(f"queda < {DIP:.0f} dB em {d}")
            if why:
                out.append(window(w["start"] - 0.6, w["end"] + 0.6, f"[{s['id']}] #{i} '{w['word']}' " + ", ".join(why)))
            if i < b:
                e, n = W[i]["end"], W[i + 1]["start"]
                v = voiced(e + 0.05, n - 0.05, 0.06, VOICE)
                if n - e > HOLE and v:
                    out.append(window(e - 0.6, n + 0.6, f"[{s['id']}] buraco de {n - e:.2f} s com voz {[(round(x, 2), round(y, 2)) for x, y in v]} "
                                                        f"entre #{i} '{W[i]['word']}' e #{i + 1} '{W[i + 1]['word']}'"))
    out = merge(out)
    for s in SEQ:                                        # fatias curtas sobre tudo o que fica: janela curta mostra a tomada que
        a, b = s["w"]                                    # a passada longa engole (6 s já deixaram passar uma)
        sp = [(p["a0"], p["a1"]) for p in J.PIECES if p["seg"] == s["id"]]
        t0, t1 = sp[0][0] - TM - 0.1, sp[-1][1] + TM + 0.1
        while True:
            e = t0 + TILE
            if e >= t1:                                  # a última fatia termina no fim do trecho, com o tamanho cheio
                t0, e = max(sp[0][0] - TM - 0.1, t1 - TILE), t1
            out.append(dict(t0=round(max(0.0, t0), 2), t1=round(min(END, e), 2), kind="tile",
                            why=[f"[{s['id']}] fatia"], seg=s["id"], w=[a, b]))
            if e >= t1:
                break
            t0 += TILE - 2 * TM - 0.2                   # os miolos se cruzam 0,2 s
    for s in SEQ:                                        # cada trecho mantido inteiro (≤ 28 s por janela)
        a, b = s["w"]
        i0 = a
        for i in range(a, b + 1):
            if i == b or W[i + 1]["end"] - W[i0]["start"] > 28:
                out.append(dict(t0=round(max(0.0, W[i0]["start"] - 1.0), 2), t1=round(min(END, W[i]["end"] + 1.0), 2), kind="span",
                                why=[f"[{s['id']}] #{i0}-#{i} {wtxt(i0, min(i, i0 + 7))}…"], seg=s["id"], w=[i0, i]))
                i0 = i + 1
    return out


# ------------------------------------------------------------------ repetições e bordas (sem GPU)
def repeats(tokens):
    """(posição, n, texto) de n-gramas (n = 1..8) ditos duas vezes seguidas"""
    out, seen = [], set()
    for n in range(8, 0, -1):
        for j in range(len(tokens) - 2 * n + 1):
            if tokens[j:j + n] == tokens[j + n:j + 2 * n] and all(tokens[j:j + n]) and not any(k in seen for k in range(j, j + 2 * n)):
                out.append((j, n, " ".join(tokens[j:j + n])))
                seen.update(range(j, j + 2 * n))
    return out


def kept_repeats():
    out = []
    idx = [i for s in SEQ for i in range(s["w"][0], s["w"][1] + 1)]
    seg = {i: s["id"] for s in SEQ for i in range(s["w"][0], s["w"][1] + 1)}
    for j, n, txt in repeats([norm(W[i]["word"]) for i in idx]):
        i0, i1 = idx[j], idx[j + 2 * n - 1]
        where = f"[{seg[i0]}]" if seg[i0] == seg[i1] else f"emenda [{seg[i0]}] → [{seg[i1]}]"
        out.append(dict(w=[i0, i1], t=round(W[i0]["start"], 2), text=txt, where=where,
                        msg=f"{where} '{txt}' duas vezes seguidas (#{i0}-#{i1} @{W[i0]['start']:.2f})"))
    return out


def peak(t0, t1):
    return float(A.db[A.fr(t0):max(A.fr(t1), A.fr(t0) + 1)].max())


def edges():
    P, out = J.PIECES, []
    for k, p in enumerate(P):
        cut_in = k == 0 or abs(p["a0"] - P[k - 1]["a1"]) > 1e-3
        cut_out = k == len(P) - 1 or abs(P[k + 1]["a0"] - p["a1"]) > 1e-3
        s = next(x for x in SEQ if x["id"] == p["seg"])
        ws = [i for i in range(s["w"][0], s["w"][1] + 1) if p["a0"] - 0.08 <= W[i]["start"] < p["a1"]]
        tag = f"pedaço {k} [{p['seg']}] base {p['t0']:.2f}"
        if cut_in:
            pi, po = peak(p["a0"], p["a0"] + 0.03), peak(p["a0"] - 0.03, p["a0"])
            if min(pi, po) > A.thr + 10:                 # voz dos dois lados: o corte atravessa a fala (uma plosiva logo depois
                out.append(dict(k=k, t=p["a0"], msg=f"{tag}: corte de entrada atravessa voz em {p['a0']:.3f} "   # de um silêncio não conta)
                                                    f"({po:.0f} dB antes, {pi:.0f} dB depois, limiar {A.thr:.0f})"))
            if ws:
                on = cut_audit.onset(A, W, ws[0])[1]
                v = voiced(p["a0"], on - 0.04, 0.02, VOICE)
                if v:
                    out.append(dict(k=k, t=p["a0"], msg=f"{tag}: voz antes de #{ws[0]} '{W[ws[0]]['word']}' em {[(round(x, 3), round(y, 3)) for x, y in v]} "
                                                        "(estalo ou fragmento da tomada anterior?)"))
        if cut_out:
            pi, po = peak(p["a1"] - 0.03, p["a1"]), peak(p["a1"], p["a1"] + 0.03)
            if min(pi, po) > A.thr + 10:
                out.append(dict(k=k, t=p["a1"], msg=f"{tag}: corte de saída atravessa voz em {p['a1']:.3f} "
                                                    f"({pi:.0f} dB antes, {po:.0f} dB depois, limiar {A.thr:.0f})"))
            if ws:
                off = cut_audit.offset(A, W, ws[-1])[1]
                v = voiced(off + 0.04, p["a1"], 0.02, VOICE)
                if v:
                    out.append(dict(k=k, t=p["a1"], msg=f"{tag}: voz depois de #{ws[-1]} '{W[ws[-1]]['word']}' em {[(round(x, 3), round(y, 3)) for x, y in v]} "
                                                        "(sobra da tomada seguinte?)"))
    return out


# ------------------------------------------------------------------ retranscrição e comparação
def retranscribe(wins):
    vetools.gpu_free_or_exit()
    tmp = OUT.with_name(OUT.stem + "_rt.json")
    nums = [f"{x:.2f}" for w in wins for x in (w["t0"], w["t1"])]
    t = time.time()
    print(f"retranscrevendo {len(wins)} janelas ({sum(w['t1'] - w['t0'] for w in wins):.0f} s de áudio)…", flush=True)
    r = subprocess.run([vetools.venv_python("whisperx-venv"), "-m", "common.retranscribe_window", JOB, str(WAV), *nums,
                        "--json", str(tmp)], env=vetools.whisper_env(), cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
        raise SystemExit("retranscribe_window falhou")
    print(f"   {time.time() - t:.0f} s")
    return json.load(open(tmp, encoding="utf-8"))


SHORT = 3                      # "e", "a", "eu", "é", "que", "pra": o Whisper põe e tira essas palavras entre duas passadas


def same(x, y):
    return x == y or difflib.SequenceMatcher(a=x, b=y).ratio() >= 0.5      # "tem"/"tenha", "pads"/"pés"


HINT = {"extra": "fala que o words.json não tem: tomada escondida ou gagueira",
        "missing": "a retranscrição não ouviu: palavra que não existe ou cortada",
        "swapped": "outra palavra: grafia ou palavra cortada",
        "repeat": "dito duas vezes seguidas"}


def light(ea, gb):
    """diferença leve: uma palavra curta a mais, a menos ou trocada"""
    return len(ea) <= 1 and len(gb) <= 1 and all(len(x) <= SHORT for x in ea + gb)


def compare(win, rt):
    m = TM if win["kind"] == "tile" else 0.3 if win["t1"] - win["t0"] >= 2.0 else 0.15   # a borda corta palavras: só o miolo
    c0, c1 = win["t0"] + m, win["t1"] - m
    keep = lambda t: c0 <= t <= c1
    if win["kind"] in ("span", "tile"):                      # só o que toca: dentro dos pedaços deste trecho
        a, b = win["w"]
        if win["kind"] == "span":
            c0, c1 = W[a]["start"] - 0.25, W[b]["end"] + 0.25
        exp = [(i, norm(W[i]["word"])) for i in range(a, b + 1) if c0 <= W[i]["start"] <= c1]
        spans = [(p["a0"] - 0.02, p["a1"]) for p in J.PIECES if p["seg"] == win["seg"]]
        keep = lambda t: c0 <= t <= c1 and any(x <= t < y for x, y in spans)
    else:
        exp = [(i, norm(w["word"])) for i, w in enumerate(W) if c0 <= w["start"] <= c1]
    exp = [(i, x) for i, x in exp if x]
    got = [(w["start"], norm(w["word"]), w["word"]) for w in rt["words"] if keep(w["start"]) and norm(w["word"])]
    ea, gb = [x for _, x in exp], [x for _, x, _ in got]
    issues = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ea, b=gb, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "replace" and (i2 - i1 == j2 - j1 and all(same(x, y) for x, y in zip(ea[i1:i2], gb[j1:j2]))
                                or difflib.SequenceMatcher(a="".join(ea[i1:i2]), b="".join(gb[j1:j2])).ratio() >= 0.7):
            continue                                             # grafia ("p2p" / "p 2 p", "firmware" / "firma é")
        t = got[j1][0] if j1 < len(got) else (W[exp[i1][0]]["start"] if i1 < len(exp) else win["t1"])
        issues.append(dict(op={"insert": "extra", "delete": "missing", "replace": "swapped"}[op], t=round(t, 2),
                           strong=not light(ea[i1:i2], gb[j1:j2]) and not (win["kind"] == "tile" and op == "delete" and i2 - i1 <= 2),
                           expected=" ".join(W[i]["word"] for i, _ in exp[i1:i2]), heard=" ".join(w for _, _, w in got[j1:j2]),
                           idx=[exp[i1][0], exp[i2 - 1][0]] if i2 > i1 else None))
    have = {txt for _, _, txt in repeats(ea)}
    for j, n, txt in repeats(gb):
        if txt not in have:
            issues.append(dict(op="repeat", t=round(got[j][0], 2), strong=True, expected="",
                               heard=" ".join(w for _, _, w in got[j:j + 2 * n]), idx=None))
    return issues


# ------------------------------------------------------------------ main
mode = "whole" if not SEQ else ("all" if "--all" in sys.argv else "kept")
wins = (whole_file() if mode != "kept" else []) + (kept() if SEQ else [])
wins = merge([w for w in wins if w["kind"] == "suspect"]) + [w for w in wins if w["kind"] != "suspect"]
rep = kept_repeats() if SEQ else []
edg = edges() if SEQ else []
print(f"== {JOB}: mode {mode}, limiar de silêncio {A.thr:.0f} dB, {len(W)} palavras"
      + (f", {len(SEQ)} trechos, {len(J.PIECES)} pedaços, {J.MAIN:.1f} s" if SEQ else ""))
print(f"\njanelas: {sum(w['kind'] == 'suspect' for w in wins)} suspeitas, {sum(w['kind'] == 'tile' for w in wins)} fatias de {TILE:.1f} s, "
      f"{sum(w['kind'] == 'span' for w in wins)} trechos inteiros")
for w in wins:
    if w["kind"] == "suspect":
        print(f"  {w['t0']:7.2f}-{w['t1']:7.2f}  " + " · ".join(w["why"]))
if SEQ:
    print(f"\nrepetições no texto mantido: {len(rep) or 'nenhuma'}")
    for r in rep:
        print("  !", r["msg"])
    print(f"\nbordas: {len(edg) or 'nenhum problema'}")
    for e in edg:
        print("  !", e["msg"])

if "--run" in sys.argv and wins:
    rts = retranscribe(wins)
    bad, light_diffs, seen = 0, [], set()
    print("\ncomparação com o words.json (só o que difere):")
    for w, rt in zip(wins, rts):
        w["heard"] = " ".join(x["word"] for x in rt["words"])
        w["diffs"] = compare(w, rt)
        new = []                                         # a mesma diferença vista por duas janelas que se cruzam: uma vez só
        for d in w["diffs"]:
            k = (d["op"], round(d["t"], 1), norm(d["heard"] + d["expected"]))
            if k not in seen:
                seen.add(k); new.append(d)
        strong = [d for d in new if d["strong"]]
        light_diffs += [d for d in new if not d["strong"]]
        if strong:
            bad += 1
            print(f"  {w['t0']:7.2f}-{w['t1']:7.2f} {w['kind']:8s} " + " · ".join(w["why"])[:110])
            for d in strong:
                print(f"       {d['op']:9s} @{d['t']:7.2f}  esperado: {d['expected'] or '-'}  |  ouvido: {d['heard'] or '-'}  ({HINT[d['op']]})")
    print(f"  {bad} de {len(wins)} janelas com diferença forte (confira cada uma)" if bad else
          "  nenhuma diferença forte: a transcrição bate em todas as janelas")
    if light_diffs:
        sig = {"extra": "+", "missing": "-", "swapped": "~"}
        print(f"  leves ({len(light_diffs)}: palavra curta que o Whisper põe e tira, ou 1-2 palavras perdidas numa fatia; olhe só se cair numa borda): "
              + ", ".join(f"@{d['t']:.2f} {sig[d['op']]}{d['heard'] or d['expected']}" for d in sorted(light_diffs, key=lambda d: d["t"])))
elif wins:
    print("\nargs para python -m common.retranscribe_window <job> transcript/audio.wav (ou rode com --run):")
    print("  " + " ".join(f"{w['t0']:.2f} {w['t1']:.2f}" for w in wins))

OUT.write_text(json.dumps(dict(job=JOB, mode=mode, threshold=round(float(A.thr), 1), windows=wins, repeats=rep, edges=edg),
                          ensure_ascii=False, indent=1), encoding="utf-8")
print("\n" + str(OUT.relative_to(ROOT) if OUT.is_relative_to(ROOT) else OUT))
