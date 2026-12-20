"""O corte de um job: `cut.json` → pedaços na câmera → base emendada. Usado por todos os produtos (Stories, Reels,
cartoon, vídeo longo) e pelas verificações (`retake_scan`, `verify_cut`).

cut.json (as chaves opcionais têm o padrão entre parênteses)
  raw          "raw/<camera>.mov"                     relativo ao job
  lut          "luts/<job>_applelog2_709.cube"        relativo ao repo (bake); vazio = câmera já em Rec.709
  graded       "media/cam_709.mov"                     relativo ao job: o arquivo de onde os pedaços saem (bake da LUT,
                                                       ou o próprio bruto quando não há LUT)
  seq          [{"id": "abertura", "w": [a, b], "note": "o que é dito"}, ...]   faixas de palavras (índices do words.json)
               por entrada: gap, tail (s de silêncio a mais no fim), start / end (corte fixo, s da câmera),
               cap: false (sem legenda), e o que o produto quiser (layout, zoom, ...)
               {"id": "x", "span": [s, e], "dev": "texto"}: trecho por tempo (fala de um aparelho que o WhisperX não
               alinha); "dev" entra no texto esperado do verify_cut
  word_fix     {"<i>": ["palavra", start, end]}        tempo/grafia corrigidos (retranscribe_window, voiced_runs)
  gap (0.5)    pausa dentro de uma faixa que continua; maior vira corte. Reels: 0.25
  pad_in (0.07) respiro deixado de cada lado de um corte dentro da frase. Reels: 0
  join (0.6)   duas entradas seguidas no bruto, mais perto que isso, tocam sem corte. Reels: 0.25
  sil_db       limiar de silêncio desta gravação (respiração/sala acima de −64 dB escondem as pausas)
  max_len      divide a entrega em partes de no máximo isso (Stories: 59.5); split_after = [i, ...] força onde
  loudness (-14) LUFS da entrega
  fps (30)     quadros por segundo da fonte e da entrega
  _out_notes   o que saiu e por quê (texto livre, para quem revisa)

Onde fica: um corte por produto, projects/<job>/<product>/cut.json (stories/, reels/, long/, short-tunel/ …), e o
que o produto gera em <product>/build/. Vários produtos da mesma gravação dividem raw/, transcript/ e media/.

    from common.cut import Corte
    C = Corte("meu-job", "stories/cut.json")     # ou Corte("meu-job"): acha o único cut.json do job
    C.PIECES   # [{a0, a1 (s da câmera), t0 (s da base), seg, part}]
    C.at(i)    # palavra i no tempo da base
"""
import json, math, pathlib, re, subprocess, sys

from common import cut_audit, vetools
from common.vetools import FF, q0, q1, run

LEAD = 0.01          # busca 10 ms antes (ver base())
PART_TAIL = 0.4      # silêncio mantido depois da última palavra de uma parte que não é a última


def find(job, cut=None):
    """o cut.json do produto: o caminho dado (relativo ao job), senão o único */cut.json do job"""
    J = vetools.job_dir(job)
    if cut:
        c = J / cut
        if c.is_dir():
            c = c / "cut.json"
        return c
    found = sorted(J.glob("*/cut.json"))
    if len(found) == 1:
        return found[0]
    if not found:
        sys.exit(f"{J.name}: nenhum <product>/cut.json (crie com python -m common.new_job)")
    sys.exit(f"{J.name} tem {len(found)} cortes, diga qual com --cut: " + ", ".join(str(a.relative_to(J)) for a in found))


