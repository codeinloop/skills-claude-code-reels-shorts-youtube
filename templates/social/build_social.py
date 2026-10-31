"""Short vertical 9:16 (Reels / TikTok / Shorts) — template. Copiado para projects/<job>/social/ por
scripts/use_template.py <job> short; edite só a seção CONFIG, o SEQ, o FIX/KEY e o events().

Fluxo (rode da raiz do repo com o python do venv do whisperx, que tem numpy):
  bake      câmera → media/cam_709.mov pela LUT do job (scripts/bake_grade.sh, uma vez). Sem LUT: usa o raw direto.
  plan      imprime os pedaços (tempos de câmera) e os eventos — confira antes de gastar render
  base      pedaços emendados palavra a palavra → comp/assets/base.mp4 (voz tratada + trilha opcional com ducking)
            depois: scripts/verify_cut.py <job>  → tem que bater palavra por palavra
  comp      composição HyperFrames 0.8.40 → comp/index.html (legenda, zooms, cartões, SFX)
  preview   render rápido (--quality draft) + cópia 540x960 em outputs/ para aprovação
  render    render final (--quality delivery)
  publish   copia o render final para FINAL_DIR (VE_FINAL_DIR ou projects/<job>/outputs/final)

Regras que este arquivo já cumpre (não desfaça):
- cortes no áudio real (scripts/cut_audit.py): no silêncio, ou no quadro mais quieto quando a fala emenda;
- q0 arredonda o início para trás e q1 o fim para frente (ceil — int() trunca e cortava os últimos 33 ms);
- cada pedaço sai com exatamente round(dur*fps) quadros, buscando LEAD s antes (o -ss no frame exato perde o 1º quadro
  e o vídeo escorrega 33 ms por pedaço em relação ao áudio);
- WORD_FIX_T corrige tempos de palavras que o WhisperX colou num retake (ache com scripts/retranscribe_window.py).

usage: build_social.py bake | plan | base | comp | preview | render | publish | all
"""
import json, math, os, pathlib, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
JOB = HERE.parent
ROOT = JOB.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vetools
import cut_audit

FF, FP = vetools.FFMPEG, vetools.FFPROBE

# ================================================================ CONFIG
NAME = JOB.name                                   # prefixo dos arquivos de saída
RAW = None                                        # None = o único arquivo em raw/; ou JOB / "raw" / "CAMERA.mov"
LUT = ROOT / "luts" / f"{JOB.name}_applelog2_709.cube"   # câmera em Log → LUT do job; se não existir, o raw entra direto
MASTER = JOB / "media" / "cam_709.mov"            # saída do bake (ou o raw, quando não há LUT)
MUSIC = None                                      # trilha de fundo (wav/mp3) com ducking sob a voz; None = só voz
MUSIC_GAIN = 0.16
CROP_CX = 0.5                                     # câmera deitada (16:9): centro horizontal do recorte 9:16 (0..1)
CAP_TOP = 760                                     # topo da legenda (px do canvas 1080x1920): logo abaixo do queixo
HOOK_PILL = ""                                    # selo opcional acima do gancho, ex.: "EP. 01"
FINAL_DIR = pathlib.Path(os.environ.get("VE_FINAL_DIR", JOB / "outputs" / "final"))
FPS, W, H = 30, 1080, 1920
BASE_W, BASE_H = 1440, 2560                       # base com folga para os punch-ins (escala 4/3 do canvas)
LEAD = 0.01

WORDS = json.load(open(JOB / "transcript" / "words.json", encoding="utf-8"))["words"]
AUDIO = JOB / "transcript" / "audio.wav"
A = cut_audit.Audio(AUDIO)
FACE_FILE = JOB / "transcript" / "face_track.json"      # opcional (track_face.py): origem dos zooms no rosto
SFX_LIB = ROOT / ".claude" / "skills" / "media-use" / "audio" / "assets" / "sfx"
TPL = ROOT / "templates" / "social"
COMP = HERE / "comp"

# tempos corrigidos de palavras que a passada inteira do WhisperX colou num retake: {índice: (start, end)}
WORD_FIX_T = {}
for _i, (_s, _e) in WORD_FIX_T.items():
    WORDS[_i] = dict(WORDS[_i], start=_s, end=_e)

