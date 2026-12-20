#!/usr/bin/env python3
"""Vídeo longo 16:9 em 4K, do corte à entrega, sem editor: ffmpeg + HyperFrames (animações de apoio) + numpy (mix).

uso (raiz do repo, python do venv do WhisperX):
    python -m long.assemble <job> [--cut longo] <comando> [nomes...]

comandos, na ordem
  plan            cut.json → trechos (common.cut) + clipes → build/plan.json, plan.txt (o roteiro com tempos)
  audit           avisos do cut_audit em cada entrada (palavra esticada, voz que nenhuma palavra explica)
  script          as palavras mantidas com o tempo de cada uma no vídeo (para escrever SUPPORT no assembly.py)
  faces           rosto em cada pedaço da câmera → build/faces.json (zoom, PIP e área livre das animações)
  base [ids]      pedaços em 4K (layouts cam / scr / deck / phone / dphone / clip) → build/base.mov e
                  build/_segs/cat.mov (só a fala: é o que `python -m common.verify_cut <job> --cut longo` confere)
  sheet           um quadro por pedaço da base → build/sheet_pieces.jpg
  gfx [nomes]     cartões, animações de tela cheia e de apoio (HyperFrames) → build/gfx/*.mp4|mov (só o que mudou)
  check           valida as composições (layout fora da área livre bloqueia, como no render)
  final           base + animações (por blocos de ~1 min) + mix (voz, efeitos, trilha do tema) → final/<slug>_4k.mp4
  subs            legenda .srt e capítulos (final/)
  folha [t,...]   folha de contato da entrega (padrão: o meio de cada pedaço e de cada animação)
  preview         prévia 1280x720 da entrega
  otio            build/cuts.json para long/build_otio.py (caminho opcional: abrir o corte num editor)

GPU (render NVENC, HyperFrames): rode base, gfx e final por `python -m common.gpu_lock --name <quem> -- <comando>`
quando outra sessão pode estar usando a GPU (WhisperX ao lado de um render trava uma GPU de consumo).

Onde fica cada decisão
  long/cut.json     o corte (common.cut): seq de faixas de palavras; por entrada, além de w/gap/start/end/tail:
                       layout   cam (câmera cheia, zoom alternado nos cortes) | scr (gravação de tela + PIP redondo)
                                | deck (slide/tela à esquerda + câmera em cartão) | phone (câmera + celular à direita)
                                | dphone (slide + celular)
                       zoom     zoom fixo na câmera (1.38 = soco); sem ele, 1.0 e ZOOM alternam a cada corte
                       source   nome em SOURCES (padrão "screen"), view  nome em VIEWS (recorte da fonte)
                       phone_source  fonte do celular (phone/dphone); phone_view  recorte dele
                       pip      br | tr | bl | tl | none (padrão: o canto com menos conteúdo na tela)
                       section  rótulo da seção em cima do slide (deck)
                       anim     animação de tela cheia que cobre a entrada inteira (ANIM no assembly.py)
                  e "clips": [{"id": "card1", "before": "e09", "card": "part1"},
                              {"id": "bumper", "after": "e02", "file": "media/bumper.mp4"}]
                  (os clipes ficam fora do seq para o verify_cut e o retake_scan só verem a fala)
  long/assembly.py    o que só código expressa: VIEWS, SOURCES, CARDS, SUPPORT, ANIM, CHAPTERS, CAPTIONS, HUD ...
Tema (cores, fontes, trilha): animation.theme do job (job.json "theme"). Sons: animation.sounds.
"""
import hashlib, importlib.util, json, math, os, pathlib, re, shutil, subprocess, sys, types, wave

from common import cut_audit, vetools
from common.cut import VOICE, Cut
from common.vetools import FF, run

OW, OH = 3840, 2160
LEAD = 0.01
CHUNK = 55.0                               # blocos do final (s): cortados em começos de pedaço
# layouts (px do quadro 4K)
PIP, PIP_M, PIP_B = 640, 70, 40            # diâmetro do PIP, margem, borda do anel + sombra
SLIDE = (110, 315, 2720, 1530)             # slide do deck
CARD = (2900, 315, 830, 1530)              # câmera em cartão no deck
RAD = 34
CAM_CH = 1650                              # altura da janela da câmera no cartão (zoom 1.0)
PH_SW, PH_SH, PH_BZ, PH_PAD = 830, 1799, 24, 90
PH_POS = (2876, 162)                       # canto da tela do celular
HUD_AT = (110, 96)
POP_AREA = [160, 780, 1600, 250]           # canvas 1920x1080: faixa de baixo, abaixo do queixo num enquadramento normal
CAM_LAYS = ("cam", "scr", "deck", "phone")

DEFAULT = dict(VIEWS={}, SOURCES={}, ZOOM=1.12, CARDS={}, SUPPORT=[], ANIM={}, SCENES_JS=[], CHAPTERS=[], HUD=True,
              CAPTIONS={}, PIECE_FIX={}, MUSIC=None, MUSIC_GAIN=None, SLUG=None, DEFAULT_FACE=(1920, 900, 420),
              SOUND_SWITCH=("whoosh", -24), SOUND_CARD=(("whoosh2", -0.08, -21), ("typing", 0.8, -30)))


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def ffr(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"ffmpeg falhou:\n{' '.join(str(c) for c in cmd)[:1500]}\n{r.stderr[-3000:]}")
    return r


def vtrim(nf, fps, pad=0):
    """quadros exatos: fps fixo, começa no 0, completa clonando o último quadro e corta em nf"""
    return (f"fps={fps},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={pad + 0.5:.2f},trim=end_frame={nf},"
            f"setpts=PTS-STARTPTS")


def fit(w, h):
    return f"scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"