class Cut:
    def __init__(self, job, cut=None, fps=vetools.FPS, spec=None):
        self.JOB = vetools.job_dir(job)
        self.NAME = self.JOB.name
        self.CUT = find(self.JOB, cut) if spec is None else self.JOB / (cut or "cut.json")
        self.PROD = self.CUT.parent                     # pasta do produto (stories/, reels/, long/ …)
        self.BUILD = self.PROD / "build"
        self.SPEC = spec if spec is not None else json.load(open(self.CUT, encoding="utf-8"))
        self.FPS = self.SPEC.get("fps", fps)          # fonte a 60 fps (vídeo já publicado) corta em quadros de 60
        self.RAW = self.JOB / self.SPEC["raw"] if self.SPEC.get("raw") else None
        self.LUT = vetools.ROOT / self.SPEC["lut"] if self.SPEC.get("lut") else None
        g = self.SPEC.get("graded") or ("media/cam_709.mov" if self.LUT else self.SPEC.get("raw"))
        self.GRADED = self.JOB / g if g else None
        self.WORDS = json.load(open(self.JOB / "transcript" / "words.json", encoding="utf-8"))["words"]
        for i, (w, s_, e) in self.SPEC.get("word_fix", {}).items():
            self.WORDS[int(i)] = dict(self.WORDS[int(i)], word=w, start=s_, end=e)
        self.SEQ = self.SPEC.get("seq", [])
        self.GAP = self.SPEC.get("gap", 0.5)
        self.JOIN = self.SPEC.get("join", 0.6)
        self.PAD_IN = self.SPEC.get("pad_in", 0.07)
        self.MAXLEN = self.SPEC.get("max_len")
        self.LUFS = self.SPEC.get("loudness", -14)
        self.A = cut_audit.Audio(self.JOB / "transcript" / "audio.wav")
        if "sil_db" in self.SPEC:
            self.A.thr = self.SPEC["sil_db"]
            self.A.sil = self.A.db < self.A.thr
        self.PIECES, self.SEGS, self.MAIN = self.plan()
        self.SPLITS = self.choose_splits() if self.MAXLEN and self.SEQ else []
        if self.SPLITS:
            self.PIECES, self.SEGS, self.MAIN = self.plan(self.SPLITS)
        self.SEG = {s["id"]: s for s in self.SEGS}
        self.LENS = self.part_lengths(self.PIECES) if self.PIECES else [0.0]
        self.NPARTS = len(self.LENS)

    # ------------------------------------------------------------ plano
    def spans(self, a, b, gap=None):
        """palavras a..b → [[s, e], ...] na câmera, encaixados no áudio real (cut_audit) e alinhados ao quadro"""
        sp = cut_audit.spans(self.A, self.WORDS, a, b, gap=self.GAP if gap is None else gap)
        for x, y in zip(sp, sp[1:]):          # corte dentro da frase: cada lado guarda PAD_IN do silêncio
            pad = min(self.PAD_IN, max(0.0, (y[0] - x[1]) / 2))
            x[1] += pad; y[0] -= pad
        return [[q0(s, self.FPS), q1(e, self.FPS)] for s, e in sp]

    def entries(self, splits=()):
        """as entradas do seq, cortadas em duas depois de cada índice de `splits` que cai dentro delas"""
        out = []
        for s in self.SEQ:
            if "w" not in s:
                out.append(dict(s, part_end=False)); continue
            a, b = s["w"]
            for k, i in enumerate(sorted(i for i in splits if a <= i < b) + [b]):
                e = dict(s, w=[a, i], id=s["id"] if not k else f'{s["id"]}.{k + 1}', part_end=i in splits)
                if i != b:
                    e.pop("tail", None); e.pop("end", None)
                if k:
                    e.pop("start", None)
                out.append(e)
                a = i + 1
        return out

    def part_tail(self, e):
        v = self.A.voiced_runs(e, e + PART_TAIL, 0.03)
        return max(e, v[0][0] - 0.03) if v else e + PART_TAIL

    def plan(self, splits=()):
        """(pedaços, trechos, duração). Pedaço: a0/a1 na câmera, t0 na base, seg (id da entrada), part."""
        t, pieces, segs, last, part, cut = 0.0, [], [], None, 0, False
        for s in self.entries(splits):
            if "w" in s:
                sp = self.spans(*s["w"], gap=s.get("gap"))
                if s.get("tail"):
                    sp[-1][1] = q1(sp[-1][1] + s["tail"], self.FPS)
                elif s["part_end"]:
                    sp[-1][1] = q1(self.part_tail(sp[-1][1]), self.FPS)
                if s.get("start") is not None:
                    sp[0][0] = q0(s["start"], self.FPS)
                if s.get("end") is not None:
                    sp[-1][1] = q1(s["end"], self.FPS)
            else:
                sp = [[q0(s["span"][0], self.FPS), q1(s["span"][1], self.FPS)]]
            prev = None
            for a0, a1 in sp:
                if ("w" in s and prev is None and not cut and last is not None and s["w"][0] == last + 1 and pieces
                        and a0 - pieces[-1]["a1"] < self.JOIN):
                    # contínuo no bruto (a entrada começa na palavra seguinte): guarda a pausa curta, sem micro jump cut;
                    # se as bordas se sobrepõem (end/tail estendido), emenda no fim do anterior em vez de repetir áudio
                    a0 = pieces[-1]["a1"]
                if prev is not None and a0 < prev:
                    a0 = prev
                pieces.append(dict(a0=a0, a1=a1, t0=round(t, 4), seg=s["id"], part=part))
                t += a1 - a0
                prev = a1
            last = s["w"][1] if "w" in s else None
            cut = s["part_end"]
            segs.append(dict(id=s["id"], t0=pieces[[p["seg"] for p in pieces].index(s["id"])]["t0"], t1=round(t, 4), part=part))
            part += cut
        return pieces, segs, round(t, 4)

    def part_lengths(self, pieces):
        n = max(p["part"] for p in pieces) + 1
        return [round(sum(p["a1"] - p["a0"] for p in pieces if p["part"] == k), 3) for k in range(n)]

    def split_candidates(self, pieces):
        """onde uma parte pode acabar: (tempo na base, índice da palavra, forte). Forte = fim de frase: . ? ! ou pausa
        ≥ 0,6 s seguida de maiúscula. Vírgula nunca é forte. Nunca no meio da fala."""
        out, seq = [], [s for s in self.SEQ if "w" in s]
        for n, s in enumerate(seq):
            a, b = s["w"]
            for i in range(a, b + 1):
                if n == len(seq) - 1 and i == b:
                    break
                w = self.WORDS[i]["word"].strip()
                nxt = self.WORDS[seq[n + 1]["w"][0] if i == b else i + 1]["word"].strip()
                off = cut_audit.offset(self.A, self.WORDS, i)[1]
                pause = cut_audit.onset(self.A, self.WORDS, i + 1)[1] - off if i + 1 < len(self.WORDS) else 9
                strong = w[-1:] in ".?!" or (pause >= 0.6 and w[-1:] not in ",;:" and nxt[:1].isupper())
                if not (strong or i == b or (w[-1:] == "," and pause >= 0.3)):
                    continue
                mine = [p for p in pieces if p["seg"] == s["id"] and p["a0"] <= off + 0.01]
                if mine:
                    p = mine[-1]
                    out.append((round(p["t0"] + min(off, p["a1"]) - p["a0"], 2), i, strong))
        return out

    def choose_splits(self):
        """partes de no máximo max_len, cortadas na pausa de fim de frase mais perto do meio (k/n do caminho para n
        partes); quantas partes forem precisas, nunca conteúdo cortado para caber. split_after no cut.json manda."""
        if "split_after" in self.SPEC:
            return sorted(self.SPEC["split_after"])
        if self.MAIN <= self.MAXLEN:
            return []
        cands = self.split_candidates(self.PIECES)
        for strong_only in (True, False):
            pool = [c for c in cands if c[2] or not strong_only]
            for n in range(math.ceil(self.MAIN / self.MAXLEN), 12):
                picks, t_prev = [], 0.0
                for k in range(1, n):
                    opts = [c for c in pool if c[0] > t_prev + 3 and (not picks or c[1] > picks[-1])]
                    if not opts:
                        break
                    c = min(opts, key=lambda c: abs(c[0] - k * self.MAIN / n))
                    picks.append(c[1]); t_prev = c[0]
                if len(picks) == n - 1 and max(self.part_lengths(self.plan(picks)[0])) <= self.MAXLEN:
                    return picks
        sys.exit(f"não dá para dividir {self.MAIN:.1f} s em partes de até {self.MAXLEN} s: ponha split_after no cut.json")

    # ------------------------------------------------------------ tempo das palavras na base
    def otime(self, i):
        ws = self.WORDS[i]["start"]
        for p in self.PIECES:
            if p["a0"] <= ws < p["a1"]:
                return round(p["t0"] + ws - p["a0"], 3)
        for p in self.PIECES:          # início encaixado um fio antes do começo do pedaço: prende no começo
            if p["a0"] - 0.1 <= ws < p["a0"]:
                return p["t0"]
        return None

    def oend(self, i):
        we = cut_audit.offset(self.A, self.WORDS, i)[1]
        t = self.otime(i)
        if t is None:
            return None
        for p in self.PIECES:
            if p["t0"] <= t < p["t0"] + p["a1"] - p["a0"] + 1e-6:
                return round(p["t0"] + min(we, p["a1"]) - p["a0"], 3)
        return None

    def at(self, i, d=0.0):
        t = self.otime(i)
        assert t is not None, f"a palavra {i} '{self.WORDS[i]['word']}' não está no corte"
        return round(max(0.0, t + d), 3)

    def wend(self, i, d=0.0):
        return round(self.oend(i) + d, 3)

    def start(self, seg, d=0.0):
        return round(self.SEG[seg]["t0"] + d, 3)

    def end(self, seg, d=0.0):
        return round(self.SEG[seg]["t1"] + d, 3)

    def kept(self):
        """índices das palavras que ficam, na ordem"""
        return [i for s in self.SEQ if "w" in s for i in range(s["w"][0], s["w"][1] + 1)]

    def base_words(self):
        """palavras mantidas no tempo da base: [{i, word, t, e, seg}] (legenda, window_verify, stumble_scan)"""
        seg = {i: s["id"] for s in self.SEQ if "w" in s for i in range(s["w"][0], s["w"][1] + 1)}
        out = []
        for i in self.kept():
            t = self.otime(i)
            if t is not None:
                out.append(dict(i=i, word=self.WORDS[i]["word"], t=t, e=self.oend(i) or t + 0.2, seg=seg[i]))
        return out

    def expected_text(self):
        """o roteiro mantido, palavra a palavra (o que o verify_cut tem que ouvir)"""
        out = []
        for s in self.SEQ:
            if "w" in s:
                out += [self.WORDS[i]["word"] for i in range(s["w"][0], s["w"][1] + 1)]
            else:
                out += s.get("dev", "").split()
        return out

    # ------------------------------------------------------------ relatórios
    def summary(self):
        print(f"{self.NAME}: {self.MAIN:.2f} s · {len(self.PIECES)} pedaços · "
              + " ".join(f'{s["id"]}={s["t1"] - s["t0"]:.1f}' for s in self.SEGS))
        if self.NPARTS > 1:
            print(f"  > {self.MAXLEN} s: {self.NPARTS} partes", " + ".join(f"{n:.1f}" for n in self.LENS), "s, split_after",
                  self.SPLITS, "(cut.json)" if "split_after" in self.SPEC else "(automático: fim de frase mais perto do meio)")

    def audit(self):
        """flags do cut_audit por entrada: palavra esticada sobre outra voz, voz que nenhuma palavra explica"""
        for s in self.SEQ:
            if "w" not in s:
                continue
            fl = []
            sp = cut_audit.spans(self.A, self.WORDS, *s["w"], gap=s.get("gap", self.GAP), flags=fl)
            fl += cut_audit.audit(self.A, self.WORDS, *s["w"], sp)
            print(f'{s["id"]:12s} {s["w"]} {sp}  {" ".join(self.WORDS[i]["word"] for i in range(s["w"][0], s["w"][1] + 1))}')
            for f in fl:
                print("    !", f)

    def script(self):
        """palavras mantidas com o tempo na base (para pôr efeitos e cenas no lugar)"""
        for s in self.SEQ:
            if "w" not in s:
                continue
            a, b = s["w"]
            print(f'[{s["id"]}] {self.SEG[s["id"]]["t0"]:.2f}-{self.SEG[s["id"]]["t1"]:.2f}')
            print("   " + " ".join(f'{i}:{self.WORDS[i]["word"]}@{self.otime(i)}' for i in range(a, b + 1)))

    def parts(self):
        for k, n in enumerate(self.LENS):
            ps = [p for p in self.PIECES if p["part"] == k]
            ids = [s["id"] for s in self.SEGS if s["part"] == k]
            ws = [i for s in self.entries(self.SPLITS) if s["id"] in ids and "w" in s for i in range(s["w"][0], s["w"][1] + 1)]
            txt = lambda r: " ".join(self.WORDS[i]["word"] for i in r)
            print(f'  parte {k + 1}: {n:.2f} s, base {ps[0]["t0"]:.2f}-{ps[-1]["t0"] + ps[-1]["a1"] - ps[-1]["a0"]:.2f}, '
                  f'#{ws[0]}-#{ws[-1]}  "{txt(ws[:8])} … {txt(ws[-8:])}"')
            if self.MAXLEN and n > self.MAXLEN:
                print(f"  ! parte {k + 1} tem {n:.1f} s > {self.MAXLEN}")

    def save_plan(self, path):
        """plan.json: o que as verificações leem sem importar o produto"""
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(job=self.NAME, cut=str(self.CUT.relative_to(self.JOB)).replace("\\", "/"), main=self.MAIN,
                                        pieces=self.PIECES, segs=self.SEGS, words=self.base_words()),
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        return path

    # ------------------------------------------------------------ mídia
    def bake(self):
        """bruto em Apple Log → media/cam_709.mov pela LUT do job (uma vez; tudo depois corta deste arquivo)"""
        if not self.LUT:
            print("sem LUT no cut.json: os pedaços saem do bruto"); return
        if self.GRADED.exists():
            print("já existe:", self.GRADED); return
        self.GRADED.parent.mkdir(exist_ok=True)
        run([vetools.bash(), vetools.ROOT / "common" / "bake_grade.sh", self.RAW, self.LUT, self.GRADED])

    def base(self, out_dir, size=None, fade=True):
        """pedaços em 4K → out_dir/cat.mov (o corte inteiro, áudio bruto) e cat_partN.mov quando há partes.
        size = (w, h); padrão = 4K na orientação do arquivo. Volta a lista dos pedaços."""
        out_dir = pathlib.Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        W, H = size or vetools.delivery_4k(self.GRADED)
        for f in out_dir.glob("p*.mov"):
            f.unlink()
        files = []
        hw = ["-hwaccel", "cuda"] if vetools.hwenc() == "nvenc" else vetools.hwdec_args()
        for k, p in enumerate(self.PIECES):
            out = out_dir / f"p{k:03d}.mov"
            dur = p["a1"] - p["a0"]
            nf = round(dur * self.FPS)
            # -ss no tempo exato do quadro perde o primeiro quadro e o pedaço sai um quadro curto (o vídeo escorrega 33 ms
            # por pedaço): busca LEAD antes, apara o áudio de volta e força nf quadros (tpad clona, trim corta).
            cont_in = k and self.PIECES[k - 1]["a1"] == p["a0"] and self.PIECES[k - 1]["part"] == p["part"]
            cont_out = k + 1 < len(self.PIECES) and self.PIECES[k + 1]["a0"] == p["a1"] and self.PIECES[k + 1]["part"] == p["part"]
            fl = (f"[0:v]fps={self.FPS},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=2,trim=end_frame={nf},setpts=PTS-STARTPTS,"
                  f"scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p[V];"
                  f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim={LEAD}:{dur + LEAD:.4f},asetpts=PTS-STARTPTS,"
                  + ("" if cont_in or not fade else "afade=t=in:d=0.012,")
                  + ("anull" if cont_out or not fade else f"afade=t=out:st={max(0, dur - 0.018):.4f}:d=0.018")
                  + "[A]")
            run([FF, "-nostdin", "-v", "error", "-y"] + hw + ["-ss", f'{p["a0"] - LEAD:.4f}', "-t", f"{dur + LEAD + 0.1:.4f}",
                 "-i", self.GRADED, "-filter_complex", fl, "-map", "[V]", "-map", "[A]"] + vetools.delivery_vcodec(self.FPS)
                + ["-c:a", "pcm_s16le", out])
            files.append(out)
            print(f'  p{k:03d} {p["seg"]:12s} {p["a0"]:8.3f}-{p["a1"]:8.3f}  base {p["t0"]:7.3f}', flush=True)
        vetools.concat(files, out_dir / "cat.mov")
        if self.NPARTS > 1:
            for k in range(self.NPARTS):
                vetools.concat([f for f, p in zip(files, self.PIECES) if p["part"] == k], out_dir / f"cat_part{k + 1}.mov")
        print(f"{self.MAIN:.2f} s, {len(self.PIECES)} pedaços, {self.NPARTS} parte(s), {W}x{H}")
        return files


    # ------------------------------------------------------------ folhas de contato (Read na imagem para conferir)
    def contact(self, step=3.0):
        """um quadro a cada `passo` s do arquivo inteiro da câmera, com o tempo → <product>/contact.jpg (para onde ele olha,
        o que tem na mão, quando sai do quadro)"""
        src = self.GRADED if self.GRADED and self.GRADED.exists() else self.RAW
        p = vetools.probe(src)
        w, h = (144, 256) if p["h"] > p["w"] else (256, 144)
        tmp = self.PROD / "_contact"
        tmp.mkdir(parents=True, exist_ok=True)
        st, t, k = [], 1.0, 0
        while t < p["dur"] - 0.3:
            f = tmp / f"c{k:04d}.png"
            run([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf",
                 f"scale={w}:{h}," + vetools.drawtext(f"{t:.0f}"), f])
            st.append(f); t += step; k += 1
        vetools.contact_sheet(st, self.PROD / "contact.jpg", 12, tmp)
        tmp.rmdir()

    def frames(self):
        """um quadro do meio de cada pedaço → <product>/plan.jpg (o que cada pedaço mostra, antes de montar a base)"""
        p = vetools.probe(self.GRADED)
        sc = "270:480" if p["h"] > p["w"] else "480:270"
        tmp = self.PROD / "_contact"
        tmp.mkdir(parents=True, exist_ok=True)
        st = []
        for k, q in enumerate(self.PIECES):
            f = tmp / f"p{k:03d}.png"
            run([FF, "-nostdin", "-v", "error", "-y", "-ss", f'{(q["a0"] + q["a1"]) / 2:.3f}', "-i", self.GRADED, "-frames:v", "1",
                 "-vf", f"scale={sc}," + vetools.drawtext(f'p{k} {q["seg"]}'[:24]), f])
            st.append(f)
            print(f'  p{k:03d} {q["seg"]:12s} cam {q["a0"]:7.2f}-{q["a1"]:7.2f}  base {q["t0"]:6.2f}')
        vetools.contact_sheet(st, self.PROD / "plan.jpg", 8, tmp)
        tmp.rmdir()

    def windows(self):
        """windows de cada pedaço no tempo da base, para: python -m common.retranscribe_window <job> <base> <s e …>"""
        print(" ".join(f'{max(0, p["t0"] - 0.05):.2f} {p["t0"] + p["a1"] - p["a0"] + 0.05:.2f}' for p in self.PIECES))