# ---------------------------------------------------------------- roteiro (índices de palavra do words.json)
# Cada entrada: id único, w=(primeira, última) palavra INCLUSIVE. Opcionais: end=<s câmera> força o fim do último pedaço;
# vf=<s câmera> congela o vídeo ali (o áudio segue até o fim) e hold=<s> segura o quadro parado depois.
# Gere a lista de palavras com índices: scripts/transcript_txt.py <job> → transcricao_com_tempos.txt
SEQ = [
    dict(id="hook", w=(0, 7)),              # SUBSTITUA: a frase do gancho
    dict(id="corpo", w=(8, 20)),            # SUBSTITUA: o resto, um bloco por ideia; retakes e pausas ficam de fora
]
# legenda no registro certo: o WhisperX erra nomes próprios ("Cloud Code" → "Claude"); {índice: "Texto"}
FIX = {}
# palavras destacadas na legenda (minúsculas, sem pontuação)
KEY = set()


def q0(t):
    return round(int(t * FPS + 1e-6) / FPS, 4)          # início do pedaço: arredonda para trás (nunca entra na palavra)


def q1(t):
    return round(math.ceil(t * FPS - 1e-6) / FPS, 4)    # fim do pedaço: arredonda para frente (ceil, não int())


def spans(a, b):
    """palavras a..b → pedaços [s, e] em tempo de câmera; pausa real > 0.25 s entre palavras vira corte"""
    return [[q0(s), q1(e)] for s, e in cut_audit.spans(A, WORDS, a, b)]


def wend(i):
    return cut_audit.offset(A, WORDS, i)[1]


_FT = [(r["t"], r["cx"], r["cy"]) for r in json.load(open(FACE_FILE, encoding="utf-8")) if r["det"]] if FACE_FILE.exists() else []


def face_at(tc, win=0.6):
    """centro do rosto (px do canvas 1080x1920) em tc segundos de câmera — mediana das detecções em tc±win"""
    if not _FT:
        return 540, 560
    pts = [(x, y) for t, x, y in _FT if abs(t - tc) <= win] or [(x, y) for t, x, y in sorted(_FT, key=lambda r: abs(r[0] - tc))[:3]]
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    return xs[len(xs) // 2], ys[len(ys) // 2]


def plan():
    """pieces: a0, a1 (câmera), t0 (base), dur (inclui hold), seg, hold, vf, fx/fy (rosto, px do canvas)"""
    t, pieces, segs, last = 0.0, [], [], None
    for s in SEQ:
        sp = spans(*s["w"])
        if s.get("end"):
            sp[-1][1] = q1(s["end"])
        prev = None
        for k, (a0, a1) in enumerate(sp):
            if prev is None and last is not None and s["w"][0] == last + 1 and a0 - pieces[-1]["a1"] < 0.3:
                a0 = pieces[-1]["a1"]          # fala emendada no original: sem buraco entre os dois pedaços
            if prev is not None and a0 < prev:
                a0 = prev
            hold = s.get("hold", 0.0) if k == len(sp) - 1 else 0.0
            vf = s.get("vf", a1) if k == len(sp) - 1 else a1
            fx, fy = face_at((a0 + a1) / 2)
            p = dict(a0=a0, a1=a1, t0=round(t, 4), dur=round(a1 - a0 + hold, 4), seg=s["id"], hold=hold, vf=min(vf, a1), fx=fx, fy=fy)
            pieces.append(p)
            t += p["dur"]
            prev = a1
        last = s["w"][1]
        segs.append(dict(id=s["id"], t0=pieces[[p["seg"] for p in pieces].index(s["id"])]["t0"], t1=round(t, 4)))
    return pieces, segs, round(t, 4)


PIECES, SEGS, MAIN = plan()
SEG = {s["id"]: s for s in SEGS}


def otime(i):
    """palavra i → tempo na base (None se ficou fora do corte)"""
    ws = WORDS[i]["start"]
    for p in PIECES:
        if p["a0"] <= ws < p["a1"]:
            return round(p["t0"] + ws - p["a0"], 3)
    return None


def oend(i):
    we = wend(i)
    for p in PIECES:
        if p["a0"] <= WORDS[i]["start"] < p["a1"]:
            return round(p["t0"] + min(we, p["a1"]) - p["a0"], 3)
    return None


def cam(tc):
    """tempo de câmera → tempo na base (dentro de um hold devolve o início do congelamento)"""
    for p in PIECES:
        if p["a0"] <= tc < p["a1"] + p["hold"]:
            return round(p["t0"] + min(tc, p["a1"]) - p["a0"], 3)
    return None


def at(i, d=0.0):
    return round(otime(i) + d, 3)


# ---------------------------------------------------------------- 0) bake
def raw_file():
    if RAW:
        return pathlib.Path(RAW)
    raws = [p for p in (JOB / "raw").iterdir() if not p.name.startswith(".")]
    assert len(raws) == 1, f"{len(raws)} arquivos em raw/: defina RAW no CONFIG"
    return raws[0]


def master():
    return MASTER if MASTER.exists() else raw_file()


def bake():
    if not LUT.exists():
        print(f"sem LUT ({LUT.name}): o build usa o raw direto ({raw_file().name})")
        return
    MASTER.parent.mkdir(exist_ok=True)
    subprocess.run([vetools.bash(), str(ROOT / "scripts" / "bake_grade.sh"), str(raw_file()), str(LUT), str(MASTER)], check=True)


def geometry():
    """filtro de enquadramento: câmera em pé (rotation ±90, já 9:16 depois do auto-rotate) → só escala;
    câmera deitada → recorte 9:16 em CROP_CX. Confira com um PNG sem filtro antes de confiar num recorte."""
    out = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                          "-of", "json", str(master())], capture_output=True, text=True, check=True).stdout
    st = json.loads(out)["streams"][0]
    w, h = st["width"], st["height"]
    rot = next((abs(int(sd.get("rotation", 0))) for sd in st.get("side_data_list", [])), 0)
    if rot in (90, 270):
        w, h = h, w
    if h > w:
        return f"scale={BASE_W}:{BASE_H}:flags=lanczos"
    cw = f"ih*{BASE_W}/{BASE_H}"
    return f"crop={cw}:ih:(iw-{cw})*{CROP_CX}:0,scale={BASE_W}:{BASE_H}:flags=lanczos"