class Job:
    def __init__(self, job, cut="long"):
        self.J = vetools.job_dir(job)
        cf = self.J / cut
        self.CUTF = cf / "cut.json" if cf.is_dir() or not cf.suffix else cf
        if not self.CUTF.exists():
            sys.exit(f"não existe {self.CUTF} (crie com python -m common.new_job {self.J.name} <bruto> --product longo)")
        self.PROD = self.CUTF.parent
        self.BUILD = self.PROD / "build"
        self.FIN = self.PROD / "final"          # só entregas
        self.TMP = self.PROD / "build" / "final"  # blocos, voz/efeitos/mix, vídeo sem áudio
        self.SPEC = json.load(open(self.CUTF, encoding="utf-8"))
        self.C = Cut(self.J.name, str(self.CUTF.relative_to(self.J)))
        self.FPS = self.C.FPS
        self.CAM = self.C.GRADED
        if not self.CAM or not self.CAM.exists():
            sys.exit(f"câmera não existe: {self.CAM} (bruto em log? rode o bake: lut no cut.json)")
        pc = vetools.probe(self.CAM)
        self.CW, self.CH = pc["w"], pc["h"]
        self.CFG = self._config()
        from animation import theme
        self.T = theme.load(job=self.J.name)
        self.SLUG = self.CFG.SLUG or self.SPEC.get("slug") or self.J.name.replace("-", "_")

    def _config(self):
        f = self.PROD / "assembly.py"
        cfg = types.SimpleNamespace(**DEFAULT)
        if f.exists():
            spec = importlib.util.spec_from_file_location(f"montagem_{self.J.name.replace('-', '_')}", f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            for k in DEFAULT:
                if hasattr(m, k):
                    setattr(cfg, k, getattr(m, k))
        if "screen" not in cfg.SOURCES:                     # gravação de tela sincronizada por long/sync_screen.py
            ss = self.J / "transcript" / "screen_sync.json"
            if ss.exists():
                s = json.load(open(ss, encoding="utf-8"))
                cfg.SOURCES = dict(cfg.SOURCES, screen=dict(file=s["screen"], offset=s["screen_offset_s"]))
        return cfg

    # ------------------------------------------------------------ plano
    def plan(self, save=True):
        C, CFG = self.C, self.CFG
        clips = self.SPEC.get("clips", [])
        ids = {s["id"] for s in C.SEQ}
        before, after = {}, {}
        for c in clips:
            target = c.get("before") or c.get("after")
            if target not in ids:
                sys.exit(f"clipe {c['id']}: entrada {target!r} não está no seq")
            (before if c.get("before") else after).setdefault(target, []).append(c)
        P, f, zflip = [], 0, 0

        def clip(c):
            nonlocal f
            if c.get("card"):
                if c["card"] not in CFG.CARDS:
                    sys.exit(f"clipe {c['id']}: cartão {c['card']!r} não está em CARDS (assembly.py)")
                dur, src = CFG.CARDS[c["card"]].get("dur", 2.6), None
            else:
                src = self.J / c["file"]
                if not src.exists():
                    sys.exit(f"clipe {c['id']}: {src} não existe")
                dur = c.get("dur") or vetools.dur(src)
            nf = round(dur * self.FPS)
            P.append(dict(id=c["id"], seg=c["id"], lay="clip", card=c.get("card"), src=str(src) if src else None,
                          nf=nf, f0=f, t0=round(f / self.FPS, 4)))
            f += nf

        for s in C.SEQ:
            for c in before.get(s["id"], []):
                clip(c)
            lay = s.get("layout", "cam")
            if lay not in ("cam", "scr", "deck", "phone", "dphone"):
                sys.exit(f"{s['id']}: layout {lay!r} não existe (cam, scr, deck, phone, dphone)")
            for k, p in enumerate([p for p in C.PIECES if p["seg"] == s["id"]]):
                nf = round((p["a1"] - p["a0"]) * self.FPS)
                z = s.get("zoom")
                if z is None and lay == "cam":
                    z = CFG.ZOOM if zflip % 2 else 1.0
                    zflip += 1
                pc = dict(id=f'{s["id"]}.{k}', seg=s["id"], lay=lay, a0=p["a0"], a1=p["a1"], nf=nf, f0=f,
                          t0=round(f / self.FPS, 4), zoom=z or 1.0)
                for key in ("source", "view", "phone_source", "phone_view", "pip", "section", "anim"):
                    if s.get(key) is not None:
                        pc[key] = s[key]
                if pc["id"] in CFG.PIECE_FIX:
                    a_esp, switch = CFG.PIECE_FIX[pc["id"]]
                    if abs(pc["a0"] - a_esp) > 0.3:
                        sys.exit(f"PIECE_FIX {pc['id']}: começa em {pc['a0']}, esperado {a_esp} (o corte mudou: revise)")
                    pc.update(switch)
                P.append(pc)
                f += nf
            for c in after.get(s["id"], []):
                clip(c)
        self.P, self.NF, self.TOTAL = P, f, round(f / self.FPS, 4)
        self.SEGT = {}
        for p in P:
            a, b = self.SEGT.get(p["seg"], (p["t0"], 0))
            self.SEGT[p["seg"]] = (a, round(p["t0"] + p["nf"] / self.FPS, 4))
        self.seg_of = {i: s["id"] for s in C.SEQ if "w" in s for i in range(s["w"][0], s["w"][1] + 1)}
        self.WB = [dict(i=i, word=C.WORDS[i]["word"], t=self.wt(i), e=self.we(i), seg=self.seg_of[i])
                   for i in C.kept() if self.wt(i) is not None]
        if save:
            self.BUILD.mkdir(parents=True, exist_ok=True)
            json.dump(dict(total=self.TOTAL, nf=self.NF, pieces=P, words=self.WB), open(self.BUILD / "plan.json", "w",
                      encoding="utf-8"), ensure_ascii=False, indent=0)
        return P

    def wt(self, i):
        """palavra i no tempo do vídeo (com os clipes)"""
        ws, seg = self.C.WORDS[i]["start"], self.seg_of.get(i)
        mine = [p for p in self.P if p["seg"] == seg]
        for p in mine:
            if p["a0"] <= ws < p["a1"]:
                return round(p["t0"] + ws - p["a0"], 3)
        for p in mine:
            if p["a0"] - 0.1 <= ws < p["a0"]:
                return p["t0"]
        return None

    def we(self, i):
        t = self.wt(i)
        if t is None:
            return None
        e = cut_audit.offset(self.C.A, self.C.WORDS, i)[1]
        p = self.piece_at(t)
        return round(p["t0"] + min(e, p["a1"]) - p["a0"], 3)

    def piece_at(self, t):
        for p in reversed(self.P):
            if p["t0"] <= t + 1e-6:
                return p
        return self.P[0]

    def must(self, i, who):
        t = self.wt(i)
        if t is None:
            sys.exit(f"{who}: a palavra #{i} '{self.C.WORDS[i]['word']}' não está no corte")
        return t

    def summary(self):
        lines = []
        for sid, (a, b) in self.SEGT.items():
            p = next(p for p in self.P if p["seg"] == sid)
            txt = "" if p["lay"] == "clip" else " ".join(w["word"] for w in self.WB if w["seg"] == sid)
            extra = p.get("card") or (pathlib.Path(p["src"]).name if p.get("src") else "") or p.get("anim") or p.get("view") or ""
            lines.append(f"{sid:10s} {p['lay']:6s} {a:7.2f}-{b:7.2f} ({b - a:5.1f}s) {extra} {txt}")
        n = sum(1 for p in self.P if p["lay"] != "clip")
        lines.append(f"\ntotal {self.TOTAL:.2f} s = {self.TOTAL / 60:.1f} min, {n} pedaços de fala, "
                     f"{len(self.P) - n} clipes")
        (self.BUILD / "plan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))

    def script(self):
        for s in self.C.SEQ:
            if "w" not in s:
                continue
            a, b = self.SEGT[s["id"]]
            ws = [w for w in self.WB if w["seg"] == s["id"]]
            print(f'[{s["id"]}] {s.get("layout", "cam")} {a:.2f}-{b:.2f}')
            print("   " + " ".join(f'{w["i"]}:{w["word"]}@{w["t"]:.2f}' for w in ws))

    # ------------------------------------------------------------ rosto
    def faces(self):
        import cv2
        import numpy as np
        fp = self.BUILD / "faces.json"
        F = json.load(open(fp)) if fp.exists() else {}
        casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        k = self.CW / 960
        sh = round(self.CH / k)
        for p in self.P:
            if p["lay"] not in CAM_LAYS or self.fkey(p) in F:
                continue
            boxes = []
            for u in (0.25, 0.5, 0.75):
                t = p["a0"] + (p["a1"] - p["a0"]) * u
                raw = subprocess.run([FF, "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(self.CAM), "-frames:v", "1",
                                      "-vf", f"scale=960:{sh},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
                if len(raw) < 960 * sh:
                    continue
                img = np.frombuffer(raw[:960 * sh], np.uint8).reshape(sh, 960)
                fs = casc.detectMultiScale(img, 1.1, 5, minSize=(40, 40))
                if len(fs):
                    x, y, w, h = max(fs, key=lambda f: f[2] * f[3])
                    boxes.append(((x + w / 2) * k, (y + h / 2) * k, w * k))
            med = lambda j: sorted(b[j] for b in boxes)[len(boxes) // 2]
            F[self.fkey(p)] = [round(med(0)), round(med(1)), round(med(2))] if boxes else None
            print(f"  {p['id']:10s} {F[self.fkey(p)]}", flush=True)
            json.dump(F, open(fp, "w"), indent=0)
        json.dump(F, open(fp, "w"), indent=0)
        no_face = [p["id"] for p in self.P if p["lay"] in CAM_LAYS and not F.get(self.fkey(p))]
        print(f"rostos: {len(F)} pedaços" + (f"; sem rosto (usa o vizinho): {', '.join(no_face)}" if no_face else ""))

    def fkey(self, p):
        return f'{p["a0"]:.2f}-{p["a1"]:.2f}'

    def face(self, p):
        if not hasattr(self, "_F"):
            fp = self.BUILD / "faces.json"
            self._F = json.load(open(fp)) if fp.exists() else {}
        if self._F.get(self.fkey(p)):
            return self._F[self.fkey(p)]
        viz = sorted((abs(q["t0"] - p["t0"]) + (0 if q["seg"] == p["seg"] else 1000), q) for q in self.P
                     if q["lay"] in CAM_LAYS and self._F.get(self.fkey(q)))
        if viz:
            return self._F[self.fkey(viz[0][1])]
        return list(self.CFG.DEFAULT_FACE)

    # ------------------------------------------------------------ janelas da câmera (px da câmera)
    def cam_crop(self, p):
        """(w, h, x, y) para a câmera cheia no zoom da peça, rosto no terço de cima"""
        z = p.get("zoom", 1.0) or 1.0
        fx, fy, fw = self.face(p)
        if p["lay"] == "phone":                  # câmera cheia com o rosto à esquerda (o celular fica à direita)
            z = max(z, 1.1)
            cw, ch = round(self.CW / z / 2) * 2, round(self.CH / z / 2) * 2
            x = min(max(fx - 0.40 * cw, 0), self.CW - cw)
        else:
            cw, ch = round(self.CW / z / 2) * 2, round(self.CH / z / 2) * 2
            x = min(max(fx - cw / 2, 0), self.CW - cw)
        y = min(max(fy + 0.13 * ch - ch / 2, 0), self.CH - ch)
        return cw, ch, int(x) // 2 * 2, int(y) // 2 * 2

    def card_crop(self, p):
        z = p.get("zoom", 1.0) or 1.0
        fx, fy, fw = self.face(p)
        ch = round(CAM_CH * self.CH / OH / z / 2) * 2
        cw = round(ch * CARD[2] / CARD[3] / 2) * 2
        x = min(max(fx - cw / 2, 0), self.CW - cw)
        y = min(max(fy - 0.33 * ch, 0), self.CH - ch)
        return cw, ch, int(x) // 2 * 2, int(y) // 2 * 2

    def pip_crop(self, p):
        fx, fy, fw = self.face(p)
        side = min(int(fw * 3.1) // 2 * 2, self.CH)
        x = min(max(fx - side / 2, 0), self.CW - side)
        y = min(max(fy - side * 0.42, 0), self.CH - side)
        return side, side, int(x) // 2 * 2, int(y) // 2 * 2

    # ------------------------------------------------------------ fontes (tela, deck, celular)
    def source(self, name):
        f = self.CFG.SOURCES.get(name)
        if not f:
            sys.exit(f"fonte {name!r} não está em SOURCES (assembly.py) nem há transcript/screen_sync.json")
        path = self.J / f["file"]
        if not path.exists():
            sys.exit(f"fonte {name}: {path} não existe")
        return path, f

    def src_t(self, p, f):
        """instante da fonte no começo da peça: sincronizada com a câmera (offset) ou com o vídeo (base)"""
        if "base" in f:
            return p["t0"] - f["base"]
        return p["a0"] + (f.get("offset") or 0.0)

    def view(self, name, path, square=None):
        """recorte (w, h, x, y) na fonte; sem nome: a fonte inteira"""
        if name:
            v = self.CFG.VIEWS.get(name)
            if v is None:
                sys.exit(f"view {name!r} não está em VIEWS (assembly.py)")
            if len(v) == 3:
                return int(v[2]) // 2 * 2, int(v[2] * 9 / 16) // 2 * 2, int(v[0]), int(v[1])
            return int(v[2]) // 2 * 2, int(v[3]) // 2 * 2, int(v[0]), int(v[1])
        pr = vetools.probe(path)
        return pr["w"] // 2 * 2, pr["h"] // 2 * 2, 0, 0

    def src_input(self, p, name, dur):
        path, f = self.source(name)
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            return ["-loop", "1", "-framerate", str(self.FPS), "-t", f"{dur + 1:.3f}", "-i", path]
        t = self.src_t(p, f)
        if t < 0 or t + dur > vetools.dur(path) + 0.05:
            print(f"  ! {p['id']}: a fonte {name} vai de {t:.2f} a {t + dur:.2f} s e o arquivo tem {vetools.dur(path):.2f} s "
                  "(fora dele o último quadro fica parado)")
        return ["-ss", f"{max(0.0, t - LEAD):.4f}", "-t", f"{dur + LEAD + 0.3:.4f}", "-i", path]

    # ------------------------------------------------------------ peças fixas (PNG) no tema
    def assets(self):
        d = self.BUILD / "layout" / self.T.NAME
        if (d / "ok").exists():
            return d
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        d.mkdir(parents=True, exist_ok=True)
        T = self.T

        def rr_mask(w, h, r, out):
            S = 4
            im = Image.new("L", (w * S, h * S), 0)
            ImageDraw.Draw(im).rounded_rectangle((0, 0, w * S - 1, h * S - 1), r * S, fill=255)
            im.resize((w, h), Image.LANCZOS).save(out)
        # PIP: máscara redonda + anel (cor de destaque) com sombra
        yy, xx = np.mgrid[0:PIP * 4, 0:PIP * 4]
        dist = np.sqrt((xx - PIP * 2 + 0.5) ** 2 + (yy - PIP * 2 + 0.5) ** 2)
        Image.fromarray((np.clip((PIP * 2 - dist) / 4, 0, 1) * 255).astype(np.uint8)).resize((PIP, PIP), Image.LANCZOS).save(d / "pip_mask.png")
        Tn = (PIP + 2 * PIP_B) * 4
        yy, xx = np.mgrid[0:Tn, 0:Tn]
        dist = np.sqrt((xx - Tn / 2 + 0.5) ** 2 + (yy - Tn / 2 + 0.5) ** 2) / 4
        R = PIP / 2
        ring = np.clip(1 - np.abs(dist - (R + 5)) / 7, 0, 1)
        shadow = np.clip(1 - (dist - (R + 10)) / 26, 0, 1) * (dist > R + 4) * 0.55
        rgba = np.zeros((Tn, Tn, 4), np.float32)
        rgba[..., :3] = np.array(T.rgb("bg")) * (1 - ring[..., None]) + np.array(T.rgb("highlight")) * ring[..., None]
        rgba[..., 3] = np.maximum(shadow, ring) * 255
        Image.fromarray(rgba.astype(np.uint8), "RGBA").resize((PIP + 2 * PIP_B,) * 2, Image.LANCZOS).save(d / "pip_ring.png")
        # deck: máscaras do slide e do cartão, moldura (bordas) por cima
        rr_mask(SLIDE[2], SLIDE[3], RAD, d / "slide_mask.png")
        rr_mask(CARD[2], CARD[3], RAD, d / "card_mask.png")
        rr_mask(PH_SW, PH_SH, 100, d / "phone_mask.png")
        mol = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
        dr = ImageDraw.Draw(mol)
        x, y, w, h = SLIDE
        dr.rounded_rectangle((x, y, x + w, y + h), RAD, outline=T.rgb("line") + (255,), width=4)
        x, y, w, h = CARD
        dr.rounded_rectangle((x, y, x + w, y + h), RAD, outline=T.rgb("highlight") + (255,), width=7)
        mol.save(d / "deck_frame.png")
        mol = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
        x, y, w, h = SLIDE
        ImageDraw.Draw(mol).rounded_rectangle((x, y, x + w, y + h), RAD, outline=T.rgb("line") + (255,), width=4)
        mol.save(d / "slide_frame.png")
        # celular: corpo com a tela vazada
        W, H = PH_SW + 2 * PH_BZ, PH_SH + 2 * PH_BZ
        im = Image.new("RGBA", (W + 2 * PH_PAD, H + 2 * PH_PAD), (0, 0, 0, 0))
        sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle((PH_PAD + 10, PH_PAD + 40, PH_PAD + W - 10, PH_PAD + H + 30), radius=130, fill=170)
        sh = np.asarray(sh.filter(ImageFilter.GaussianBlur(38)), np.float32)
        hole = Image.new("L", im.size, 0)
        ImageDraw.Draw(hole).rounded_rectangle((PH_PAD + PH_BZ, PH_PAD + PH_BZ, PH_PAD + PH_BZ + PH_SW, PH_PAD + PH_BZ + PH_SH),
                                               radius=100, fill=255)
        hole = np.asarray(hole, np.float32) / 255
        body = Image.new("RGBA", im.size, (0, 0, 0, 0))
        db = ImageDraw.Draw(body)
        db.rounded_rectangle((PH_PAD, PH_PAD, PH_PAD + W, PH_PAD + H), radius=124, fill=T.rgb("band") + (255,),
                             outline=T.rgb("line") + (255,), width=5)
        for yb, hb in ((420, 120), (580, 190)):
            db.rounded_rectangle((PH_PAD - 7, PH_PAD + yb, PH_PAD + 2, PH_PAD + yb + hb), radius=4, fill=T.rgb("line") + (255,))
        cx = PH_PAD + PH_BZ + PH_SW // 2
        b = np.asarray(body).astype(np.float32)
        a = np.maximum(sh * (1 - hole), b[..., 3] * (1 - hole))
        rgb = b[..., :3] * (b[..., 3:] / 255) + np.zeros(3) * (1 - b[..., 3:] / 255)
        out = Image.fromarray(np.dstack([rgb, a]).clip(0, 255).astype(np.uint8), "RGBA")
        ImageDraw.Draw(out).rounded_rectangle((cx - 120, PH_PAD + PH_BZ + 22, cx + 120, PH_PAD + PH_BZ + 92), radius=35, fill=(0, 0, 0, 255))
        out.save(d / "phone_sprite.png")
        (d / "ok").write_text("ok")
        return d

    def deck_bg(self, section):
        """fundo do deck no tema: cor de fundo, brilhos, grade de pontos, sombra do slide e do cartão, rótulo da seção"""
        key = hashlib.sha1(f"{self.T.NAME}|{section}".encode()).hexdigest()[:8]
        out = self.BUILD / "layout" / self.T.NAME / f"deck_bg_{key}.png"
        if out.exists():
            return out
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        T = self.T
        yy, xx = np.mgrid[0:OH, 0:OW].astype(np.float32)
        img = np.zeros((OH, OW, 3), np.float32) + np.array(T.rgb("bg"), np.float32)
        g1 = np.exp(-(((xx - 3300) / 1500) ** 2 + ((yy - 250) / 1000) ** 2))
        g2 = np.exp(-(((xx - 500) / 1700) ** 2 + ((yy - 2050) / 900) ** 2))
        img += g1[..., None] * (np.array(T.rgb("highlight"), np.float32) - img) * 0.22
        img += g2[..., None] * (np.array(T.rgb("strong"), np.float32) - img) * 0.18
        img += ((xx % 64 < 3) & (yy % 64 < 3)).astype(np.float32)[..., None] * 14
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        sh = Image.new("L", (OW, OH), 0)
        for x, y, w, h in (SLIDE, CARD):
            ImageDraw.Draw(sh).rounded_rectangle((x, y + 26, x + w, y + h + 26), RAD, fill=140)
        sh = sh.filter(ImageFilter.GaussianBlur(46))
        im = Image.composite(Image.new("RGB", (OW, OH), (0, 0, 0)), im, sh)
        if section:
            d = ImageDraw.Draw(im)
            f = T.pil("mono", 46)
            x, y = SLIDE[0], 196
            d.rounded_rectangle((x, y + 6, x + 16, y + 52), radius=4, fill=T.rgb("highlight"))
            cx = x + 40
            for ch in section.upper():
                d.text((cx, y), ch, font=f, fill=T.rgb("soft"))
                cx += f.getlength(ch) + 9
        im.save(out)
        return out

    def hud_png(self, text):
        key = hashlib.sha1(f"{self.T.NAME}|{text}".encode()).hexdigest()[:8]
        out = self.BUILD / "layout" / self.T.NAME / f"hud_{key}.png"
        if out.exists():
            return out
        from PIL import Image, ImageDraw
        T = self.T
        num, _, name = text.partition("|")
        fn, ft = T.pil("mono", 50), T.pil("title", 56)
        sp = 6
        wt = sum(ft.getlength(c) + sp for c in name)
        wn = fn.getlength(num) if num else 0
        W, H = int(44 + wn + (34 if num else 0) + wt + 50), 122
        im = Image.new("RGBA", (W + 20, H + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 16, W, H + 16), 26, fill=(0, 0, 0, 120))
        d.rounded_rectangle((0, 0, W, H), 26, fill=T.rgb("bg") + (228,))
        d.rounded_rectangle((0, 0, 16, H), 8, fill=T.rgb("highlight") + (255,))
        if num:
            d.text((44, H / 2), num, font=fn, fill=T.rgb("soft") + (255,), anchor="lm")
        x = 44 + wn + (34 if num else 0)
        for c in name:
            d.text((x, H / 2 + 2), c, font=ft, fill=T.rgb("text") + (255,), anchor="lm")
            x += ft.getlength(c) + sp
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        return out

    # ------------------------------------------------------------ PIP: canto com menos conteúdo
    def pip_corner(self, p):
        if p.get("pip"):
            return p["pip"]
        fp = self.BUILD / "corners.json"
        K = json.load(open(fp)) if fp.exists() else {}
        key = f'{self.fkey(p)}|{p.get("source", "screen")}|{p.get("view")}'
        if key in K:
            return K[key]
        import numpy as np
        path, f = self.source(p.get("source", "screen"))
        w, h, x, y = self.view(p.get("view"), path)
        t = self.src_t(p, f) + (p["a1"] - p["a0"]) / 2
        raw = subprocess.run([FF, "-nostdin", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", str(path), "-frames:v", "1", "-vf",
                              f"crop={w}:{h}:{x}:{y},{fit(384, 216)},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
        c = "br"
        if len(raw) >= 384 * 216:
            img = np.frombuffer(raw[:384 * 216], np.uint8).reshape(216, 384).astype(np.float32)
            s = int((PIP + 2 * PIP_M) / OW * 384)
            busy = lambda r: float(np.abs(np.diff(r, axis=0)).mean() + np.abs(np.diff(r, axis=1)).mean())
            c = "br" if busy(img[216 - s:, 384 - s:]) <= busy(img[:s, 384 - s:]) + 0.3 else "tr"
        K[key] = c
        json.dump(K, open(fp, "w"), indent=0)
        return c

    # ------------------------------------------------------------ base
    def piece_cmd(self, p, out, k):
        fps, nf = self.FPS, p["nf"]
        dur = nf / fps
        P = self.P
        cont_in = k and P[k - 1].get("a1") == p.get("a0") and P[k - 1]["lay"] != "clip"
        cont_out = k + 1 < len(P) and P[k + 1].get("a0") == p.get("a1") and P[k + 1]["lay"] != "clip"
        vt = vtrim(nf, fps, dur)
        A = self.assets() if p["lay"] != "clip" else None
        enc = vetools.delivery_vcodec(fps) + ["-c:a", "pcm_s16le", out]
        if p["lay"] == "clip":
            if p.get("card"):                       # o cartão (HyperFrames) entra no final, por cima desta cor
                c = self.T.color("bg").lstrip("#")
                return [FF, "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{c}:s={OW}x{OH}:r={fps}:d={dur:.4f}",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex",
                        f"[0:v]trim=end_frame={nf},format=yuv420p[V];[1:a]atrim=0:{dur:.4f}[A]", "-map", "[V]", "-map", "[A]"] + enc
            has_a = bool(subprocess.run([vetools.FP, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of",
                                         "csv=p=0", p["src"]], capture_output=True, text=True).stdout.strip())
            ins = ["-i", p["src"]] + ([] if has_a else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"])
            fl = (f"[0:v]{vt},{fit(OW, OH)},format=yuv420p[V];[{0 if has_a else 1}:a]aformat=sample_rates=48000:"
                  f"channel_layouts=stereo,apad,atrim=0:{dur:.4f}[A]")
            return [FF, "-nostdin", "-v", "error", "-y"] + ins + ["-filter_complex", fl, "-map", "[V]", "-map", "[A]"] + enc
        hw = ["-hwaccel", "cuda"] if vetools.hwenc() == "nvenc" else vetools.hwdec_args()
        cam = hw + ["-ss", f'{p["a0"] - LEAD:.4f}', "-t", f"{dur + LEAD + 0.2:.4f}", "-i", self.CAM]
        aud = (f"aformat=sample_rates=48000:channel_layouts=stereo,atrim={LEAD}:{dur + LEAD:.4f},asetpts=PTS-STARTPTS,apad,"
               f"atrim=0:{dur:.4f}" + ("" if cont_in else ",afade=t=in:d=0.012")
               + ("" if cont_out else f",afade=t=out:st={max(0, dur - 0.018):.4f}:d=0.018"))
        png = lambda f: ["-loop", "1", "-framerate", str(fps), "-t", f"{dur + 1:.3f}", "-i", f]
        lay = p["lay"]
        if lay == "cam":
            w, h, x, y = self.cam_crop(p)
            fl = f"[0:v]{vt},crop={w}:{h}:{x}:{y},{fit(OW, OH)},format=yuv420p[V];[0:a]{aud}[A]"
            ins = cam
        elif lay == "scr":
            name = p.get("source", "screen")
            path, _ = self.source(name)
            vw, vh, vx, vy = self.view(p.get("view"), path)
            ins = self.src_input(p, name, dur) + cam
            fl = f"[0:v]{vt},crop={vw}:{vh}:{vx}:{vy},{fit(OW, OH)},format=yuv420p[bg];"
            corner = self.pip_corner(p)
            if corner == "none":
                fl += f"[bg]null[V];[1:a]{aud}[A]"
            else:
                px = OW - PIP - PIP_M if corner[1] == "r" else PIP_M
                py = OH - PIP - PIP_M if corner[0] == "b" else PIP_M
                w, h, x, y = self.pip_crop(p)
                ins += png(A / "pip_mask.png") + png(A / "pip_ring.png")
                fl += (f"[1:v]{vt},crop={w}:{h}:{x}:{y},scale={PIP}:{PIP}:flags=lanczos,format=yuva420p[pc];"
                       f"[2:v]format=gray,trim=end_frame={nf}[mk];[pc][mk]alphamerge[pip];[bg][pip]overlay={px}:{py}:format=auto[o1];"
                       f"[3:v]format=rgba,trim=end_frame={nf}[rg];[o1][rg]overlay={px - PIP_B}:{py - PIP_B}:format=auto,format=yuv420p[V];"
                       f"[1:a]{aud}[A]")
        elif lay in ("deck", "dphone"):
            name = p.get("source", "screen")
            path, _ = self.source(name)
            vw, vh, vx, vy = self.view(p.get("view"), path)
            ins = png(self.deck_bg(p.get("section"))) + self.src_input(p, name, dur) + cam + png(A / "slide_mask.png")
            fl = (f"[0:v]format=yuv420p,trim=end_frame={nf}[bg];[1:v]{vt},crop={vw}:{vh}:{vx}:{vy},{fit(SLIDE[2], SLIDE[3])},"
                  f"format=yuva420p[sl];[3:v]format=gray,trim=end_frame={nf}[m1];[sl][m1]alphamerge[slm];"
                  f"[bg][slm]overlay={SLIDE[0]}:{SLIDE[1]}:format=auto[o1];")
            if lay == "deck":
                w, h, x, y = self.card_crop(p)
                ins += png(A / "card_mask.png") + png(A / "deck_frame.png")
                fl += (f"[2:v]{vt},crop={w}:{h}:{x}:{y},scale={CARD[2]}:{CARD[3]}:flags=lanczos,format=yuva420p[ck];"
                       f"[4:v]format=gray,trim=end_frame={nf}[m2];[ck][m2]alphamerge[ckm];[o1][ckm]overlay={CARD[0]}:{CARD[1]}:format=auto[o2];"
                       f"[5:v]format=rgba,trim=end_frame={nf}[mo];[o2][mo]overlay=0:0:format=auto,format=yuv420p[V];[2:a]{aud}[A]")
            else:
                phone_src = p.get("phone_source") or sys.exit(f"{p['id']}: dphone precisa de \"celular\" (a fonte do celular)")
                cpath, _ = self.source(phone_src)
                cw_, ch_, cx_, cy_ = self.view(p.get("phone_view"), cpath)
                ins += png(A / "slide_frame.png") + self.src_input(p, phone_src, dur) + png(A / "phone_mask.png") + png(A / "phone_sprite.png")
                fl += (f"[4:v]format=rgba,trim=end_frame={nf}[mo];[o1][mo]overlay=0:0:format=auto[o2];"
                       f"[5:v]{vt},crop={cw_}:{ch_}:{cx_}:{cy_},{fit(PH_SW, PH_SH)},format=yuva420p[ps];[6:v]format=gray,trim=end_frame={nf}[m3];"
                       f"[ps][m3]alphamerge[psm];[o2][psm]overlay={PH_POS[0]}:{PH_POS[1]}:format=auto[o3];[7:v]format=rgba,trim=end_frame={nf}[sp];"
                       f"[o3][sp]overlay={PH_POS[0] - PH_PAD - PH_BZ}:{PH_POS[1] - PH_PAD - PH_BZ}:format=auto,format=yuv420p[V];[2:a]{aud}[A]")
        elif lay == "phone":
            phone_src = p.get("phone_source") or p.get("source", "screen")
            cpath, _ = self.source(phone_src)
            cw_, ch_, cx_, cy_ = self.view(p.get("phone_view") or p.get("view"), cpath)
            w, h, x, y = self.cam_crop(p)
            ins = cam + self.src_input(p, phone_src, dur) + png(A / "phone_mask.png") + png(A / "phone_sprite.png")
            fl = (f"[0:v]{vt},crop={w}:{h}:{x}:{y},{fit(OW, OH)},format=yuv420p[bg];"
                  f"[1:v]{vt},crop={cw_}:{ch_}:{cx_}:{cy_},{fit(PH_SW, PH_SH)},format=yuva420p[ps];[2:v]format=gray,trim=end_frame={nf}[m3];"
                  f"[ps][m3]alphamerge[psm];[bg][psm]overlay={PH_POS[0]}:{PH_POS[1]}:format=auto[o1];[3:v]format=rgba,trim=end_frame={nf}[sp];"
                  f"[o1][sp]overlay={PH_POS[0] - PH_PAD - PH_BZ}:{PH_POS[1] - PH_PAD - PH_BZ}:format=auto,format=yuv420p[V];[0:a]{aud}[A]")
        return [FF, "-nostdin", "-v", "error", "-y"] + ins + ["-filter_complex", fl, "-map", "[V]", "-map", "[A]"] + enc

    def base(self, only=None):
        d = self.BUILD / "pieces"
        d.mkdir(parents=True, exist_ok=True)
        files, fresh = [], 0
        for k, p in enumerate(self.P):
            tmp = d / "_tmp.mov"
            cmd = self.piece_cmd(p, tmp, k)
            sig = hashlib.sha1(json.dumps([str(c) for c in cmd]).encode()).hexdigest()[:10]
            out = d / f'{p["id"]}_{sig}.mov'
            files.append(out)
            if out.exists() and not (only and (p["id"] in only or p["seg"] in only)):
                continue
            ffr(cmd)
            tmp.replace(out)
            fresh += 1
            print(f'  {p["id"]:10s} {p["lay"]:6s} t {p["t0"]:7.2f}  {p["nf"] / self.FPS:6.2f}s', flush=True)
        keep = {f.name for f in files}
        for f in d.glob("*.mov"):
            if f.name not in keep:
                f.unlink()
        vetools.concat(files, self.BUILD / "base.mov")
        segs = self.BUILD / "_segs"
        segs.mkdir(exist_ok=True)
        vetools.concat([f for f, p in zip(files, self.P) if p["lay"] != "clip"], segs / "cat.mov")
        n = int(subprocess.run([vetools.FP, "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                                "stream=nb_read_packets", "-of", "csv=p=0", str(self.BUILD / "base.mov")],
                               capture_output=True, text=True).stdout.strip())
        print(f"base.mov: {n} quadros (plano {self.NF}){'' if n == self.NF else '  ! NÃO BATE'}, {fresh} pedaço(s) novos;"
              f" _segs/cat.mov = só a fala (verify_cut)")

    def sheet(self):
        d = self.BUILD / "_contact"
        d.mkdir(exist_ok=True)
        stills = []
        for k, p in enumerate(self.P):
            f = d / f"{k:03d}.png"
            t = p["t0"] + p["nf"] / self.FPS / 2
            ffr([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", self.BUILD / "base.mov", "-frames:v", "1", "-vf",
                 f"scale=480:270,{vetools.drawtext(p['id'] + ' ' + p['lay'])}", f])
            stills.append(f)
        vetools.contact_sheet(stills, self.BUILD / "sheet_pieces.jpg", min(6, len(stills)), d)

    # ------------------------------------------------------------ animações
    def free_area(self, p):
        """{lado: [x, y, w, h]} no canvas 1920x1080: as regiões livres do rosto e dentro da margem segura, pelo layout"""
        lay = p["lay"]
        if lay == "scr":
            c = self.pip_corner(p)
            pw = (PIP + PIP_M + 60) / 2
            if c == "bl":
                return {"bottom": [58 + pw, 820, 1804 - pw, 200]}
            return {"bottom": [58, 820, 1804 - (pw if c == "br" else 0), 200]}
        if lay == "deck":
            return {"bottom": [55, 935, 1810, 125]}
        if lay == "dphone":
            return {"bottom": [55, 935, 1340, 125]}
        if lay in ("cam", "phone"):
            w, h, x, y = self.cam_crop(p)
            fx, fy, fw = self.face(p)
            s = OW / w / 2                                   # px da câmera → canvas 1920
            cx, hw = (fx - x) * s, fw * s * 1.15
            left = [64, 190, max(0, min(640, cx - hw - 50 - 64)), 680]
            edge = PH_POS[0] / 2 - 50 if lay == "phone" else 1856
            x0 = cx + hw + 50
            dw = max(0, min(640, edge - x0))
            right = [edge - dw if lay == "cam" else x0, 190, dw, 680]
            return {"left": [round(v) for v in left], "dir": [round(v) for v in right]}
        return {"full": [64, 120, 1792, 840]}

    def specs(self):
        """nome → dict(cena, t0, D, B, cfg, sons, tipo, alpha): cartões, animações de tela cheia e de apoio"""
        S, CFG = {}, self.CFG
        for p in self.P:
            if p.get("card"):
                c = dict(CFG.CARDS[p["card"]])
                c.pop("dur", None); c.pop("hud", None)
                S[f'card_{p["id"]}'] = dict(scene="card", t0=p["t0"], D=p["nf"] / self.FPS, B={}, cfg=c, sounds=[], alpha=False)
        done = set()
        for p in self.P:
            if not p.get("anim") or p["seg"] in done:
                continue
            done.add(p["seg"])
            a = CFG.ANIM.get(p["anim"]) or sys.exit(f"{p['seg']}: anim {p['anim']!r} não está em ANIM (assembly.py)")
            t0, t1 = self.SEGT[p["seg"]]
            B = {k: round(self.must(i, f"ANIM {p['anim']}.{k}") - t0, 3) for k, i in a["beats"].items()}
            S[f'anim_{p["seg"]}'] = dict(scene=a["scene"], t0=t0, D=round(t1 - t0, 4), B=B,
                                         cfg=dict(a["cfg"], area=a["cfg"].get("area", [64, 90, 1792, 900])), sounds=a["sounds"], alpha=False)
        for sp in CFG.SUPPORT:
            name = sp["name"]
            if name in S:
                sys.exit(f"SUPPORT: nome repetido {name!r}")
            ton = self.must(sp["start"], f"SUPPORT {name}")
            p = self.piece_at(ton)
            # o trecho contínuo do mesmo layout em volta da palavra (a animação não atravessa uma troca de layout)
            k = self.P.index(p)
            lo = hi = k
            while lo > 0 and self.P[lo - 1]["lay"] == p["lay"] and not self.P[lo - 1].get("anim"):
                lo -= 1
            while hi + 1 < len(self.P) and self.P[hi + 1]["lay"] == p["lay"] and not self.P[hi + 1].get("anim"):
                hi += 1
            a, b = self.P[lo]["t0"], self.P[hi]["t0"] + self.P[hi]["nf"] / self.FPS
            if sp.get("dur"):                    # impacto curto (pop): pode atravessar a troca de layout, fica na faixa de baixo
                t0 = max(0.0, ton - 0.12)
                t1 = min(self.TOTAL - 0.04, t0 + sp["dur"])
                sp = dict(sp, cfg=dict(sp["cfg"], area=sp["cfg"].get("area", POP_AREA)))
            else:
                t0 = max(a + 0.02, ton - 0.32)
                t1 = min(b - 0.04, self.we(sp["until"]) + (sp["after"] or 0.4)) if self.wt(sp["until"]) is not None else \
                    sys.exit(f"SUPPORT {name}: a palavra #{sp['until']} não está no corte")
            if t1 - t0 < 0.8:
                sys.exit(f"SUPPORT {name}: janela de {t1 - t0:.2f} s (de #{sp['de']} até #{sp['until']}) — curta demais ou atravessa "
                         "uma troca de layout")
            B = {}
            for key, i in sp["beats"].items():
                B[key] = round(self.must(i, f"SUPPORT {name}.{key}") - t0, 3)
            cfg = dict(sp["cfg"])
            if "area" not in cfg:
                ar = [self.free_area(q) for q in self.P[lo:hi + 1] if q["t0"] < t1 and q["t0"] + q["nf"] / self.FPS > t0]
                best = None
                for side in ar[0]:                       # o lado (esquerda/direita da cabeça) que fica livre na janela toda
                    rs = [r[side] for r in ar if side in r]
                    if len(rs) < len(ar):
                        continue
                    x0, y0 = max(r[0] for r in rs), max(r[1] for r in rs)
                    x1, y1 = min(r[0] + r[2] for r in rs), min(r[1] + r[3] for r in rs)
                    if best is None or (x1 - x0) * (y1 - y0) > best[2] * best[3]:
                        best = [x0, y0, x1 - x0, y1 - y0]
                if best is None or best[2] < 300 or best[3] < 100:
                    sys.exit(f"SUPPORT {name}: o rosto ocupa o quadro e não sobra área livre na janela toda; divida a animação "
                             f"ou ponha area=[x, y, w, h]")
                cfg["area"] = [round(v) for v in best]
            S[name] = dict(scene=sp["scene"], t0=round(t0, 4), D=round(t1 - t0, 4), B=B, cfg=cfg, sounds=sp["sounds"], alpha=True)
        return S

    def compose(self, name, s):
        from animation import support
        js = [self.PROD / f for f in self.CFG.SCENES_JS]
        return support.compose(self.BUILD / "gfx" / "src" / name, s["scene"], s["D"], s["B"], s["cfg"], self.T,
                            opaque=not s["alpha"], js_extra=js, fps=self.FPS)

    def gfx_out(self, name, s):
        return self.BUILD / "gfx" / f'{name}.{"mov" if s["alpha"] else "mp4"}'

    def gfx(self, only=None, check_only=False):
        from animation import support, hf
        S = self.specs()
        done = 0
        for name, s in S.items():
            if only and name not in only:
                continue
            d = self.compose(name, s)
            if check_only:
                print(f"  {name:16s} {s['scene']:8s} {s['D']:6.2f}s área {s['cfg'].get('area')}", flush=True)
                hf.check(d)
                continue
            out = self.gfx_out(name, s)
            sig, sf = support.signature(d), out.with_suffix(".sig")
            if out.exists() and sf.exists() and sf.read_text() == sig and not only:
                continue
            print(f"  {name:16s} {s['scene']:8s} {s['D']:6.2f}s {'alfa' if s['alpha'] else 'opaco'}", flush=True)
            hf.render(d, out, vertical=False, alpha=s["alpha"], fps=self.FPS)
            sf.write_text(sig)
            done += 1
        keep = {self.gfx_out(n, s).name for n, s in S.items()}
        for f in list((self.BUILD / "gfx").glob("*.mov")) + list((self.BUILD / "gfx").glob("*.mp4")):
            if f.name not in keep:
                f.unlink()
                f.with_suffix(".sig").unlink(missing_ok=True)
        if not check_only:
            print(f"gfx: {len(S)} composições, {done} renderizada(s)")

    # ------------------------------------------------------------ final
    def overlays(self):
        ov = []
        for name, s in self.specs().items():
            ov.append((s["t0"], s["t0"] + s["D"], "alpha" if s["alpha"] else "full", self.gfx_out(name, s)))
        if self.CFG.HUD:
            cap = None
            for sid, (a, b) in self.SEGT.items():
                p = next(p for p in self.P if p["seg"] == sid)
                if p.get("card"):
                    c = self.CFG.CARDS[p["card"]]
                    cap = c.get("hud") or f'{c.get("kicker", "")}|{c["title"][0]}'
                    continue
                if cap and p["lay"] in ("cam", "scr", "phone") and not p.get("anim") and b - a >= 2.0:
                    ov.append((a, b, "hud", self.hud_png(re.sub(r"<[^>]+>", " ", cap))))
        return sorted(ov, key=lambda o: o[0])

    def chunks(self):
        cuts, last = [0], 0
        for p in self.P[1:]:
            if p["f0"] - last >= CHUNK * self.FPS:
                cuts.append(p["f0"])
                last = p["f0"]
        cuts.append(self.NF)
        return list(zip(cuts[:-1], cuts[1:]))

    def chunk(self, k, f0, f1, ov):
        fps = self.FPS
        c0, c1, nf = f0 / fps, f1 / fps, f1 - f0
        mine = [o for o in ov if o[0] < c1 - 0.5 / fps and o[1] > c0 + 0.5 / fps]
        base = self.BUILD / "base.mov"
        sig = hashlib.sha1(json.dumps([f0, f1, base.stat().st_mtime] + [[o[0], o[1], o[2], str(o[3]), pathlib.Path(o[3]).stat().st_mtime]
                                                                       for o in mine]).encode()).hexdigest()[:10]
        out = self.TMP / "blocks" / f"c{k:02d}_{sig}.mp4"
        if out.exists():
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        hw = ["-hwaccel", "cuda"] if vetools.hwenc() == "nvenc" else []
        ins = hw + ["-ss", f"{c0:.4f}", "-t", f"{c1 - c0 + 0.2:.4f}", "-i", base]
        fl = [f"[0:v]{vtrim(nf, fps)},format=yuv420p[v0]"]
        cur, n = "v0", 1
        for t0, t1, kind, f in mine:
            s, e = max(t0, c0), min(t1, c1)
            off, st, dur = s - t0, s - c0, e - s
            if kind == "hud":
                ins += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.4f}", "-i", f]
                fade = f",fade=in:st=0:d=0.35:alpha=1" if off < 0.05 else ""
                fl.append(f"[{n}:v]format=rgba{fade},setpts=PTS-STARTPTS+{st:.4f}/TB[o{n}]")
                pos = f"{HUD_AT[0]}:{HUD_AT[1]}"
            else:
                ins += ["-ss", f"{off:.4f}", "-t", f"{dur:.4f}", "-i", f]
                fmt = "yuva420p" if kind == "alpha" else "yuv420p"
                fl.append(f"[{n}:v]fps={fps},scale={OW}:{OH},format={fmt},setpts=PTS-STARTPTS+{st:.4f}/TB[o{n}]")
                pos = "0:0"
            fl.append(f"[{cur}][o{n}]overlay={pos}:eof_action=pass:format=auto[v{n}]")
            cur, n = f"v{n}", n + 1
        fl.append(f"[{cur}]format=yuv420p,trim=end_frame={nf}[V]")
        ffr([FF, "-nostdin", "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(fl), "-map", "[V]"]
            + vetools.delivery_vcodec(fps) + ["-an", out])
        for old in out.parent.glob(f"c{k:02d}_*.mp4"):
            if old != out:
                old.unlink()
        return out

    def sound_events(self):
        """[(som, t, pico_dB, dur_max)]: troca de layout, cartões, animações"""
        ev = []
        sound, g = self.CFG.SOUND_SWITCH
        for a, b in zip(self.P, self.P[1:]):
            if a["lay"] != b["lay"] and "clip" not in (a["lay"], b["lay"]):
                ev.append((sound, b["t0"] - 0.16, g, None))
        for p in self.P:
            if p.get("card"):
                ev += [(s, p["t0"] + dt, g, 1.2) for s, dt, g in self.CFG.SOUND_CARD]
        for name, s in self.specs().items():
            for e in s["sounds"]:
                snd, key = e[0], e[1]
                dt = e[2] if len(e) > 2 else 0.0
                g = e[3] if len(e) > 3 else -26
                if key in s["B"]:
                    ev.append((snd, s["t0"] + s["B"][key] + dt, g, None))
                elif isinstance(key, (int, float)):
                    ev.append((snd, s["t0"] + key + dt, g, None))
        return sorted(ev, key=lambda e: e[1])

    def mix(self):
        import numpy as np
        from animation import sounds
        SR = 48000
        N = int(round(self.TOTAL * SR))
        fitn = lambda x: np.pad(x, ((0, max(0, N - len(x))), (0, 0)))[:N]
        voice = fitn(load_audio(self.BUILD / "base.mov"))
        fx = np.zeros((N, 2), np.float32)

        def add(x, t, g, dmax=None):
            if dmax:
                n = int(dmax * SR)
                x = x[:n].copy()
                f = min(len(x), int(0.15 * SR))
                x[len(x) - f:] *= np.linspace(1, 0, f)[:, None]
            i = int(round(t * SR))
            if i >= N:
                return
            if i < 0:
                x, i = x[-i:], 0
            x = x[: N - i]
            fx[i:i + len(x)] += x * g
        muted = []
        for p in self.P:                       # clipes com áudio próprio: fora do tratamento de voz e sem trilha por baixo
            if p["lay"] == "clip" and p.get("src"):
                a, b = int(p["t0"] * SR), int((p["t0"] + p["nf"] / self.FPS) * SR)
                fx[a:b] += voice[a:b] * 0.9
                voice[a:b] = 0
                muted.append((p["t0"], p["t0"] + p["nf"] / self.FPS))
        S = sounds.Sounds(self.T)
        cache = {}
        for snd, t, g, dmax in self.sound_events():
            f = S.file(snd)
            if snd not in cache:
                cache[snd] = (load_audio(f), 10 ** ((g - sounds.peak(f)) / 20))
            x, _ = cache[snd]
            add(x, t, 10 ** ((g - sounds.peak(f)) / 20), dmax)
        self.FIN.mkdir(parents=True, exist_ok=True)
        self.TMP.mkdir(parents=True, exist_ok=True)
        write_wav(self.TMP / "voice.wav", voice)
        write_wav(self.TMP / "effects.wav", fx)
        music = (self.J / self.CFG.MUSIC) if self.CFG.MUSIC else self.T.music()
        pre = self.TMP / "mix_pre.wav"
        if music:
            g = self.CFG.MUSIC_GAIN or self.T.D.get("music_gain", 0.15)
            mute = "+".join(f"between(t,{a - 0.3:.2f},{b + 0.2:.2f})" for a, b in muted)
            mute = f",volume=0:enable='{mute}'" if mute else ""
            fl = (f"[0:a]{VOICE},asplit=2[vo][sc];[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={g}{mute},"
                  f"afade=t=in:st=0:d=1.5,afade=t=out:st={max(0, self.TOTAL - 2):.2f}:d=2[mu];"
                  f"[mu][sc]sidechaincompress=threshold=0.015:ratio=7:attack=30:release=500[md];"
                  f"[vo][md][2:a]amix=inputs=3:normalize=0:duration=first[m]")
            ffr([FF, "-nostdin", "-v", "error", "-y", "-i", self.TMP / "voice.wav", "-stream_loop", "-1", "-i", music, "-i",
                 self.TMP / "effects.wav", "-filter_complex", fl, "-map", "[m]", "-t", f"{self.TOTAL:.4f}", "-c:a", "pcm_s16le", pre])
        else:
            fl = f"[0:a]{VOICE}[vo];[vo][1:a]amix=inputs=2:normalize=0:duration=first[m]"
            ffr([FF, "-nostdin", "-v", "error", "-y", "-i", self.TMP / "voice.wav", "-i", self.TMP / "effects.wav",
                 "-filter_complex", fl, "-map", "[m]", "-t", f"{self.TOTAL:.4f}", "-c:a", "pcm_s16le", pre])
        I = vetools.lufs_of(pre)
        lufs = self.C.LUFS
        ffr([FF, "-nostdin", "-v", "error", "-y", "-i", pre, "-af", f"volume={lufs - I + 0.3:.2f}dB,alimiter=limit=0.89:level=false",
             "-c:a", "pcm_s16le", self.TMP / "mix.wav"])
        print(f"mix: {I:.1f} → {vetools.lufs_of(self.TMP / 'mix.wav'):.1f} LUFS (alvo {lufs}), "
              f"{len(self.sound_events())} efeitos, trilha {'sim' if music else 'não'}")

    def final(self):
        ov = self.overlays()
        missing = sorted({o[3].name for o in ov if not pathlib.Path(o[3]).exists()})
        if missing:
            sys.exit("faltam animações (rode gfx): " + ", ".join(missing))
        base = self.BUILD / "base.mov"
        if not base.exists():
            sys.exit("falta build/base.mov (rode base)")
        files = []
        for k, (f0, f1) in enumerate(self.chunks()):
            files.append(self.chunk(k, f0, f1, ov))
            print(f"  bloco {k:02d} {f0 / self.FPS:7.2f}-{f1 / self.FPS:7.2f}", flush=True)
        self.FIN.mkdir(parents=True, exist_ok=True)
        self.TMP.mkdir(parents=True, exist_ok=True)
        vetools.concat(files, self.TMP / "video.mp4")
        self.mix()
        dv, da = vetools.dur(self.TMP / "video.mp4"), vetools.dur(self.TMP / "mix.wav")
        if abs(dv - self.TOTAL) > 0.1 or abs(da - self.TOTAL) > 0.1:
            sys.exit(f"duração não bate: vídeo {dv:.2f}, mix {da:.2f}, plano {self.TOTAL:.2f}")
        out = self.FIN / f"{self.SLUG}_4k.mp4"
        ffr([FF, "-nostdin", "-v", "error", "-y", "-i", self.TMP / "video.mp4", "-i", self.TMP / "mix.wav", "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-shortest", out])
        pr = vetools.probe(out)
        print(f"{out}  {pr['w']}x{pr['h']}  {vetools.dur(out):.2f} s  {vetools.lufs_of(out):.1f} LUFS")

    def preview(self):
        src = self.FIN / f"{self.SLUG}_4k.mp4"
        out = self.FIN / f"{self.SLUG}_preview_720p.mp4"
        enc = (["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "27"] if vetools.hwenc() == "nvenc" else
               ["-c:v", "libx264", "-preset", "medium", "-crf", "24"])
        ffr([FF, "-nostdin", "-v", "error", "-y", "-i", src, "-vf", "scale=1280:720:flags=lanczos"] + enc
            + ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
        print(out)

    def contact_sheet(self, tempos=None):
        from animation import hf
        src = self.FIN / f"{self.SLUG}_4k.mp4"
        if not tempos:
            tempos = sorted({round(p["t0"] + p["nf"] / self.FPS / 2, 2) for p in self.P}
                            | {round(s["t0"] + min(s["D"] * 0.6, s["D"] - 0.4), 2) for s in self.specs().values()})
        hf.contact_sheet(src, tempos, self.FIN / "sheet_final.jpg", width=480, cols=5)

    # ------------------------------------------------------------ legenda e capítulos
    def subs(self):
        L = self.CFG.CAPTIONS
        wfix, pfix, text = L.get("words", {}), L.get("phrases", []), L.get("text", {})
        lower = set(L.get("lowercase", {"Você", "Eu", "Como", "Ele", "Ela", "Ou", "Quando", "Porém", "Então", "Mas", "Que", "Se",
                                          "Não", "Seja", "Ainda", "Isso", "A", "O", "E", "É"}))

        def fix(w):
            m = re.match(r"^(.*?)([.,!?;:…]*)$", w)
            return wfix.get(m.group(1), m.group(1)) + m.group(2)
        cues, cur, prev = [], [], ""
        for k, w in enumerate(self.WB):
            word = fix(text.get(w["i"], text.get(str(w["i"]), w["word"])))
            if not word:
                continue
            if k and word in lower and not re.search(r"[.?!]$", prev):
                word = word.lower()
            prev = word
            if cur:
                gap = w["t"] - cur[-1][2]
                txt = " ".join(x[0] for x in cur + [(word,)])
                if gap > 0.5 or len(txt) > 64 or w["t"] + 0.3 - cur[0][1] > 3.8 or w["seg"] != cur[-1][3] \
                        or re.search(r"[.?!]$", cur[-1][0]):
                    cues.append(cur); cur = []
            cur.append((word, w["t"], min(w["e"], w["t"] + 0.9), w["seg"]))
        if cur:
            cues.append(cur)
        out = []
        for n, c in enumerate(cues):
            a, b = c[0][1], c[-1][2]
            if n + 1 < len(cues):
                b = min(b, cues[n + 1][0][1] - 0.04)
            txt = " ".join(x[0] for x in c)
            for p_, r_ in pfix:
                txt = txt.replace(p_, r_)
            if n == 0 or re.search(r"[.?!]$", out[-1][2]):
                txt = txt[0].upper() + txt[1:]
            out.append((a, max(b, a + 0.3), txt))
        ts = lambda t: f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round(t % 1 * 1000)) % 1000:03d}"

        def wrap(t):
            if len(t) <= 42:
                return t
            ws = t.split(" ")
            k = min(range(1, len(ws)), key=lambda k: max(len(" ".join(ws[:k])), len(" ".join(ws[k:]))))
            return " ".join(ws[:k]) + "\n" + " ".join(ws[k:])
        self.FIN.mkdir(parents=True, exist_ok=True)
        (self.FIN / f"{self.SLUG}.srt").write_text("".join(f"{i + 1}\n{ts(a)} --> {ts(b)}\n{wrap(t)}\n\n"
                                                           for i, (a, b, t) in enumerate(out)), encoding="utf-8")
        ch = []
        for k, (sid, title) in enumerate(self.CFG.CHAPTERS):
            if sid not in self.SEGT:
                sys.exit(f"CHAPTERS: {sid!r} não está no plano")
            t = 0 if k == 0 else self.SEGT[sid][0]
            ch.append(f"{int(t // 60)}:{int(t % 60):02d} {title}")
        if ch:
            (self.FIN / "chapters.txt").write_text("\n".join(ch) + "\n", encoding="utf-8")
        print(f"{len(out)} legendas → final/{self.SLUG}.srt" + ("\n" + "\n".join(ch) if ch else " (sem CHAPTERS)"))

    def otio(self):
        """build/cuts.json no formato de long/build_otio.py (V1 câmera; V2 a tela onde o layout usa a tela)"""
        cuts = []
        ids = [s["id"] for s in self.C.SEQ]
        for p in self.P:
            if p["lay"] == "clip":
                continue
            cuts.append(dict(start=p["a0"], end=p["a1"], block=ids.index(p["seg"]), screen_v2=p["lay"] != "cam"))
        self.BUILD.mkdir(parents=True, exist_ok=True)
        json.dump(dict(cuts=cuts), open(self.BUILD / "cuts.json", "w"), indent=1)
        print(f"build/cuts.json: {len(cuts)} cortes. Para abrir num editor (Resolve: File → Import → Timeline):\n"
              f"  python -m long.make_screen_sync {self.J.name}        (tela re-temporizada para a câmera, se houver)\n"
              f"  python -m long.build_otio {self.J.name} --camera {self.CAM.relative_to(self.J).as_posix()} "
              f"--screen media/screen_sync_30p.mov --cuts {(self.BUILD / 'cuts.json').relative_to(self.J).as_posix()} "
              f"--out resolve-import/{self.SLUG}.otio --name \"{self.SLUG}\"")


def load_audio(f, sr=48000):
    import numpy as np
    raw = subprocess.run([FF, "-nostdin", "-v", "error", "-i", str(f), "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def write_wav(f, x, sr=48000):
    import numpy as np
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(f), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--cut" in sys.argv:
        args.remove(opt("--cut"))
    if len(args) < 2:
        sys.exit(__doc__)
    job, cmd, rest = args[0], args[1], args[2:]
    J = Job(job, opt("--cut", "long"))
    J.plan(save=cmd == "plan")
    if cmd == "plan":
        J.summary()
    elif cmd == "audit":
        J.C.audit()
    elif cmd == "script":
        J.script()
    elif cmd == "faces":
        J.faces()
    elif cmd == "base":
        J.base(set(rest) or None)
    elif cmd == "sheet":
        J.sheet()
    elif cmd == "gfx":
        J.gfx(set(rest) or None)
    elif cmd == "check":
        J.gfx(set(rest) or None, check_only=True)
    elif cmd == "final":
        J.final()
    elif cmd == "mix":
        J.mix()
    elif cmd == "subs":
        J.subs()
    elif cmd == "contact":
        J.contact_sheet([float(x) for x in ",".join(rest).split(",") if x] or None)
    elif cmd == "preview":
        J.preview()
    elif cmd == "otio":
        J.otio()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