VOICE = "highpass=f=80,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=2"


def master_mix(cat, out, dur, lufs=-14, music=None, music_gain=0.15):
    """cat.mov → entrega: vídeo copiado, voz tratada e levada ao alvo de loudness (medido e corrigido: o loudnorm de
    uma passada erra alguns décimos num clipe curto). music = trilha opcional, em loop, abaixada sob a voz (ducking)."""
    cat, out = pathlib.Path(cat), pathlib.Path(out)
    tmp = out.with_name(out.stem + "_voice.wav")
    if music:
        fl = (f"[0:a]{VOICE},loudnorm=I={lufs - 1}:TP=-1.5:LRA=9,aresample=48000,asplit=2[v][sc];"
              f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={music_gain},atrim=0:{dur:.3f},afade=t=in:d=0.3,"
              f"afade=t=out:st={max(0, dur - 0.8):.3f}:d=0.8[m];[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[md];"
              f"[v][md]amix=inputs=2:duration=first:normalize=0[A]")
        run([FF, "-nostdin", "-v", "error", "-y", "-i", cat, "-stream_loop", "-1", "-i", music, "-filter_complex", fl,
             "-map", "[A]", "-c:a", "pcm_f32le", "-t", f"{dur:.4f}", tmp])
    else:
        run([FF, "-nostdin", "-v", "error", "-y", "-i", cat, "-map", "0:a", "-af", f"{VOICE},loudnorm=I={lufs}:TP=-1.5:LRA=9,aresample=48000",
             "-c:a", "pcm_f32le", tmp])
    delta = lufs - vetools.lufs_of(tmp)
    # alimiter com level=false: com level (o padrão) ele sobe o ganho até o limite e a entrega sai 1–2 LU acima
    run([FF, "-nostdin", "-v", "error", "-y", "-i", cat, "-i", tmp, "-map", "0:v", "-map", "1:a",
         "-af", f"volume={delta:.2f}dB,alimiter=limit=0.89:level=false,apad", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
         "-ar", "48000", "-t", f"{dur:.4f}", "-movflags", "+faststart", out])
    tmp.unlink()
    print(f"{out.name}: {vetools.lufs_of(out):.1f} LUFS (alvo {lufs}, corrigido {delta:+.1f} dB)")