# ---------------------------------------------------------------- 1) base
def base():
    d = COMP / "assets" / "_segs"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("p*.mp4"):
        f.unlink()
    src, geo, files = master(), geometry(), []
    for k, p in enumerate(PIECES):
        out = d / f"p{k:03d}.mp4"
        dur, hold = p["a1"] - p["a0"], p["hold"]
        nf = round((dur + hold) * FPS)                       # quadros do pedaço, hold incluído
        nv = max(1, min(nf, round((p["vf"] - p["a0"]) * FPS)))   # quadros em movimento; o último segura até nf
        cont_in = k and PIECES[k - 1]["a1"] == p["a0"] and not PIECES[k - 1]["hold"]
        cont_out = k + 1 < len(PIECES) and PIECES[k + 1]["a0"] == p["a1"] and not hold
        fl = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=2,trim=end_frame={nv},"
              + (f"tpad=stop_mode=clone:stop={nf - nv}," if nf > nv else "")
              + f"setpts=PTS-STARTPTS,{geo},setsar=1,format=yuv420p[V];"
              f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim={LEAD}:{dur + LEAD:.4f},asetpts=PTS-STARTPTS,"
              + ("" if cont_in else "afade=t=in:d=0.012,")
              + ("anull" if cont_out else f"afade=t=out:st={max(0, dur - 0.018):.4f}:d=0.018")
              + (f",apad=pad_dur={hold:.3f}" if hold else "")
              + "[A]")   # sem fade numa emenda contínua (seria um buraco no meio da voz)
        subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-ss", f'{max(0, p["a0"] - LEAD):.4f}', "-t", f"{dur + LEAD + 0.15:.4f}", "-i", str(src),
                        "-filter_complex", fl, "-map", "[V]", "-map", "[A]", "-t", f"{dur + hold:.4f}",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(out)], check=True)
        files.append(out)
        print(f"  p{k:03d} {p['seg']:10s} {p['a0']:8.3f}-{p['a1']:8.3f} +{hold:.1f}  rosto {p['fx']},{p['fy']}", flush=True)
    lst = d / "list.txt"
    lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
    cat = d / "cat.mov"
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(cat)], check=True)
    voice = "highpass=f=80,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=2,loudnorm=I=-15:TP=-1.5:LRA=8,aresample=48000"
    out = COMP / "assets" / "base.mp4"
    if MUSIC:
        fl = (f"[0:a]{voice},asplit=2[v][sc];"
              f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={MUSIC_GAIN},atrim=0:{MAIN:.3f},afade=t=in:d=0.3,afade=t=out:st={MAIN - 0.5:.3f}:d=0.5[m];"
              f"[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[md];"
              f"[v][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[A]")
        ins = ["-i", str(cat), "-stream_loop", "-1", "-i", str(MUSIC)]
    else:
        fl = f"[0:a]{voice},alimiter=limit=0.89[A]"
        ins = ["-i", str(cat)]
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", *ins, "-filter_complex", fl,
                    "-map", "0:v", "-map", "[A]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{MAIN:.4f}",
                    "-movflags", "+faststart", str(out)], check=True)
    print(out, f"{MAIN:.2f} s,", len(PIECES), "pedaços")


