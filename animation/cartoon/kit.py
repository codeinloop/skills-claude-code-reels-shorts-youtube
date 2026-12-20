"""Kit do estilo cartoon-explicativo (animation/cartoon/style.md): vídeo vertical 9:16 com faixa de título fixa, planos
split / cartoon / cam, cenas em SVG desenhadas em código, títulos montados palavra por palavra e legenda de 1–2 palavras.

A fala vem do corte verificado (common.cut.Corte sobre projects/<job>/cartoon/cut.json); o kit põe por cima a camada
visual. Cores e fontes vêm só do tema (animation/themes/<name>.json), GSAP + DrawSVG de animation.hf, sons de animation.sounds.

O job escreve um arquivo curto, projects/<job>/cartoon/cartoon.py (modelo em animation/cartoon/job_template/), com:
    TITULO  = ("“LINHA 1", "LINHA 2”")                    a tese entre aspas, na faixa de cima
    SHOTS   = [shot(t0, t1, "split|cartoon|cam", "cena", b={...tempos...}, dark=False, push=0.04, jump=1.2)]
    HEADS   = [head(t0, t1, [[("PALAVRA", cor, t), ...], ...], name=..., out="fade|cut", size=82)]
              cor: "" texto · "l" suave · "p" destaque · "g" positivo · "a" alerta · "m" mono
    SFX     = [(nome em animation.sounds, t, pico_dB)] + keys(t0, t1, n) para texto digitado
    cenas   = scenes.js com SCN.<nome> = (svg, shot, m, H) => {...}
    broll   = [dict(id, src, t, d, off, box=[x, y, w, h], fit, radius, pos={"split": "50% 50%"}, push)] (opcional)
    jump    = {"cam": 1.2, "split": 1.2}: zoom alternado 1 ↔ 1,2 a cada jump cut nos planos com câmera (opcional)
e chama Kit(...).main().

Comandos (raiz do repo, python do venv do WhisperX):  python projects/<job>/cartoon/cartoon.py <comando>
    base               pedaços 4K do corte + voz tratada (+ trilha do tema) → build/comp/assets/base.mp4   [GPU]
    face               rosto na base (common.face_track) → cartoon/face.json (+ build/face_sheet.jpg)
    wide               câmera da base (mesmos quadros), fundo desfocado e voz → build/comp/assets
    voice              só narração (J = VOJob): voice/narration.wav tratada + trilha → build/comp/assets (no lugar de
                       base, face e wide; narração montada por python -m animation.narration)
    comp [--until S]     monta build/comp/index.html; --until S corta a composição em S segundos (teste de render)
    check              hyperframes validate + guarda de layout (rosto livre, margem segura): erro bloqueia o render
    snaps [t …]        quadros sem render → build/snaps_<tema>/ + sheet.jpg
    render [--draft]   4K 2160x3840 + master (bt709 no bitstream, loudness do corte); --draft = 1080x1920   [GPU]
    master             refaz só o master do 4K já renderizado
    preview            540x960 para mandar pelo celular
    publish <folder>   copia vídeo, prévia, POST e capas para a pasta de entrega
Tema: --theme <name> em qualquer comando, senão VE_THEME, senão "theme" no job.json, senão "neutral".
Depois de `base`: python -m common.verify_cut <job> --cut cartoon (tem de bater palavra a palavra).
"""
import json, os, pathlib, re, shutil, subprocess, sys

from common import vetools
from common.cut import VOICE, master_mix
from common.vetools import FF, FP, run
from animation import hf, sounds as _sounds, theme as _theme

KIT = pathlib.Path(__file__).resolve().parent
SAFE = dict(l=70, r=930, t=240, b=1440)          # margem segura do Reels/TikTok/Shorts (px da composição 1080x1920)
SAFE_W = SAFE["r"] - SAFE["l"]
Y_HEAD = {"split": 640, "cartoon": 690}         # centro do bloco do título animado por modo
GAP = 0.42                                      # .hrow gap (em) no template
HALF_R = SAFE["r"] - 540 - 4                    # a linha é centrada em x 540: o lado direito é o limite


def opt(name, default=None, argv=None):
    argv = sys.argv if argv is None else argv
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def _pop_peak(s=2.2, s0=0.35):
    """escala máxima da pop do título: fromTo scale s0→1, ease back.out(s)"""
    f = lambda t: (t - 1) ** 2 * ((s + 1) * (t - 1) + s) + 1
    return s0 + (1 - s0) * max(f(i / 2000) for i in range(2001))