def load_plan(path):
    return json.load(open(path, encoding="utf-8"))


def normalize(w):
    """palavra comparável (verify_cut, retake_scan): minúscula, sem pontuação"""
    return re.sub(r"[^\wà-úç]", "", w.lower())


def main():
    """python -m common.cut <job> [--cut reels] plan | parts | audit | script | bake | contact [passo] | frames | windows"""
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cut = sys.argv[sys.argv.index("--cut") + 1] if "--cut" in sys.argv else None
    if cut:
        args.remove(cut)
    if not args:
        sys.exit(main.__doc__)
    C = Cut(args[0], cut)
    cmd = args[1] if len(args) > 1 else "plan"
    C.summary()
    if cmd == "plan":
        for p in C.PIECES:
            print(f"  {p['seg']:16s} câmera {p['a0']:8.2f}-{p['a1']:8.2f}  base {p['t0']:7.2f}  parte {p['part'] + 1}")
        C.parts()
    elif cmd == "parts": C.parts()
    elif cmd == "audit": C.audit()
    elif cmd == "script": C.script()
    elif cmd == "bake": C.bake()
    elif cmd == "contact": C.contact(float(args[2]) if len(args) > 2 else 3.0)
    elif cmd == "frames": C.frames()
    elif cmd == "windows": C.windows()
    else:
        sys.exit(main.__doc__)


if __name__ == "__main__":
    main()