# ---------------------------------------------------------------- 2) composição
def captions():
    """grupos curtos (≤3 palavras / ≤16 letras), quebra em pontuação e pausa"""
    groups, cur = [], []
    for s in SEQ:
        for i in range(s["w"][0], s["w"][1] + 1):
            t = otime(i)
            if t is None:
                continue
            raw = FIX.get(i, WORDS[i]["word"])
            txt = raw.rstrip(".,…").replace("...", "")
            if not txt:
                continue
            nchar = sum(len(w["w"]) for w in cur) + len(txt)
            if cur and (len(cur) >= 3 or nchar > 16 or t - cur[-1]["e"] > 0.35):
                groups.append(cur); cur = []
            cur.append(dict(w=txt, t=t, e=oend(i), k=txt.lower().strip("?!,.") in KEY))
            if raw.endswith((".", ",", "?", "!")):
                groups.append(cur); cur = []
        if cur:
            groups.append(cur); cur = []
    out = [dict(t=max(0.0, g[0]["t"] - 0.04), e=g[-1]["e"] + 0.12, words=g) for g in groups]
    for a, b in zip(out, out[1:]):
        a["e"] = round(min(a["e"], b["t"] - 0.02), 3)
    out[-1]["e"] = round(min(out[-1]["e"], MAIN), 3)
    return out


def events():
    """Eventos da composição em tempo de base. Tipos que o template.html entende:
      focus    snap-zoom (ox, oy, s0→s1)                 hook   título em 2 batidas (a, b, swap, pill)
      chip     ícone + texto (icon, text, sub, tone, y, strike=<t>)        slam   rótulo grande (text, tone, big, y)
      list     itens com check (h, items=[{t, text}], y)                   punch  soft | shake
      progress pulso da barra de progresso                                  redflash
      follow   botão seguir com cursor (c = t do clique, text)             jump   gerado abaixo, um por pedaço
    Tempos: at(i) = início da palavra i na base, oend(i) = fim, SEG[id]["t0"/"t1"] = limites de um bloco do SEQ.
    Cartões vão em y 880–1440; nada abaixo de 1480 (UI das plataformas)."""
    s = SEG
    f0 = face_at(PIECES[0]["a0"] + 0.5)
    h = SEQ[0]
    ev = [
        dict(k="focus", t=0.0, d=0.55, ox=f0[0], oy=f0[1], s0=1.38, s1=1.0, ease="expo.out"),
        # gancho: SUBSTITUA a/b pelo texto da frase; swap = palavra em que a 2ª batida entra
        dict(k="hook", t=0.0, d=s[h["id"]]["t1"] - 0.05, swap=at(min(h["w"][0] + 4, h["w"][1]), -0.06),
             a="SEU GANCHO", b="EM DUAS <em>BATIDAS</em>", pill=HOOK_PILL),
        # exemplos (descomente e ajuste os índices):
        # dict(k="chip", t=at(12, -0.1), d=s["corpo"]["t1"] - at(12) + 0.1, icon="server", text="Nome da ferramenta", sub="o que ela faz", y=1060),
        # dict(k="slam", t=at(15, -0.05), d=1.2, text="FRASE DE EFEITO", tone="amber", big=True, y=1040),
        # dict(k="list", t=at(30, -0.1), d=3.0, h="O QUE VOCÊ PRECISA", items=[dict(t=at(31), text="item 1"), dict(t=at(33), text="item 2")]),
        # dict(k="punch", t=at(15), mode="soft"),
        # dict(k="follow", t=at(90, -0.05), d=MAIN - at(90) + 0.05, c=at(92, 0.1), y=960),
    ]
    # zoom alternado a cada jump cut, origem no rosto; pedaço com quadro congelado (hold) fica parado em 1.0
    z = 0
    for p in PIECES:
        still = bool(p["hold"])
        ev.append(dict(k="jump", t=p["t0"], d=p["dur"], lvl=0 if still else z % 2, drift=0 if still else 0.025, ox=p["fx"], oy=p["fy"]))
        z += 0 if still else 1
    return ev


SFX = {  # nome: (arquivo em SFX_LIB, pico dBFS) — biblioteca da skill media-use
    "whoosh": ("whoosh-short.mp3", -2.1), "whoosh2": ("whoosh.mp3", 0.0), "impact": ("impact-bass-1.mp3", -0.4), "impact2": ("impact-bass-2.mp3", 0.0),
    "glitch": ("glitch-1.mp3", 0.0), "glitch3": ("glitch-3.mp3", 0.0), "pop": ("pop.mp3", -3.2), "ping": ("ping.mp3", -6.2), "click": ("click-soft.mp3", -5.4),
    "key": ("key-press.mp3", -8.0), "error": ("error.mp3", -21.2), "chime": ("chime.mp3", -9.3), "sparkle": ("sparkle.mp3", 0.0),
}


