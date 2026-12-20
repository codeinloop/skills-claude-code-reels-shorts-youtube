#!/usr/bin/env python3
"""Stories do Instagram: só a fala, erros e repetições cortados, cor boa, 4K. Sem cartão, legenda, zoom, efeito ou música.

Tudo o que é editorial está em <job>/stories/cut.json (ver common/cut.py); este script não tem código por job.
Acima de max_len (padrão 59,5 s: um story toca 60 s) a entrega sai em partes, <slug>_stories_partN_4k.mp4, cortadas no
fim de frase mais perto do meio (split_after no cut.json manda); cada parte é masterizada sozinha.

uso (raiz do repo, python do venv do WhisperX):
    python -m common.cut <job> --cut stories bake | audit | parts | contact | frames
    python -m short.stories <job> base          pedaços 4K → build/_segs/cat.mov → entrega(s) (voz tratada, −14 LUFS)
    python -m common.verify_cut <job> --cut stories       (tem que bater palavra por palavra)
    python -m common.retake_scan <job> --cut stories --run
    python -m short.stories <job> snaps [t…]    frames da base → stories/snaps.jpg
    python -m short.stories <job> preview        540x960 ao lado de cada entrega
    python -m short.stories <job> publish [pasta]   copia entrega(s) e prévias (padrão: "publish" do cut.json) e
                                                     apaga as variantes velhas deste job lá (arquivo único ↔ partes)
"""
import pathlib, re, shutil, sys

from animation import hf
from common import vetools
from common.cut import Cut, master_mix


class Stories:
    def __init__(self, job, cut="stories"):
        self.C = C = Cut(job, cut)
        self.SLUG = C.SPEC.get("slug") or C.NAME.replace("-", "_")
        self.STEM = f"{self.SLUG}_stories"
        self.SEGS = C.BUILD / "_segs"
        n = C.NPARTS
        self.OUTS = [C.BUILD / (f"{self.STEM}_4k.mp4" if n == 1 else f"{self.STEM}_part{k + 1}_4k.mp4") for k in range(n)]
        self.PREVS = [o.with_name(o.name.replace("_4k.mp4", "_PREVIEW_540x960.mp4")) for o in self.OUTS]

    def variants(self, d):
        """entregas e prévias deste job numa pasta, inteiras ou em partes"""
        rx = re.compile(rf"{re.escape(self.STEM)}(_parte\d+)?_(4k|PREVIA_540x960)\.mp4")
        return [f for f in pathlib.Path(d).glob(f"{self.STEM}*.mp4") if rx.fullmatch(f.name)]

    def base(self):
        C = self.C
        if not C.GRADED or not C.GRADED.exists():
            sys.exit(f"falta {C.GRADED}: rode python -m common.cut {C.NAME} --cut stories bake")
        C.BUILD.mkdir(parents=True, exist_ok=True)
        C.base(self.SEGS)
        for k, (out, dur) in enumerate(zip(self.OUTS, C.LENS)):
            cat = self.SEGS / ("cat.mov" if C.NPARTS == 1 else f"cat_part{k + 1}.mov")
            master_mix(cat, out, dur, C.LUFS)
        for f in self.variants(C.BUILD):
            if f not in self.OUTS + self.PREVS:
                f.unlink(); print("apagada a variante velha", f.name)
        for o, n in zip(self.OUTS, C.LENS):
            print(o, f"{n:.2f} s")

    def snaps(self, tempos):
        tempos = tempos or [i * self.C.MAIN / 12 + 0.5 for i in range(12)]
        hf.contact_sheet(self.SEGS / "cat.mov", tempos, self.C.PROD / "snaps.jpg")

    def preview(self):
        for out, pv in zip(self.OUTS, self.PREVS):
            hf.preview(out, pv)

    def publish(self, dst=None):
        dst = pathlib.Path(dst or self.C.SPEC.get("publish") or "")
        if not str(dst) or str(dst) == ".":
            sys.exit('diga a pasta: python -m short.stories <job> publish <pasta> (ou "publish" no cut.json)')
        if str(dst).startswith("\\\\"):
            sys.exit("caminho de rede (\\\\servidor\\…): use uma letra de drive mapeada")
        dst.mkdir(parents=True, exist_ok=True)
        for f in self.OUTS + self.PREVS:
            if f.exists():
                shutil.copy(f, dst / f.name)
                print(dst / f.name)
        for f in self.variants(dst):
            if f.name not in {o.name for o in self.OUTS + self.PREVS}:
                f.unlink(); print("apagada a variante velha", f)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cut = sys.argv[sys.argv.index("--cut") + 1] if "--cut" in sys.argv else "stories"
    if "--cut" in sys.argv:
        args.remove(cut)
    if len(args) < 2:
        sys.exit(__doc__)
    S = Stories(args[0], cut)
    S.C.summary()
    cmd, rest = args[1], args[2:]
    if cmd == "base": S.base()
    elif cmd == "snaps": S.snaps([float(x) for x in ",".join(rest).split(",") if x])
    elif cmd == "preview": S.preview()
    elif cmd == "publish": S.publish(rest[0] if rest else None)
    else: sys.exit(__doc__)


if __name__ == "__main__":
    main()
