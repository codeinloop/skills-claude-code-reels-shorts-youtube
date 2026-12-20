"""Palestra filmada por UMA câmera fixa no fundo da sala → entrega 4K 16:9, sem editor.

A câmera nunca se mexe, então cada "câmera" é um recorte do quadro 4K ampliado de volta a 4K:
  wide  o quadro inteiro (palco + plateia)
  two   quem fala + a tela, as primeiras fileiras embaixo (2400x1350 por padrão)
  spk   quem fala (1600x900; no púlpito, 1248x702 à esquerda da tela, para nenhum slide sair cortado ao meio)
  scr   a tela / parede de LED (16:9 em volta de WALL)
O que fica é o corte (palestra/cut.json, common.cut: faixas de palavras; pausas > gap viram corte com pad_in de ar; "end"
segura o plano depois da última palavra, para o aplauso). Os enquadramentos são automáticos: uma troca de slide abre na
tela, trechos longos se dividem em fim de frase e alternam os enquadramentos, e a troca de enquadramento esconde todo
corte no tempo (um corte no tempo nunca mantém o enquadramento). FORCE e ZONES (talk.py) mandam onde o conteúdo pede.
Quem passa na frente da câmera (≈1 s) vira 2,5 s na tela, com a tela congelada no último quadro limpo enquanto a pessoa
passa; alguém parado na frente da lente por segundos não tem conserto além de cortar a frase.

uso (raiz do repo, python do venv do WhisperX: numpy + cv2):
    python -m long.talk <job> frames | track | ocl | passes     leituras do vídeo (long/talk/analysis.py)
    python -m long.talk <job> plan                                 tomadas → palestra/build/plan.json + plan.txt
    python -m long.talk <job> sheet                                um quadro por tomada → palestra/build/sheet_NN.jpg
    python -m long.talk <job> base [a b]                           tomadas a..b em 4K; build/_segs/cat.mov (verify_cut)
    python -m long.talk <job> master                               voz tratada, −14 LUFS → palestra/final/<slug>_4k.mp4
    python -m long.talk <job> preview                              1280x720
Antes de cada etapa pesada: bake da LUT (common.cut / bash common/bake_grade.sh) para media/cam_709.mov — tudo depois dele
decodifica na GPU. Verificação: python -m common.verify_cut <job> --cut palestra.
"""
import importlib.util, json, math, pathlib, statistics, subprocess, sys
from collections import Counter

from common import vetools
from common.cut import Cut, master_mix
from common.vetools import FF

OW, OH = 3840, 2160
LEAD = 0.01