def sounds(ev):
    """eventos → [(sfx, t na base, dBFS alvo)]"""
    out = []
    for e in ev:
        k, t = e["k"], e["t"]
        if k == "hook":
            out += [("glitch3", t + 0.02, -24)] + ([("whoosh", e["swap"] - 0.05, -21)] if e.get("b") else [])
        elif k == "chip":
            out += [("whoosh", t, -22), ("pop", t + 0.1, -22)] + ([("error", e["strike"], -20), ("impact2", e["strike"] - 0.1, -20)] if e.get("strike") else [])
        elif k == "slam":
            out += [("whoosh", t - 0.05, -19)] + ([("impact2", t, -15)] if e.get("big") else [])
        elif k == "list":
            out += [("whoosh", t, -22)] + [("pop", it["t"], -21) for it in e["items"]]
        elif k == "progress":
            out += [("ping", t, -24)]
        elif k == "punch" and e.get("mode") == "shake":
            out += [("impact", t, -16)]
        elif k == "follow":
            out += [("whoosh", t, -20), ("click", e["c"], -14), ("sparkle", e["c"] + 0.05, -24)]
    return sorted((x for x in out if x[1] >= 0), key=lambda x: x[1])


def comp():
    (COMP / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
    (COMP / "vendor").mkdir(exist_ok=True)
    shutil.copy(TPL / "vendor" / "gsap.min.js", COMP / "vendor" / "gsap.min.js")
    if not (COMP / "assets" / "fonts").exists():
        shutil.copytree(TPL / "assets" / "fonts", COMP / "assets" / "fonts")
    for f, _ in SFX.values():
        shutil.copy(SFX_LIB / f, COMP / "assets" / "sfx" / f)
    ev = events()
    audio = ""
    for i, (name, t, g) in enumerate(sounds(ev)):
        f, peak = SFX[name]
        dur = float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(SFX_LIB / f)],
                                   capture_output=True, text=True).stdout)
        if MAIN - t < 0.05:
            continue
        audio += (f'<audio id="sfx{i}" src="assets/sfx/{f}" data-start="{t:.3f}" data-duration="{min(dur, MAIN - t):.3f}" '
                  f'data-track-index="{10 + i}" data-volume="{min(1.0, 10 ** ((g - peak) / 20)):.4f}"></audio>\n      ')
    caps = captions()
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = (html.replace("__TOTAL__", str(MAIN)).replace("__MAIN__", str(MAIN)).replace("__CAP_TOP__", str(CAP_TOP))
                .replace("__AUDIO__", audio).replace("__EVENTS__", json.dumps(ev, ensure_ascii=False))
                .replace("__CAPS__", json.dumps(caps, ensure_ascii=False)))
    (COMP / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(TPL / "hyperframes.json", COMP / "hyperframes.json")
    print(COMP / "index.html", f"{MAIN} s ·", len(ev), "eventos ·", len(caps), "legendas")


OUT = HERE / f"{NAME}_9x16.mp4"
PREVIEW = HERE / f"{NAME}_PREVIA_9x16.mp4"


def render(out=OUT, quality="delivery"):
    subprocess.run([shutil.which("npx") or "npx", "--yes", "hyperframes@0.8.40", "render", str(COMP), "--quality", quality,
                    "--fps", str(FPS), "--quiet", "-o", str(out)], check=True)
    print(out)


def preview():
    """prévia para aprovação: render draft + cópia leve 540x960 em outputs/"""
    render(PREVIEW, "draft")
    small = JOB / "outputs" / f"{NAME}_PREVIA_540x960.mp4"
    small.parent.mkdir(exist_ok=True)
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-i", str(PREVIEW), "-vf", "scale=540:960", "-c:v", "libx264", "-preset", "fast",
                    "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(small)], check=True)
    print(small)


def publish():
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(OUT, FINAL_DIR / OUT.name)
    print(FINAL_DIR / OUT.name)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    print(f"base: {MAIN:.2f} s ·", " ".join(f'{s["id"]}={s["t1"] - s["t0"]:.1f}' for s in SEGS))
    if cmd == "plan":
        for p in PIECES:
            print(p)
        for e in events():
            if e["k"] != "jump":
                print(e)
    if cmd == "bake":
        bake()
    if cmd in ("base", "all"):
        base()
    if cmd in ("comp", "all"):
        comp()
    if cmd == "preview":
        preview()
    if cmd in ("render", "all"):
        render()
    if cmd == "publish":
        publish()