POP_PEAK = _pop_peak()


def shot(t0, t1, mode, scene=None, **o):
    return dict(t=round(t0, 3), d=round(t1 - t0, 3), mode=mode, scene=scene, **o)


def head(t0, t1, rows, **o):
    return dict(t=round(t0, 3), d=round(t1 - t0, 3), rows=rows, **o)


def keys(t0, t1, n, g=-24, k0=0):
    """n toques de tecla espalhados entre t0 e t1 (texto sendo digitado); o tema escolhe o arquivo de cada toque"""
    return [(f"tecla:{k0 + j}", round(t0 + (t1 - t0) * j / max(1, n - 1), 3), g) for j in range(n)]


def face_from_track(path, scale, cy_tol=200, cx_tol=200):
    """face.json do common.face_track (caixas `heads` em px de uma composição 1080x1920 com a câmera vertical em escala 1)
    → FACE do template em px do vídeo da câmera (scale = px da câmera por px da composição: 2 para 2160x3840).
    Descarta os falsos positivos do Haar (largura ±30 % da mediana, centro a menos de cx_tol/cy_tol px da mediana;
    alargue para quem se inclina para a lente ou anda no quadro: cy_tol=300, cx_tol=260)."""
    import numpy as np
    F = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    H = [h for h in F["heads"] if h[1] is not None]
    if not H:
        raise SystemExit(f"{path}: nenhum rosto achado")
    B = np.array([h[1:] for h in H])
    w, cx, cy = B[:, 2] - B[:, 0], (B[:, 0] + B[:, 2]) / 2, (B[:, 1] + B[:, 3]) / 2
    ok = (abs(w / np.median(w) - 1) < 0.3) & (abs(cx - np.median(cx)) < cx_tol) & (abs(cy - np.median(cy)) < cy_tol)
    good = {round(h[0], 3): [round(v * scale, 1) for v in h[1:]] for h, k in zip(H, ok) if k}
    b = [good.get(round(h[0], 3)) for h in F["heads"]]
    med = [round(float(v) * scale, 1) for v in np.median(B[ok], axis=0)]
    return dict(dt=1 / F["fps"], b=b, med=med)