DEFAULT = dict(
    WALL=(1256, 736, 2764, 1490),      # a tela / parede de LED no quadro 4K (x0, y0, x1, y1)
    BAND=(650, 1650),                   # linhas do quadro 4K com o palco (cabeças de quem anda nele)
    HEAD=(730, 1050),                  # altura (y 4K) de uma cabeça em pé no palco; fora disso é plateia/teto
    AUDIENCE_Y=1296,                      # daqui para baixo: cabeças da plateia sentada (não contam como passagem)
    IGNORE_X=[(0, 520)],                # faixas x 4K onde há gente sentada de lado (equipe, intérprete)
    FACE_PX=(40, 130),                  # tamanho de um rosto no 4K (min, max)
    DEFAULT_SPEAKER=(850, 886),           # onde quem fala costuma ficar, quando o track não vê ninguém
    STEP=2,                             # s entre quadros da faixa (track)
    SLIDE_THRESHOLD=6,                      # diferença média na tela que conta como troca de slide
    TWO=dict(w=2400, y=420),             # enquadramento two: largura, y do topo
    SPK=dict(w=1600, lift_by=290),          # spk: largura; a cabeça fica `sobe` px abaixo do topo
    LECTERN=dict(w=1248, margin=250, lift_by=230),   # spk no púlpito (à esquerda da tela, `margem` px antes dela)
    SCR=None,                            # (w, h, x, y) da tela; None = 16:9 em volta de WALL
    FORCE=[],                            # [(t0, t1, enquadramento)] em s da câmera: a tomada cujo meio cai dentro usa este
    ZONES=[],                            # [(t0, t1, [ciclo])]: outro ciclo de enquadramentos nesse trecho
    CYCLE=["two", "spk", "two", "wide", "spk"],
    MAXSHOT=14.0, MINSHOT=4.0, TARGETS=[9, 12, 7, 11, 8],
    MAX_SLIDE=10.0,                      # uma tomada na tela depois de uma troca de slide dura até isso
    SCREEN_CUT=2.5,                      # duração da ida à tela que esconde quem passa na frente
    SLUG=None,
)


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def tc(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


class Talk:
    def __init__(self, job, cut="talk"):
        self.C = Cut(job, f"{cut}/cut.json")
        self.J, self.PROD = self.C.JOB, self.C.PROD
        self.BUILD, self.FIN = self.PROD / "build", self.PROD / "final"
        self.FPS = self.C.FPS
        self.CAM = self.C.GRADED
        self.W = self.C.WORDS
        self.CFG = dict(DEFAULT)
        f = self.PROD / "talk.py"
        if f.exists():
            spec = importlib.util.spec_from_file_location(f"palestra_{self.J.name.replace('-', '_')}", f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            self.CFG.update({k: getattr(m, k) for k in DEFAULT if hasattr(m, k)})
        self.SLUG = self.CFG["SLUG"] or self.C.SPEC.get("slug") or self.J.name.replace("-", "_")
        tj, oj, pj = self.PROD / "track.json", self.PROD / "occl.json", self.PROD / "passes.json"
        self.TRK = json.load(open(tj)) if tj.exists() else None
        self.OCC = json.load(open(oj)) if oj.exists() else None
        self.PASSES = json.load(open(pj)) if pj.exists() else []

    def f(self, t):
        return int(round(t * self.FPS))

    # ------------------------------------------------------------ leituras
    def runs(self):
        """os pedaços do corte (frames da câmera), juntando os que se tocam no bruto"""
        out = []
        for p in self.C.PIECES:
            f0, f1 = self.f(p["a0"]), self.f(p["a1"])
            if out and abs(f0 - out[-1][1]) <= 0:
                out[-1][1] = f1
            else:
                out.append([f0, f1])
        return out

    def phrases(self):
        return [int((self.W[i + 1]["start"] - 0.12) * self.FPS + 1e-6) for i in range(len(self.W) - 1)
                if self.W[i]["word"].rstrip()[-1:] in ".?!"]

    def slides(self):
        if not self.TRK:
            return []
        st, out = self.TRK["step"], []
        for i, v in enumerate(self.TRK["slide"]):
            if v > self.CFG["SLIDE_THRESHOLD"]:
                t = i * st - st / 2
                if not out or t - out[-1] > 5:
                    out.append(t)
        return [int(t * self.FPS) for t in out]

    def speaker(self, f0, f1):
        if not self.TRK:
            return self.CFG["DEFAULT_SPEAKER"]
        st = self.TRK["step"]
        i0, i1 = int(f0 / self.FPS / st), int(f1 / self.FPS / st) + 1
        X, Y = self.TRK["x"], self.TRK["y"]
        for grow in range(0, 40):
            xs = [(x, y) for x, y in zip(X[max(0, i0 - grow): i1 + grow], Y[max(0, i0 - grow): i1 + grow]) if x]
            if len(xs) >= (3 if grow < 8 else 1):
                return statistics.median(p[0] for p in xs), statistics.median(p[1] for p in xs)
        return self.CFG["DEFAULT_SPEAKER"]

    def crop(self, fr, f0=0, f1=0):
        """enquadramento → (w, h, x, y) no quadro 4K"""
        C = self.CFG
        x0, y0, x1, y1 = C["WALL"]
        if fr == "wide":
            return (OW, OH, 0, 0)
        if fr == "scr":
            if C["SCR"]:
                return tuple(C["SCR"])
            w = math.ceil(max((x1 - x0) * 1.06, (y1 - y0) * 1.19 * 16 / 9) / 16) * 16
            h = w * 9 // 16
            x = min(max((x0 + x1) // 2 - w // 2, 0), OW - w)
            y = min(max(round((y0 + y1) / 2 - h / 2), 0), OH - h)
            return (w, h, x // 2 * 2, y // 2 * 2)
        sx, sy = self.speaker(f0, f1)
        left = sx < (x0 + x1) / 2
        if fr == "spk":
            P = C["LECTERN"]
            if left and sx < x0 - P["margin"]:           # no púlpito: tudo à esquerda da tela
                w = P["w"]; h = w * 9 // 16
                return (w, h, max(0, x0 - w - 4) // 2 * 2, int(min(max(sy - P["lift_by"], 0), OH - h)) // 2 * 2)
            w = C["SPK"]["w"]; h = w * 9 // 16
            x, y = sx - w / 2, sy - C["SPK"]["lift_by"]
            return (w, h, int(min(max(x, 0), OW - w)) // 2 * 2, int(min(max(y, 0), OH - h)) // 2 * 2)
        w = C["TWO"]["w"]; h = w * 9 // 16
        x = min(sx, x0) - 290 if left else max(sx, x1) + 290 - w
        return (w, h, int(min(max(x, 0), OW - w)) // 2 * 2, min(C["TWO"]["y"], OH - h))

    def blocked(self, fr, f0, f1):
        """segundos da tomada em que alguém passando na frente da câmera cobre parte deste enquadramento"""
        if self.OCC is None:
            return 0.0
        w, h, x, y = self.crop(fr, f0, f1)
        bw = OW / self.OCC["bins"]
        bits = sum(1 << k for k in range(self.OCC["bins"]) if k * bw < x + w and (k + 1) * bw > x)
        i0, i1 = int(f0 / self.FPS * self.OCC["fps"]), int(f1 / self.FPS * self.OCC["fps"]) + 1
        return sum(1 for m in self.OCC["mask"][i0:i1] if m & bits) / self.OCC["fps"]

    def cycle(self, t):
        for a, b, c in self.CFG["ZONES"]:
            if a <= t < b:
                return c
        return self.CFG["CYCLE"]

    # ------------------------------------------------------------ tomadas
    def takes(self):
        C, FPS = self.CFG, self.FPS
        P = self.runs()
        sent, slides = self.phrases(), self.slides()
        out, n, prev = [], 0, None
        for pi, (s, e) in enumerate(P):
            opens = any(s - 4 * FPS <= f <= s + 1.5 * FPS for f in slides) and (e - s) / FPS > 6
            bounds = [(s, opens)] + [(f, True) for f in slides if s + 1.5 * FPS < f < e - 3 * FPS]
            cuts = []
            for (b0, sl), b1 in zip(bounds, [b[0] for b in bounds[1:]] + [e]):
                cur, is_sl = b0, sl
                while True:
                    limit = C["MAX_SLIDE"] if is_sl else C["MAXSHOT"]
                    if (b1 - cur) / FPS <= limit:
                        cuts.append((cur, b1, is_sl)); break
                    tgt = cur + (7 if is_sl else C["TARGETS"][n % len(C["TARGETS"])]) * FPS
                    cand = [f for f in sent if cur + (4.5 if is_sl else 5) * FPS <= f <= b1 - C["MINSHOT"] * FPS]
                    nxt = min(cand, key=lambda f: abs(f - tgt)) if cand else None
                    if nxt is None or (nxt - cur) / FPS > 22:
                        nxt = int(min(tgt, b1 - C["MINSHOT"] * FPS)) if (b1 - cur) / FPS > 22 else None
                    if nxt is None:
                        cuts.append((cur, b1, is_sl)); break
                    cuts.append((cur, nxt, is_sl)); n += 1
                    cur, is_sl = nxt, False
            for f0, f1, sl in cuts:
                mid = (f0 + f1) / 2 / FPS
                fr = next((x for a, b, x in C["FORCE"] if a <= mid < b), None)
                if fr is None:
                    cyc = self.cycle(mid)
                    if sl and cyc is C["CYCLE"]:
                        fr = "scr"
                    else:
                        fr = cyc[n % len(cyc)]; n += 1
                        if fr == prev:
                            fr = cyc[n % len(cyc)]; n += 1
                occ = self.blocked(fr, f0, f1)
                if occ:                                         # alguém passa na frente: o enquadramento que desvia
                    alt = min((x for x in ("spk", "two", "scr", "wide") if x != prev or out[-1]["f1"] != f0),
                              key=lambda x: self.blocked(x, f0, f1))
                    if self.blocked(alt, f0, f1) < occ:
                        fr = alt
                if fr == prev and out and out[-1]["f1"] != f0:  # um corte no tempo nunca mantém o enquadramento
                    fr = next(x for x in ("two", "spk", "wide") if x != prev)
                if fr == prev and out and out[-1]["f1"] == f0:  # mesmo enquadramento, mesma tomada: uma só
                    out[-1]["f1"] = f1
                    out[-1]["crop"] = self.crop(fr, out[-1]["f0"], f1)
                    continue
                out.append(dict(piece=pi, f0=f0, f1=f1, fr=fr, crop=self.crop(fr, f0, f1), occ=self.blocked(fr, f0, f1)))
                prev = fr
        out = self.screen_visits(out)
        t = 0
        for k, s in enumerate(out):
            s["k"], s["t0"] = k, round(t / FPS, 3)
            t += s["f1"] - s["f0"]
        return out, t / FPS

    def screen_visits(self, S):
        """quem passa na frente da câmera em menos de 1 s: nesse segundo (±1 s) o vídeo está na tela, e a própria tela fica
        parada no último quadro limpo (`holds`, frames da câmera) enquanto a pessoa está na frente dela"""
        FPS = self.FPS
        MINP, DUR = 2 * FPS, int(self.CFG["SCREEN_CUT"] * FPS)
        for P in self.PASSES:
            if not P["wall"]:
                continue
            fa, fb = int(P["wall"][0] * FPS), math.ceil(P["wall"][1] * FPS)
            i = next((k for k, s in enumerate(S) if s["f0"] <= fa < s["f1"]), None)
            if i is None:
                continue
            lo = i
            while lo and S[lo - 1]["f1"] == S[lo]["f0"]:
                lo -= 1
            hi = i
            while hi + 1 < len(S) and S[hi + 1]["f0"] == S[hi]["f1"]:
                hi += 1
            ps, pe = S[lo]["f0"], S[hi]["f1"]
            fb = min(fb, pe)
            c0, c1 = max(ps, fa - FPS), min(pe, fb + FPS)
            c1 = min(pe, max(c1, c0 + DUR))
            c0 = max(ps, min(c0, c1 - DUR))
            for s in S[lo:hi + 1]:                          # sem tomada-fiapo ao lado da ida à tela
                if s["f0"] < c0 < s["f1"] and c0 - s["f0"] < MINP:
                    c0 = s["f0"]
                if s["f0"] < c1 < s["f1"] and s["f1"] - c1 < MINP:
                    c1 = s["f1"]
            new = []
            for s in S[lo:hi + 1]:
                if s["f1"] <= c0 or s["f0"] >= c1:
                    new.append(s); continue
                if s["f0"] < c0:
                    new.append(dict(s, f1=c0, holds=[h for h in s.get("holds", []) if h[1] <= c0]))
                if s["f0"] <= c0 < s["f1"] or (s["f0"] >= c0 and not any(x.get("cut") == (c0, c1) for x in new)):
                    new.append(dict(piece=s["piece"], f0=c0, f1=c1, fr="scr", holds=[[fa, fb]], cut=(c0, c1)))
                if s["f1"] > c1:
                    new.append(dict(s, f0=c1, holds=[h for h in s.get("holds", []) if h[0] >= c1]))
            for s in S[lo:hi + 1]:
                if s["fr"] == "scr" and s["f0"] >= c0 and s["f1"] <= c1:
                    next(x for x in new if x.get("cut") == (c0, c1))["holds"] += s.get("holds", [])
            merged = []
            for s in new:
                if merged and merged[-1]["fr"] == s["fr"] and merged[-1]["f1"] == s["f0"]:
                    merged[-1]["f1"] = s["f1"]
                    merged[-1]["holds"] = merged[-1].get("holds", []) + s.get("holds", [])
                else:
                    merged.append(s)
            S[lo:hi + 1] = merged
        for s in S:
            s.pop("cut", None)
            s["crop"] = self.crop(s["fr"], s["f0"], s["f1"])
            s["occ"] = self.blocked(s["fr"], s["f0"], s["f1"]) if s["fr"] != "scr" else 0.0
            s["holds"] = sorted(s.get("holds", []))
        return S

    # ------------------------------------------------------------ comandos
    def plan(self):
        S, total = self.takes()
        lines = []
        for s in S:
            w0 = next((i for i, w in enumerate(self.W) if w["start"] >= s["f0"] / self.FPS), len(self.W) - 1)
            txt = " ".join(w["word"] for w in self.W[w0:w0 + 7])
            cont = s["k"] and S[s["k"] - 1]["f1"] == s["f0"]
            lines.append(f'{s["k"]:3d} {tc(s["t0"]):>7} cam {tc(s["f0"] / self.FPS):>7}-{tc(s["f1"] / self.FPS):>7} '
                         f'{(s["f1"] - s["f0"]) / self.FPS:5.1f}s {s["fr"]:4s} {str(s["crop"][2:]):12s} {"" if cont else "✂ "}'
                         + (f'OCL {s["occ"]:.1f}s ' if s.get("occ") else "")
                         + ("PARADA " + ",".join(f"{(b - a) / self.FPS:.1f}" for a, b in s["holds"]) + "s " if s.get("holds") else "")
                         + txt)
        c = Counter()
        for s in S:
            c[s["fr"]] += (s["f1"] - s["f0"]) / self.FPS
        lines.append(f"{len(S)} tomadas, {tc(total)} no total; " + ", ".join(f"{k} {v / total:.0%}" for k, v in c.items())
                     + ("" if self.TRK else "  (sem track.json: quem fala fica em DEFAULT_SPEAKER e não há troca de slide)"))
        self.BUILD.mkdir(parents=True, exist_ok=True)
        json.dump(S, open(self.BUILD / "plan.json", "w"), indent=0)
        (self.BUILD / "plan.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines[-40:]) if len(lines) > 40 else "\n".join(lines))
        return S

    def sheet(self):
        S, _ = self.takes()
        d = self.BUILD / "_contact"
        d.mkdir(parents=True, exist_ok=True)
        per = 40
        for p in range(0, len(S), per):
            stills = []
            for s in S[p:p + per]:
                fr_ = s["f0"] + min(s["f1"] - s["f0"], 3 * self.FPS) // 2
                for ha, hb in s.get("holds", []):          # tela parada: o quadro que a base mostra
                    if ha <= fr_ < hb:
                        fr_ = ha - 1 if ha > s["f0"] else hb
                t = fr_ / self.FPS
                w, h, x, y = s["crop"]
                f = d / f"{s['k']:04d}.png"
                vetools.run([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", self.CAM, "-frames:v", "1", "-vf",
                             f"crop={w}:{h}:{x}:{y},scale=480:270,"
                             + vetools.drawtext(f"{s['k']} {tc(s['t0']).replace(':', 'm')} {s['fr']} "
                                                f"{(s['f1'] - s['f0']) / self.FPS:.0f}s"), f])   # ':' quebra o drawtext
                stills.append(f)
            vetools.contact_sheet(stills, self.BUILD / f"sheet_{p // per:02d}.jpg", 5, d)

    def base(self, a=None, b=None):
        S, total = self.takes()
        dd = self.BUILD / "takes"
        dd.mkdir(parents=True, exist_ok=True)
        a = 0 if a is None else a
        b = len(S) - 1 if b is None else b
        hw = ["-hwaccel", "cuda"] if vetools.hwenc() == "nvenc" else vetools.hwdec_args()
        for s in S[a:b + 1]:
            k = s["k"]
            out = dd / f"s{k:04d}.mov"
            nf = s["f1"] - s["f0"]
            dur, t0 = nf / self.FPS, s["f0"] / self.FPS
            cont_in = k and S[k - 1]["f1"] == s["f0"]
            cont_out = k + 1 < len(S) and S[k + 1]["f0"] == s["f1"]
            w, h, x, y = s["crop"]
            fl = (f"[0:v]fps={self.FPS},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=2,trim=end_frame={nf},setpts=PTS-STARTPTS,"
                  f"crop={w}:{h}:{x}:{y}[c0];")
            for n, (ha, hb) in enumerate(s.get("holds", [])):    # tela parada enquanto alguém passa na frente da câmera
                first, last = ha - s["f0"], hb - s["f0"] - 1
                fl += (f"[c{n}]split[h{n}a][h{n}b];[h{n}a][h{n}b]freezeframes=first={first}:last={last}:"
                       f"replace={first - 1 if first > 0 else last + 1}[c{n + 1}];")
            fl += f"[c{len(s.get('holds', []))}]{'' if s['fr'] == 'wide' else f'scale={OW}:{OH}:flags=lanczos,'}setsar=1,format=yuv420p[V];"
            fl += (f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim={LEAD}:{dur + LEAD:.4f},asetpts=PTS-STARTPTS,apad,"
                   f"atrim=0:{dur:.4f}" + ("" if cont_in else ",afade=t=in:d=0.02")
                   + ("" if cont_out else f",afade=t=out:st={max(0, dur - 0.03):.4f}:d=0.03") + "[A]")
            vetools.run([FF, "-nostdin", "-v", "error", "-y"] + hw + ["-ss", f"{t0 - LEAD:.4f}", "-t", f"{dur + LEAD + 0.1:.4f}",
                         "-i", self.CAM, "-filter_complex", fl, "-map", "[V]", "-map", "[A]"] + vetools.delivery_vcodec(self.FPS)
                        + ["-c:a", "pcm_s16le", out])
            print(f"  s{k:04d} {s['fr']:4s} {tc(s['t0'])} {dur:5.1f}s", flush=True)
        files = [dd / f"s{s['k']:04d}.mov" for s in S]
        if all(f.exists() for f in files):
            segs = self.BUILD / "_segs"
            segs.mkdir(exist_ok=True)
            vetools.concat(files, segs / "cat.mov")
            print(f"build/_segs/cat.mov: {tc(vetools.dur(segs / 'cat.mov'))} (plano {tc(total)}) → "
                  f"python -m common.verify_cut {self.J.name} --cut palestra")
        else:
            print(f"faltam {sum(1 for f in files if not f.exists())} tomadas para o cat.mov")

    def master(self):
        S, total = self.takes()
        cat = self.BUILD / "_segs" / "cat.mov"
        if not cat.exists():
            sys.exit("falta build/_segs/cat.mov (rode base)")
        self.FIN.mkdir(parents=True, exist_ok=True)
        out = self.FIN / f"{self.SLUG}_4k.mp4"
        master_mix(cat, out, total, self.C.LUFS)
        print(out, tc(total))

    def preview(self):
        src = self.FIN / f"{self.SLUG}_4k.mp4"
        dst = self.FIN / f"{self.SLUG}_preview_720p.mp4"
        enc = (["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "26", "-b:v", "0"] if vetools.hwenc() == "nvenc" else
               ["-c:v", "libx264", "-preset", "medium", "-crf", "24"])
        vetools.run([FF, "-nostdin", "-v", "error", "-y", "-i", src, "-vf", "scale=1280:720:flags=lanczos"] + enc
                    + ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst])
        print(dst)
