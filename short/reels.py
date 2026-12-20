#!/usr/bin/env python3
"""Reels / TikTok / Shorts 9:16 em 4K: a fala cortada (cut.json do produto) com legenda palavra a palavra, zoom alternado
a cada corte e cartões animados (painel, pílula, texto grande, comparação, pergunta da caixinha, tela gravada, CTA), tudo
nas cores e fontes do tema. Os efeitos de cada vídeo ficam em <job>/reels/effects.py (modelo em short/job_templates/reels/):
uma função events(J) que põe os tipos de evento do template nas palavras (J.at(i), J.end("id")), mais as correções e as
palavras-chave da legenda.

Regra de layout (e o template confere): NADA no rosto, NADA fora da margem de segurança. Os eventos não têm y: `face`
rastreia a cabeça na base e o template ancora cada cartão na faixa abaixo do queixo, acima da legenda (y 1350), dentro da
coluna segura x 70–930 / y 240–1440 (a mais restrita entre Reels e TikTok: barra de cima, legenda + @ embaixo, botões à
direita). Se o cartão não cabe, a câmera sobe o necessário (até J.DMAX px) com a cor de fundo por baixo. `check` (que o
render roda antes) bloqueia uma composição com cartão no rosto ou fora da margem.

uso (raiz do repo, python do venv do WhisperX):
    python -m short.reels <job> plan | script | audit       (o corte e os eventos; script = palavras com o tempo na base)
    python -m short.reels <job> base     pedaços 4K + voz tratada + trilha do tema (opcional) → build/comp/assets/base.mp4
    python -m common.verify_cut <job> --cut reels           (palavra por palavra; e retake_scan --cut reels --run)
    python -m short.reels <job> face     cabeça na base → reels/face.json (+ reels/face_sheet.jpg para conferir no olho)
    python -m short.reels <job> comp | check | snapshot t1,t2…   (frames da composição sem renderizar)
    python -m short.reels <job> render [--draft]                 (4K 2160x3840 + master; --draft = 1080x1920)
    python -m short.reels <job> snaps [t…] | preview | publish <pasta>
4K com HyperFrames: composição 1080x1920 CSS renderizada em portrait-4k; ver animation/hf.py (disco, memória, GPU).
"""
import importlib.util, json, math, os, pathlib, re, shutil, subprocess, sys

from animation import hf, sounds, theme
from common import vetools
from common.cut import Cut, master_mix

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE / "reels_template.html"
CAP_Y = 1350                     # topo da legenda: uma linha, base ≈1420 < 1440
CTA_IN = 0.2                     # a pílula entra 0,2 s depois do som dela


