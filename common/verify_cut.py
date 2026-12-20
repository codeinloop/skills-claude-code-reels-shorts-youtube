#!/usr/bin/env python3
"""Confere um corte montado: re-transcreve a base do zero e compara palavra por palavra com o que devia ter ficado,
e mede o áudio da câmera em cada ponto de corte (voz forte ali = palavra cortada). Venv do WhisperX.

uso (raiz do repo):
    python -m common.verify_cut <job> [--cut reels] [--base reels/build/_segs/cat.mov]

--cut   a pasta do produto ou o cut.json, relativo ao job (padrão: o único */cut.json do job)
--base    a base montada desse corte, relativa ao job (padrão: <product>/build/_segs/cat.mov)
Sai com 1 se a transcrição não bater. Uma palavra trocada por grafia ("Cloud"/"Claude") aparece como diferença: leia.

Passar aqui não basta: o WhisperX joga fora uma tentativa repetida logo em seguida, e esta comparação, que usa o mesmo
modelo, concorda com ele. Rode também `python -m common.retake_scan <job> --cut ... --run`.
"""
import difflib, json, pathlib, sys

from common import vetools, whisper
from common.cut import Cut, normalize


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for o in ("--cut", "--base"):
        if o in sys.argv:
            args.remove(opt(o))
    if len(args) != 1:
        sys.exit(__doc__)
    job = args[0]
    C = Cut(job, opt("--cut"))
    cut = str(C.CUT.relative_to(C.JOB)).replace("\\", "/")
    base = C.JOB / opt("--base") if opt("--base") else C.BUILD / "_segs" / "cat.mov"
    if not base.exists():
        sys.exit(f"base não existe: {base} (rode o passo base do produto antes)")
    vetools.gpu_free_or_exit()

    want = [x for x in (normalize(w) for w in C.expected_text()) if x]
    out = base.parent / "_verify"
    out.mkdir(exist_ok=True)
    M = whisper.Models("pt")
    got_w = M.words(whisper.audio(base))
    got = [normalize(w["word"]) for w in got_w]
    (out / "base_words.json").write_text(json.dumps(got_w, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"== {C.NAME}: {len(want)} palavras esperadas, {len(got)} ouvidas na base ({base.name})")
    bad = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=want, b=got, autojunk=False).get_opcodes():
        if op != "equal":
            bad += 1
            t = got_w[j1]["start"] if j1 < len(got_w) else "fim"
            print(f"  {op:8s} esperado {' '.join(want[i1:i2]) or '-':40s} ouvido {' '.join(got[j1:j2]) or '-':30s} @base {t}")
    print("  transcrição bate com o roteiro" if not bad else f"  {bad} diferença(s)")

    A = C.A          # energia no ponto de corte, no áudio original da câmera
    P = C.PIECES
    for k, p in enumerate(P):
        for tag, t in (("início", p["a0"]), ("fim", p["a1"])):
            # emenda contínua (o pedaço seguinte começa onde este termina no bruto): não é corte, a fala segue
            if (tag == "fim" and k + 1 < len(P) and abs(P[k + 1]["a0"] - t) < 0.5 / C.FPS) or \
               (tag == "início" and k > 0 and abs(P[k - 1]["a1"] - t) < 0.5 / C.FPS):
                continue
            db = max(A.db[A.fr(t) - 1], A.db[A.fr(t)])
            if db > A.thr + 12:
                print(f"  ! pedaço {k} ({p['seg']}) {tag} @{t:.2f}s cai em voz ({db:.0f} dB, limiar {A.thr:.0f})")
    (out / "result.json").write_text(json.dumps(dict(cut=cut, base=str(base.relative_to(C.JOB)).replace("\\", "/"),
                                                        expected=len(want), heard=len(got), diffs=bad,
                                                        base_mtime=base.stat().st_mtime), indent=1), encoding="utf-8")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