def n_frames(path):
    out = subprocess.run([FP, "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return int(out.split()[0])


def clean_env():
    """ambiente para chamar outro python (o do opencv) a partir de um venv no Windows"""
    env = {k: v for k, v in os.environ.items() if k not in ("__PYVENV_LAUNCHER__", "PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV")}
    env["PYTHONPATH"] = str(vetools.ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


class Measure:
    """mede texto na fonte de título do tema (os tamanhos são calculados aqui e o template só aplica)"""

    def __init__(self, T):
        self.f = T.pil("title", 100)

    def width(self, txt, size):
        return self.f.getlength(txt) * size / 100

    def fit(self, txt, size, maxw=SAFE_W, stroke=0.2):
        """maior tamanho ≤ size em que txt (com o contorno) cabe em maxw"""
        return int(min(size, maxw / (self.width(txt, 100) / 100 + stroke)))

    def row_size(self, words, size, half=HALF_R, stroke=0.2):
        """maior tamanho ≤ size em que cada palavra da linha, no pico da pop (escala sobre o próprio centro), fica a no
        máximo `half` px do centro da linha; mede com o gap real do CSS e o contorno"""
        ws = [self.width(w, 100) / 100 for w in words]
        x, ext = -(sum(ws) + GAP * (len(ws) - 1)) / 2, 0.0
        for w in ws:
            ext = max(ext, abs(x + w / 2) + (w / 2 + stroke / 2) * POP_PEAK)
            x += w + GAP
        return int(min(size, half / ext))


class VOJob:
    """Job só de narração (ele não aparece; narração gravada só em áudio, montada por animation.narration): imita o
    pedaço do Corte que o Kit usa. voice/words.json = {dur, lines: [{id, t0, t1}], words: [{word, start, end, line}]},
    palavras já no tempo da narração. Todos os planos são `cartoon`."""

    def __init__(self, job, product="cartoon", words="voice/words.json", narration="voice/narration.wav"):
        self.JOB = vetools.job_dir(job)
        self.NAME = self.JOB.name
        self.PROD = self.JOB / product
        self.BUILD = self.PROD / "build"
        self.CUT = self.PROD / "cut.json"
        W = json.loads((self.JOB / words).read_text(encoding="utf-8"))
        self.NARR = self.JOB / narration
        self.WORDS, self.LINES = W["words"], {L["id"]: L for L in W["lines"]}
        self.MAIN = round(W["dur"], 3)
        self.SEQ, self.PIECES, self.GRADED, self.VO, self.LUFS = [dict(w=[0, len(self.WORDS) - 1])], [], None, True, -14

    def otime(self, i): return self.WORDS[i]["start"]
    def oend(self, i): return self.WORDS[i]["end"]
    def at(self, i, d=0.0): return round(self.WORDS[i]["start"] + d, 3)
    def wend(self, i, d=0.0): return round(self.WORDS[i]["end"] + d, 3)

    def idx(self, line, k=0):
        """índice global da k-ésima palavra da frase `line` (k negativo conta do fim)"""
        return [i for i, w in enumerate(self.WORDS) if w["line"] == line][k]

    def w(self, line, word, n=0):
        """índice da palavra `word` (sem acento/pontuação/caixa) na frase `line`; n = qual ocorrência"""
        key = lambda s: re.sub(r"[^\w]", "", s.lower())
        ix = [i for i, w in enumerate(self.WORDS) if w["line"] == line and key(w["word"]) == key(word)]
        if len(ix) <= n:
            raise KeyError(f"{word!r} não está na frase {line!r}")
        return ix[n]

    def start(self, line, d=0.0): return round(self.WORDS[self.idx(line, 0)]["start"] + d, 3)
    def end(self, line, d=0.0): return round(self.WORDS[self.idx(line, -1)]["end"] + d, 3)


class Kit:
    def __init__(self, J, slug, title, shots, heads, sfx, scenes, theme=None, fix=None, key=(), face_tol=None,
                 caption_max=2, cap_size=64, broll=(), jump=None):
        self.J, self.SLUG = J, slug
        self.VO = getattr(J, "VO", False)
        self.BUILD = pathlib.Path(J.BUILD)
        self.COMP = self.BUILD / "comp"
        self.SEGS = self.BUILD / "_segs"                    # common.verify_cut lê a base daqui (_segs/cat.mov)
        self.BASE = self.COMP / "assets" / "base.mp4"
        self.FACEJSON = J.PROD / "face.json"
        self.TITLE, self.SHOTS, self.HEADS, self.SFX = title, shots, heads, sfx
        self.SCENES = pathlib.Path(scenes)
        self.FIX = {int(k): v for k, v in (fix or {}).items()}          # palavra → como aparece na legenda
        self.KEY = {k.lower() for k in key}                              # palavras-chave: legenda na cor suave
        self.FACE_TOL = face_tol or {}
        self.CAPMAX, self.CAPSIZE = caption_max, cap_size
        self.BROLL = list(broll)
        self.JUMP = jump
        self.MAIN = J.MAIN
        self.T = _theme.load(theme or opt("--theme"), job=J.JOB)
        self.M = Measure(self.T)
        self.OUT = self.BUILD / f"{slug}_cartoon_4k.mp4"
        self.DRAFT = self.BUILD / f"{slug}_cartoon_draft_1080.mp4"
        self.PREVIEW = self.BUILD / f"{slug}_cartoon_preview_540x960.mp4"

    # ------------------------------------------------------------ base: pedaços + voz tratada (+ trilha do tema)
    def base(self):
        J = self.J
        if J.GRADED is not None and not J.GRADED.exists():
            J.bake()
        J.base(self.SEGS)
        J.save_plan(self.BUILD / "plan.json")
        self.BASE.parent.mkdir(parents=True, exist_ok=True)
        master_mix(self.SEGS / "cat.mov", self.BASE, J.MAIN, J.LUFS, music=self.T.music(),
                   music_gain=self.T.D.get("music_gain", 0.15))
        print(f"\nagora: python -m common.verify_cut {J.NAME} --cut {J.PROD.name}   (tem de bater palavra a palavra)\n"
              f"depois: face, wide, comp, check, snaps")

    # ------------------------------------------------------------ só narração: voz + trilha e câmera vazia
    def voice(self):
        """VOJob: narração tratada como a voz dos Reels + trilha do tema com ducking → comp/assets/voice.m4a no alvo de
        loudness; cam_wide/cam_bg viram um quadro liso pequeno (o template não mostra câmera em plano cartoon)"""
        J, A, M = self.J, self.COMP / "assets", self.MAIN
        A.mkdir(parents=True, exist_ok=True)
        tmp = self.BUILD / "_mix.wav"
        music = self.T.music()
        v = f"{VOICE},loudnorm=I={J.LUFS - 1}:TP=-1.5:LRA=9,aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{M:.3f}"
        if music:
            g = self.T.D.get("music_gain", 0.15)
            fl = (f"[0:a]{v},asplit=2[v][sc];[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={g},atrim=0:{M:.3f},"
                  f"afade=t=in:d=0.3,afade=t=out:st={max(0, M - 0.8):.3f}:d=0.8[m];"
                  f"[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[md];[v][md]amix=inputs=2:duration=first:normalize=0[A]")
            run([FF, "-nostdin", "-v", "error", "-y", "-i", J.NARR, "-stream_loop", "-1", "-i", music, "-filter_complex", fl,
                 "-map", "[A]", "-c:a", "pcm_f32le", "-t", f"{M:.4f}", tmp])
        else:
            run([FF, "-nostdin", "-v", "error", "-y", "-i", J.NARR, "-af", v, "-c:a", "pcm_f32le", "-t", f"{M:.4f}", tmp])
        delta = J.LUFS - vetools.lufs_of(tmp)
        run([FF, "-nostdin", "-v", "error", "-y", "-i", tmp, "-af", f"volume={delta:.2f}dB,alimiter=limit=0.89:level=false",
             "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{M:.4f}", A / "voice.m4a"])
        tmp.unlink()
        color = self.T.color("bg").lstrip("#")
        for name in ("cam_wide.mp4", "cam_bg.mp4"):
            run([FF, "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{color}:s=320x568:r={vetools.FPS}:d={M:.3f}",
                 "-c:v", "libx264", "-preset", "fast", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", A / name])
        print(A / "voice.m4a", f"{M:.2f} s, {vetools.lufs_of(A / 'voice.m4a'):.1f} LUFS")

    # ------------------------------------------------------------ rosto
    def face(self):
        if not self.BASE.exists():
            raise SystemExit("rode 'base' antes de 'face'")
        run([vetools.cv2_python(), "-m", "common.face_track", self.BASE, self.FACEJSON, "--sheet", self.BUILD / "face_sheet.jpg"],
            env=clean_env(), cwd=str(vetools.ROOT))
        print(self.FACEJSON, "·", self.BUILD / "face_sheet.jpg", "(confira a caixa da cabeça na folha)")

    def face_data(self, cam_w):
        if self.VO or all(s["mode"] == "cartoon" for s in self.SHOTS):
            return dict(dt=1.0, b=[], med=[0, 0, 1, 1])
        if not self.FACEJSON.exists():
            raise SystemExit("rode 'face' antes de 'comp' (há planos com câmera)")
        return face_from_track(self.FACEJSON, cam_w / 1080, **self.FACE_TOL)

    # ------------------------------------------------------------ câmera larga: a câmera da base, sem crop
    def wide(self):
        A = self.COMP / "assets"
        A.mkdir(parents=True, exist_ok=True)
        cat = self.SEGS / "cat.mov"
        if not cat.exists() or not self.BASE.exists():
            raise SystemExit("rode 'base' antes de 'wide'")
        cam = A / "cam_wide.mp4"
        run([FF, "-nostdin", "-v", "error", "-y", "-i", cat, "-map", "0:v", "-c:v", "copy", "-movflags", "+faststart", cam])
        run([FF, "-nostdin", "-v", "error", "-y", "-i", cam, "-vf", "scale=640:-2", "-c:v", "libx264", "-preset", "fast", "-crf", "26",
             "-movflags", "+faststart", A / "cam_bg.mp4"])
        run([FF, "-nostdin", "-v", "error", "-y", "-i", self.BASE, "-vn", "-c:a", "copy", A / "voice.m4a"])
        n, nb = n_frames(cam), n_frames(self.BASE)
        print(cam, f"{n} quadros (base: {nb})")
        if n != nb:
            raise SystemExit("a câmera larga não tem os mesmos quadros da base: fora de sincronia")

    # ------------------------------------------------------------ legenda: 1–2 palavras, ≤ 14 letras
    def captions(self, total=None):
        J, groups, cur = self.J, [], []
        total = total or self.MAIN
        for s in J.SEQ:
            for i in range(s["w"][0], s["w"][1] + 1):
                t = J.otime(i)
                if t is None or t >= total:
                    continue
                raw = self.FIX.get(i, J.WORDS[i]["word"])
                txt = raw.rstrip(".,…;:").replace("...", "").upper()
                if not txt:
                    continue
                nchar = sum(len(w["w"]) + 1 for w in cur) + len(txt)
                if cur and (len(cur) >= self.CAPMAX or nchar > 14 or t - cur[-1]["e"] > 0.3):
                    groups.append(cur); cur = []
                core = re.sub(r"[?!,.]", "", txt.lower())
                cur.append(dict(w=txt, t=t, e=J.oend(i), k=core in self.KEY))
                if raw.endswith((".", ",", "?", "!", "…")):
                    groups.append(cur); cur = []
            if cur:
                groups.append(cur); cur = []
        # um grupo não atravessa a troca de plano (a legenda muda de altura entre split e tela cheia)
        cuts = sorted({round(s["t"], 3) for s in self.SHOTS})
        parts = []
        for g in groups:
            c = []
            for w in g:
                if c and any(c[-1]["t"] < x <= w["t"] for x in cuts):
                    parts.append(c); c = []
                c.append(w)
            parts.append(c)
        out = []
        for p in parts:
            txt = " ".join(w["w"] for w in p)
            sh = self.shot_at(p[0]["t"])
            # nasce no plano da sua 1ª palavra (nunca 1 quadro antes, no plano anterior) e morre no fim dele
            t = max(p[0]["t"] - 0.04, sh["t"], 0.0)
            e = min(p[-1]["e"] + 0.12, sh["t"] + sh["d"] - 0.02)
            out.append(dict(t=round(t, 3), e=round(e, 3), words=p, size=self.M.fit(txt, self.CAPSIZE, 2 * HALF_R / 1.12), mode=sh["mode"]))
        for a, b in zip(out, out[1:]):
            a["e"] = round(min(a["e"], b["t"] - 0.02), 3)
        if out:
            out[-1]["e"] = round(min(out[-1]["e"], total), 3)
        return out

    def cuts(self):
        """jump cuts no tempo da base: emendas entre pedaços que não são contínuos na câmera"""
        P = getattr(self.J, "PIECES", []) or []
        return [round(p["t0"], 3) for k, p in enumerate(P) if k and abs(p["a0"] - P[k - 1]["a1"]) > 1e-3]

    def shot_at(self, t):
        for s in self.SHOTS:
            if s["t"] - 1e-6 <= t < s["t"] + s["d"]:
                return s
        return self.SHOTS[-1] if t >= self.SHOTS[-1]["t"] else self.SHOTS[0]

    def heads(self, total=None):
        out = []
        for h in self.HEADS:
            if total and h["t"] >= total:
                continue
            mode = next((s["mode"] for s in self.SHOTS if s["t"] - 1e-6 <= h["t"] + 0.01 < s["t"] + s["d"]), "split")
            rows = []
            for row in h["rows"]:
                size = self.M.row_size([w[0] for w in row], h.get("size", 82)) if not h.get("sizes") else h["sizes"][len(rows)]
                rows.append(dict(size=size, words=[dict(w=w[0], c=w[1], at=round(w[2], 3)) for w in row]))
            hgt = sum(r["size"] * 1.04 for r in rows) + 4 * (len(rows) - 1)
            out.append(dict(t=round(h["t"], 3), d=round(h["d"], 3), name=h.get("name", rows[0]["words"][0]["w"]), rows=rows,
                            hgt=round(hgt, 1), y=h.get("y", Y_HEAD.get(mode, 650)), out=h.get("out", "fade")))
        return out

    def title(self):
        l1, l2 = self.TITLE
        size = min(54, self.M.fit(l1, 54, 880, 0), self.M.fit(l2, 54, 880, 0))
        top = 428 - 46 - 2 * size * 1.16           # as duas linhas assentadas no fim da faixa (acima da emenda)
        return dict(l1=l1, l2=l2, size=size, top=round(max(250, top), 1))

    def grain(self):
        import numpy as np, cv2
        rng = np.random.default_rng(7)
        n = rng.normal(128, 46, (746, 540)).clip(0, 255).astype(np.uint8)
        cv2.imwrite(str(self.COMP / "assets" / "grain.png"), np.dstack([n, n, n, np.full_like(n, 90)]))

    # ------------------------------------------------------------ composição
    def comp(self, argv=()):
        C, T = self.COMP, self.T
        total = round(min(self.MAIN, float(opt("--until", argv=argv))), 3) if "--until" in argv else self.MAIN
        if not (C / "assets" / "cam_wide.mp4").exists():
            raise SystemExit("rode 'wide' antes de 'comp'" if not self.VO else "rode 'base' antes de 'comp'")
        hf.prepare(C, plugins=("DrawSVGPlugin",))
        T.copy_fonts(C / "assets" / "fonts")
        self.grain()
        S = _sounds.Sounds(T)
        ev = [(S.keystroke(int(n.split(":")[1])) if n.startswith("tecla:") else n, t, g) for n, t, g in self.SFX]
        audio = S.audio_tags(C, ev, total)
        bhtml, bjs = "", []
        for i, b in enumerate(self.BROLL):
            if b["t"] >= total:
                continue
            src = pathlib.Path(b["src"])
            src = src if src.is_absolute() else self.J.JOB / src
            dst = C / "assets" / f"broll_{b['id']}{src.suffix}"
            if not dst.exists() or dst.stat().st_size != src.stat().st_size or dst.stat().st_mtime < src.stat().st_mtime:
                shutil.copy(src, dst)
            d = min(b["d"], total - b["t"])
            ms = f' data-media-start="{b["off"]:.3f}"' if b.get("off") else ""      # off: segundo do arquivo no instante t
            bhtml += (f'<div class="broll" id="br_{b["id"]}"><video id="brv_{b["id"]}" class="clip" src="assets/{dst.name}" muted playsinline '
                      f'data-start="{b["t"]:.3f}" data-duration="{d:.3f}"{ms} data-track-index="{300 + i}"></video></div>')
            bjs.append(dict(id=b["id"], t=round(b["t"], 3), d=round(d, 3), pos=b.get("pos", {}), push=b.get("push", 0),
                            box=b.get("box"), fit=b.get("fit"), radius=b.get("radius", 0)))
        p = vetools.probe(C / "assets" / "cam_wide.mp4")
        w, h = p["w"], p["h"]
        shots = []
        for s in self.SHOTS:
            if s["t"] >= total - 1e-3:
                continue
            shots.append(dict(s, t=round(s["t"], 3), d=round(min(s["t"] + s["d"], total) - s["t"], 3)))
        js = T.js() + (KIT / "cartoon.js").read_text(encoding="utf-8") + "\n" + self.SCENES.read_text(encoding="utf-8")
        caps, heads = self.captions(total), self.heads(total)
        vig = ",".join(str(round(v * 0.45)) for v in T.rgb("bg"))
        html = (KIT / "template.html").read_text(encoding="utf-8")
        for k, v in {"/*__THEME_CSS__*/": T.css(), "/*__SCENES__*/": js, "__CAMW__": str(w), "__CAMH__": str(h),
                     "__TOTAL__": f"{total:.3f}", "__MAIN__": f"{total:.3f}", "__AUDIO__": audio,
                     "__SHOTS__": json.dumps(shots, ensure_ascii=False), "__HEADS__": json.dumps(heads, ensure_ascii=False),
                     "__CAPS__": json.dumps(caps, ensure_ascii=False), "__FACE__": json.dumps(self.face_data(w)),
                     "__CAMV__": json.dumps(dict(w=w, h=h)), "__TITLE__": json.dumps(self.title(), ensure_ascii=False),
                     "__BROLL_HTML__": bhtml, "__BROLL__": json.dumps(bjs), "__CUTS__": json.dumps(self.cuts()),
                     "__JUMP__": json.dumps(self.JUMP), "__VIG__": vig}.items():
            html = html.replace(k, v)
        (C / "index.html").write_text(html, encoding="utf-8")
        (C / "_kit.json").write_text(json.dumps(dict(theme=T.NAME, total=total, main=self.MAIN)), encoding="utf-8")
        modes = {}
        for s in shots:
            modes[s["mode"]] = modes.get(s["mode"], 0) + s["d"]
        print(C / "index.html", f"tema {T.NAME} · {total:.2f} s ·", len(shots), "planos",
              {k: f"{v / total:.0%}" for k, v in modes.items()}, "·", len(heads), "títulos ·", len(caps), "legendas ·",
              audio.count("<audio"), "sons")
        # nada novo na tela por mais de 1,5 s (sem contar a legenda e a animação de dentro das cenas)
        ts = sorted({round(s["t"], 2) for s in shots} | {round(w[2], 2) for h in self.HEADS for r in h["rows"] for w in r} |
                    {round(v, 2) for s in shots for v in (s.get("b") or {}).values() if isinstance(v, (int, float))})
        gaps = sorted(((round(b - a, 2), a) for a, b in zip(ts, ts[1:] + [total]) if b <= total), reverse=True)[:4]
        print("maiores intervalos sem nada novo (s, em):", gaps)

    def _comp_info(self):
        f = self.COMP / "_kit.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else dict(theme=self.T.NAME, total=self.MAIN, main=self.MAIN)

    # ------------------------------------------------------------ conferir, quadros, render
    def check(self):
        hf.check(self.COMP)
        print("layout ok: rosto livre, tudo dentro da margem")

    def snaps(self, tempos=()):
        info = self._comp_info()
        total = info["total"]
        tempos = [t for t in tempos if t < total] or [round(i * total / 24 + 0.4, 2) for i in range(24) if i * total / 24 + 0.4 < total]
        out = self.BUILD / f"snaps_{info['theme']}"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        hf.snapshot(self.COMP, tempos, out)
        pngs = sorted(out.rglob("*.png"))
        tiles = []
        for k, f in enumerate(pngs):
            o = out / f"_t{k:03d}.png"
            tt = tempos[k] if len(pngs) == len(tempos) else k
            run([FF, "-nostdin", "-v", "error", "-y", "-i", f, "-vf", "scale=270:480," + vetools.drawtext(f"{tt:.2f}"), o])
            tiles.append(o)
        if tiles:
            vetools.contact_sheet(tiles, out / "sheet.jpg", min(8, len(tiles)), out)
        print(out / "sheet.jpg", f"({len(pngs)} quadros, tema {info['theme']})")

    def render(self, draft=False):
        info = self._comp_info()
        partial = info["total"] < info["main"] - 0.05
        out = self.DRAFT if draft else self.OUT
        if partial:
            out = out.with_name(out.stem + f"_until{info['total']:.0f}s.mp4")
        hf.render(self.COMP, out, vertical=True, draft=draft)
        if not draft:
            hf.master(out, getattr(self.J, "LUFS", -14))
        p = vetools.probe(out)
        print(f"{out.name}: {p['w']}x{p['h']}, {p['dur']:.2f} s (composição {info['total']:.2f} s, tema {info['theme']})")
        return out

    def preview(self):
        src = self.OUT if self.OUT.exists() else self.DRAFT
        if not src.exists():
            raise SystemExit("nada renderizado ainda: render (ou render --draft)")
        hf.preview(src, self.PREVIEW)

    def publish(self, folder):
        dst = pathlib.Path(folder)
        dst.mkdir(parents=True, exist_ok=True)
        covers = self.J.JOB / "covers"
        files = [self.OUT, self.PREVIEW, self.J.PROD / f"{self.SLUG}_POST.txt"]
        files += sorted(covers.glob(f"{self.SLUG}_cover*_4k.png")) + sorted(covers.glob(f"{self.SLUG}_cover*_1280.jpg"))
        for f in files:
            if not f.exists():
                print("  falta:", f)
            else:
                shutil.copy(f, dst / f.name)
                print(dst / f.name)

    def main(self, argv=None):
        argv = sys.argv if argv is None else argv
        args = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--theme", "--until"))]
        cmd = args[1] if len(args) > 1 else "comp"
        if cmd == "base": self.voice() if self.VO else self.base()
        elif cmd == "voice": self.voice()
        elif cmd == "face": print("só narração: sem rosto") if self.VO else self.face()
        elif cmd == "wide": self.voice() if self.VO else self.wide()
        elif cmd == "comp": self.comp(argv)
        elif cmd == "check": self.check()
        elif cmd == "snaps": self.snaps([float(x) for a in args[2:] for x in a.split(",") if x])
        elif cmd == "render": self.render(draft="--draft" in argv)
        elif cmd == "master": hf.master(self.OUT, getattr(self.J, "LUFS", -14))
        elif cmd == "preview": self.preview()
        elif cmd in ("publish", "publish"):
            if len(args) < 3:
                raise SystemExit("publicar <pasta>")
            self.publish(args[2])
        else:
            raise SystemExit(__doc__)