class Reels:
    def __init__(self, job, cut="reels"):
        self.C = C = Cut(job, cut)
        self.NAME, self.JOB, self.HERE = C.NAME, C.JOB, C.PROD
        self.T = theme.load(C.SPEC.get("theme"), job=C.JOB)
        self.S = sounds.Sounds(self.T)
        self.SLUG = C.SPEC.get("slug") or C.NAME.replace("-", "_")
        self.BUILD = C.BUILD
        self.COMP = self.BUILD / "comp"
        self.SEGS = self.BUILD / "_segs"
        self.FACEJSON = self.HERE / "face.json"
        self.OUT = self.BUILD / f"{self.SLUG}_reels_4k.mp4"
        self.DRAFT = self.BUILD / f"{self.SLUG}_reels_DRAFT_1080.mp4"
        self.PREVIEW = self.BUILD / f"{self.SLUG}_reels_PREVIEW_540x960.mp4"
        # o vídeo inteiro é um arquivo só (sem partes)
        if C.SPLITS:
            C.PIECES, C.SEGS, C.MAIN = C.plan()
            C.SEG = {s["id"]: s for s in C.SEGS}
        self.SEQ, self.WORDS, self.A = C.SEQ, C.WORDS, C.A
        self.PIECES, self.MAIN, self.SEG = C.PIECES, C.MAIN, C.SEG
        self.at, self.wend, self.start, self.end, self.otime, self.oend = C.at, C.wend, C.start, C.end, C.otime, C.oend
        self.FIX, self.KEY, self.QUESTION = {}, set(), ""
        self.MEDIA = []
        self.FILL = False                # True: a faixa que a câmera erguida deixa embaixo mostra a câmera desfocada
        self.DMAX = 330                  # o máximo que a câmera sobe por um cartão (px do quadro 1920)
        self.events_fn = lambda J: []
        ef = self.HERE / "effects.py"
        if ef.exists():
            spec = importlib.util.spec_from_file_location(f"efeitos_{self.SLUG}", ef)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            self.FIX = {int(k): v for k, v in getattr(m, "FIX", {}).items()}
            self.KEY = set(getattr(m, "KEY", set()))
            self.QUESTION = getattr(m, "QUESTION", "")
            self.DMAX = getattr(m, "DMAX", self.DMAX)
            self.FILL = getattr(m, "FILL", self.FILL)
            self.events_fn = getattr(m, "events", self.events_fn)

    # ------------------------------------------------------------ eventos com mídia ou texto digitado
    def ask(self, first, last, text=None, title="VOCÊ PERGUNTOU", until=None):
        """o cartão da pergunta: aparece logo antes de ele começar a ler, digita o texto do seguidor enquanto ele lê
        (um som de tecla por palavra), fica até `until` (padrão: o fim do trecho de `last`)"""
        text = text or self.QUESTION
        t0, t1 = self.at(first, 0.05), self.wend(last, -0.15)
        seg = next(s["id"] for s in self.SEQ if "w" in s and s["w"][0] <= last <= s["w"][1])
        until = until or self.end(seg, 0.1)
        keys, pos = [], 0
        for w in text.split(" "):
            keys.append(round(t0 + (t1 - t0) * pos / len(text), 3))
            pos += len(w) + 1
        t = max(0.0, t0 - 0.35)
        return dict(k="ask", t=t, d=round(until - t, 3), title=title, text=text, t0=t0, t1=t1, keys=keys, nocap=True)

    def _shots(self, shots, t1):
        out = []
        for k, s in enumerate(shots):
            f = pathlib.Path(s["src"])
            f = f if f.is_absolute() else self.JOB / f
            p = vetools.probe(f)
            end = shots[k + 1]["at"] + 0.2 if k + 1 < len(shots) else t1
            n = len(self.MEDIA)
            off = max(0.0, s.get("off", 0.0))
            pre = min(0.1, off) if k else 0.0          # o plano que entra já roda sob a transição
            self.MEDIA.append(dict(id=f"mv{n}", file=f, start=round(s["at"] - pre, 3), dur=round(end - s["at"] + pre, 3), off=round(off - pre, 3)))
            out.append(dict(t=round(s["at"], 3), id=f"mv{n}", sw=p["w"], sh=p["h"], crop=s.get("crop"), label=s.get("label"), phone=bool(s.get("phone"))))
        return out

    def media(self, t0, t1, shots, w=708, h=398, name="", lift=0):
        """cartão de tela: gravações (MP4 sem áudio) uma por vez num painel abaixo do queixo. shots: dicts com at (tempo na
        base em que o plano começa), src (arquivo, relativo ao job), off (segundo do arquivo em `at`), crop (x, y, w, h em
        px da fonte), label (etiqueta), phone (cantos de celular). Cada plano toca até o próximo começar."""
        return dict(k="media", t=round(t0, 3), d=round(t1 - t0, 3), w=w, h=h, name=name, lift=lift, shots=self._shots(shots, t1))

    def full(self, t0, t1, panes):
        """tela cheia: a câmera some (a voz segue) e as gravações ocupam a zona segura em painéis. panes: dicts com x, y, w, h
        (px do quadro 1080x1920, dentro de x 70-930 / y 240-1440), t0/t1 opcionais e shots (como em media()). Para demo
        de app/tela, prefira isto a um cartão pequeno sob o queixo."""
        out = []
        for p in panes:
            a, b = p.get("t0", t0), p.get("t1", t1)
            out.append(dict(x=p["x"], y=p["y"], w=p["w"], h=p["h"], t=round(a, 3), d=round(b - a, 3), shots=self._shots(p["shots"], b)))
        return dict(k="full", t=round(t0, 3), d=round(t1 - t0, 3), panes=out)

    # ------------------------------------------------------------ base
    def base(self):
        C = self.C
        if not C.GRADED or not C.GRADED.exists():
            sys.exit(f"falta {C.GRADED}: rode python -m common.cut {self.NAME} --cut {C.PROD.name} bake")
        C.base(self.SEGS, size=(2160, 3840))
        (self.COMP / "assets").mkdir(parents=True, exist_ok=True)
        master_mix(self.SEGS / "cat.mov", self.COMP / "assets" / "base.mp4", self.MAIN, C.LUFS, music=self.T.music(),
                   music_gain=self.T.D.get("music_gain", 0.15))

    # ------------------------------------------------------------ rosto (zona proibida)
    def face(self):
        base = self.COMP / "assets" / "base.mp4"
        if not base.exists():
            sys.exit("rode base antes de face")
        env = {k: v for k, v in os.environ.items() if k not in ("__PYVENV_LAUNCHER__", "PYTHONHOME", "VIRTUAL_ENV")}
        env["PYTHONPATH"] = str(vetools.ROOT)
        vetools.run([vetools.cv2_python(), "-m", "common.face_track", base, self.FACEJSON, "--sheet", self.HERE / "face_sheet.jpg"],
                    env=env, cwd=str(vetools.ROOT))

    def face_series(self):
        """linha do queixo no tempo: por amostra o fundo da caixa da cabeça, sem os falsos positivos (mão, estampa da camisa),
        buracos com o percentil 99, e o máximo em ±0,5 s (ele se mexe)"""
        import numpy as np
        F = json.load(open(self.FACEJSON, encoding="utf-8"))
        dt = 1 / F["fps"]
        H = [h for h in F["heads"] if h[1] is not None]
        if not H:
            sys.exit(f"nenhum rosto achado em {self.FACEJSON}: confira face_sheet.jpg")
        T = np.array([h[0] for h in H])
        B = np.array([h[1:] for h in H])
        w, cx, cy = B[:, 2] - B[:, 0], (B[:, 0] + B[:, 2]) / 2, (B[:, 1] + B[:, 3]) / 2
        ok = (abs(w / np.median(w) - 1) < 0.3) & (abs(cx - np.median(cx)) < 200) & (abs(cy - np.median(cy)) < 200)
        o = float(np.percentile(B[ok, 3], 99))
        n = int(self.MAIN / dt) + 2
        ser = np.full(n, o)
        for t, c in zip(T[ok], B[ok, 3]):
            if int(round(t / dt)) < n:
                ser[int(round(t / dt))] = c
        r = int(round(0.5 / dt))
        mx = np.array([ser[max(0, i - r):i + r + 1].max() for i in range(n)])
        mx = mx + np.maximum(0, mx - o) * 0.15        # os zooms escalam em volta de (cx, o): queixo abaixo de o desce um pouco
        return dict(dt=dt, chin=[round(float(c), 1) for c in mx], o=round(o, 1), cx=round(float(np.median(cx[ok])), 1))

    def lift0(self, caps, F):
        """câmera erguida o vídeo inteiro: quando o queixo fica abaixo da linha da legenda mesmo sem cartão (enquadramento
        mais baixo), toda legenda cairia no rosto"""
        c, dt = F["chin"], F["dt"]
        need = 0.0
        for g in caps:
            a, b = max(0, math.floor(g["t"] / dt)), min(len(c) - 1, math.ceil(g["e"] / dt))
            need = max(need, max(c[a:b + 1] or [F["o"]]) + 28 - CAP_Y)
        return int(math.ceil(need)) + 2 if need > 0 else 0

    # ------------------------------------------------------------ composição
    def captions(self):
        groups, cur = [], []
        for s in self.SEQ:
            if "w" not in s or s.get("cap") is False:
                continue
            for i in range(s["w"][0], s["w"][1] + 1):
                t = self.otime(i)
                if t is None:
                    continue
                raw = self.FIX.get(i, self.WORDS[i]["word"])
                txt = raw.rstrip(".,…;:").replace("...", "")
                if not txt:
                    continue
                nchar = sum(len(w["w"]) for w in cur) + len(txt)
                if cur and (len(cur) >= 3 or nchar > 16 or t - cur[-1]["e"] > 0.35):
                    groups.append(cur); cur = []
                core = re.sub(r"[?!,.]", "", txt.lower())
                cur.append(dict(w=txt, t=t, e=self.oend(i), k=core in self.KEY))
                if raw.endswith((".", ",", "?", "!", "…")):
                    groups.append(cur); cur = []
            if cur:
                groups.append(cur); cur = []
        out = [dict(t=max(0.0, g[0]["t"] - 0.04), e=g[-1]["e"] + 0.12, words=g) for g in groups]
        for a, b in zip(out, out[1:]):
            a["e"] = round(min(a["e"], b["t"] - 0.02), 3)
        if out:
            out[-1]["e"] = round(min(out[-1]["e"], self.MAIN), 3)
        return out

    def shots(self):
        """zoom alternado por PLANO: pedaços contínuos no arquivo da câmera são um plano só (sem corte visível, sem pulo de
        zoom); o zoom alterna 1,0 / 1,1 a cada corte de verdade, com um avanço lento dentro do plano"""
        out, z = [], 0
        for k, p in enumerate(self.PIECES):
            dur = round(p["a1"] - p["a0"], 4)
            if k and self.PIECES[k - 1]["a1"] == p["a0"]:
                out[-1]["d"] = round(out[-1]["d"] + dur, 4)
                continue
            out.append(dict(k="jump", t=p["t0"], d=dur, lvl=z % 2, drift=0.025))
            z += 1
        return out

    def sounds(self, ev):
        S, out, nk = self.S, [], 0
        for e in ev:
            k, t = e["k"], e["t"]
            if k == "ask":
                out += [("glitch", t, -24), ("whoosh", t, -20), ("pop", t + 0.45, -22)]
                out += [(S.keystroke(nk + j), wt, -17) for j, wt in enumerate(e["keys"])]
                nk += len(e["keys"])
            elif k == "lower":
                out += [("whoosh2", t, -20), ("pop", e["dec"], -22)]
            elif k == "panel":
                out += [("whoosh", t, -22)] + [(S.keystroke(nk + j), r["t"] + 0.05, -16) for j, r in enumerate(e["rows"])]
                out += [("pop", r["t"], -24) for r in e["rows"]]
                nk += len(e["rows"])
                if e.get("hit"):
                    out += [("chime", e["hit"], -24)]
            elif k == "vs":
                out += [("whoosh", t, -22), ("pop", e["a"]["t"], -21), ("pop", e["b"]["t"], -21)]
                if e.get("win"):
                    out += [("click", e["win"], -19), ("sparkle", e["win"] + 0.03, -25)]
            elif k == "bpill":
                out += [(e["snd"], t - CTA_IN, -14)] if e.get("snd") else [("pop", t, -20), ("whoosh", t - 0.05, -25)]
                out += [("click", h, -19) for h in e.get("hits", [])]
            elif k == "big":
                out += [("whoosh", t - 0.08, -21)]
                for j, ln in enumerate(e["lines"]):
                    out += [("impact" if j == 0 else "impact2", ln["t"], -18 if j == 0 else -15), (S.keystroke(nk + j), ln["t"] + 0.2, -16)]
                nk += len(e["lines"])
                out += [("glitch3", e["lines"][-1]["t"], -23)]
            elif k == "mline":
                out += [("pop", t, -24)]
            elif k == "cta":
                out += [("pop", t, -18), ("pop", e["arrow"], -23)]
                if e.get("note"):
                    out += [("notif", e["note"], -23)]
            elif k == "full":
                out += [("whoosh2", t, -24)] + [("whoosh", p["t"], -23) for p in e["panes"]]
                out += [("clicks", sh["t"], -23) for p in e["panes"] for sh in p["shots"][1:]]
            elif k == "media":
                out += [("whoosh", t, -22)] + [("clicks", sh["t"], -22) for sh in e["shots"][1:]]
        return sorted(out, key=lambda x: x[1])

    def comp(self):
        C = self.COMP
        if not (C / "assets" / "base.mp4").exists():
            sys.exit("rode base antes de comp")
        hf.prepare(C)
        self.T.copy_fonts(C / "assets" / "fonts")
        self.MEDIA = []
        ev = self.events_fn(self)
        (C / "assets" / "media").mkdir(exist_ok=True)
        media = ""
        for i, m in enumerate(self.MEDIA):
            dst = C / "assets" / "media" / m["file"].name
            if not dst.exists() or dst.stat().st_mtime < m["file"].stat().st_mtime:
                shutil.copy2(m["file"], dst)
            media += (f'<video id="{m["id"]}" class="clip" src="assets/media/{m["file"].name}" muted playsinline data-start="{m["start"]:.3f}" '
                      f'data-duration="{m["dur"]:.3f}" data-media-start="{m["off"]:.3f}" data-track-index="{2000 + i}"></video>')
        caps = self.captions()          # o template esconde os grupos que começam dentro de um evento com nocap
        ev = ev + self.shots()
        audio = self.S.audio_tags(C, self.sounds(ev), self.MAIN)
        if not self.FACEJSON.exists():
            self.face()
        F = self.face_series()
        lift0 = self.lift0(caps, F)
        if lift0 > self.DMAX:
            sys.exit(f"a legenda só sai do rosto com a câmera {lift0} px acima: ponha DMAX = {lift0 + 20} no effects.py")
        tm = dict(name=self.T.NAME, brand=self.T.BRAND, handle=self.T.HANDLE, colors=self.T.CORES)
        html = TEMPLATE.read_text(encoding="utf-8")
        html = (html.replace("__THEME_CSS__", self.T.css()).replace("__THEME__", json.dumps(tm, ensure_ascii=False))
                    .replace("__TOTAL__", str(self.MAIN)).replace("__MAIN__", str(self.MAIN)).replace("__CAPY__", str(CAP_Y))
                    .replace("__DMAX__", str(self.DMAX)).replace("__LIFT0__", str(lift0))
                    .replace("__FACE__", json.dumps(F)).replace("__MEDIA__", media)
                    .replace("__ROOTCLS__", "fill" if self.FILL else "")
                    .replace("__BGFILL__", f'<div id="bgfill"><video id="basebg" class="clip" src="assets/base.mp4" muted playsinline data-start="0" data-duration="{self.MAIN}" data-track-index="1"></video></div>' if self.FILL else "")
                    .replace("__AUDIO__", audio).replace("__EVENTS__", json.dumps(ev, ensure_ascii=False))
                    .replace("__CAPS__", json.dumps(caps, ensure_ascii=False)))
        (C / "index.html").write_text(html, encoding="utf-8")
        print(C / "index.html", f"{self.MAIN} s ·", len(ev), "eventos ·", len(caps), "legendas ·", audio.count("<audio"), "sons ·",
              f"tema {self.T.NAME} · câmera base -{lift0} px, máx -{self.DMAX} px")

    def check(self):
        hf.check(self.COMP)
        print(f"{self.NAME}: layout ok (rosto livre, tudo dentro da margem)")

    def render(self, draft=False):
        self.check()
        out = hf.render(self.COMP, self.DRAFT if draft else self.OUT, vertical=True, draft=draft, check_before=False)
        if not draft:
            hf.master(out, self.C.LUFS)

    # ------------------------------------------------------------ conferência e entrega
    def plan(self):
        for p in self.PIECES:
            print(p)
        for e in self.events_fn(self):
            print(e)

    def snaps(self, tempos):
        src = self.OUT if self.OUT.exists() and "--draft" not in sys.argv else self.DRAFT
        tempos = tempos or [i * self.MAIN / 24 + 0.4 for i in range(24)]
        hf.contact_sheet(src, tempos, self.HERE / "snaps.jpg")

    def preview(self):
        hf.preview(self.OUT if self.OUT.exists() else self.DRAFT, self.PREVIEW)

    def publish(self, dst=None):
        dst = pathlib.Path(dst or self.C.SPEC.get("publish") or "")
        if not str(dst) or str(dst) == ".":
            sys.exit("diga a pasta: python -m short.reels <job> publish <pasta>")
        dst.mkdir(parents=True, exist_ok=True)
        for f in [self.OUT, self.PREVIEW] + sorted(self.HERE.glob("*_POST.txt")) + sorted(self.HERE.glob("capa*/*.png")):
            if f.exists():
                shutil.copy(f, dst / f.name)
                print(dst / f.name)

    def main(self, argv):
        args = [a for a in argv if not a.startswith("--")]
        cmd, rest = (args[0] if args else "plan"), args[1:]
        print(f"{self.NAME}: {self.MAIN:.2f} s ·", len(self.PIECES), "pedaços ·", len(self.shots()), "planos")
        if cmd == "plan": self.plan()
        elif cmd == "script": self.C.script()
        elif cmd == "audit": self.C.audit()
        elif cmd == "base": self.base()
        elif cmd == "face": self.face()
        elif cmd == "comp": self.comp()
        elif cmd == "check": self.check()
        elif cmd == "snapshot": hf.snapshot(self.COMP, [float(x) for x in ",".join(rest).split(",") if x], self.HERE / "snapshot")
        elif cmd == "render": self.render(draft="--draft" in argv)
        elif cmd == "master": hf.master(self.OUT, self.C.LUFS)
        elif cmd == "snaps": self.snaps([float(x) for x in ",".join(rest).split(",") if x])
        elif cmd == "preview": self.preview()
        elif cmd == "publish": self.publish(rest[0] if rest else None)
        else: sys.exit(__doc__)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cut = sys.argv[sys.argv.index("--cut") + 1] if "--cut" in sys.argv else "reels"
    if "--cut" in sys.argv:
        args.remove(cut)
    if not args:
        sys.exit(__doc__)
    Reels(args[0], cut).main([a for a in sys.argv[1:] if a not in (args[0], cut, "--cut")])


if __name__ == "__main__":
    main()
