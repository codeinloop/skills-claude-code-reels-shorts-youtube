#!/usr/bin/env python3
"""Cria (ou completa) um job: pastas, bruto, leitura do arquivo, o corte de cada produto e, se pedido, a transcrição.

uso (raiz do repo, python do venv do WhisperX):
    python -m common.new_job <job> <bruto> [--product reels] [--product stories ...] [--link] [--theme neutral]
                             [--same-raw-as <outro-job>] [--transcribe]

  <job>             nome pelo CONTEÚDO, kebab-case (como-configurar-o-tunel), nunca o nome do arquivo ou uma data
  <bruto>           o arquivo da câmera (o mestre do áudio). Nunca é movido nem alterado.
  --product         o que vai sair desta gravação (pode repetir): stories, reels, cartoon, long, talk.
                    Cada um ganha <product>/cut.json (no ritmo certo) e os arquivos-modelo dele.
  --link            raw/<bruto> vira um link simbólico em vez de cópia (economiza disco; no Windows precisa do
                    Modo de Desenvolvedor). Nunca use um caminho de rede \\\\servidor\\…: mapeie uma letra de drive.
  --theme            tema visual do job (animation/themes/<name>.json), gravado em job.json
  --same-raw-as  outra parte da mesma gravação: reaproveita transcrição, audio.wav e media/cam_709.mov (hardlink,
                    sem gastar disco) e a LUT aprovada daquele job
  --transcribe     roda common.transcribe se a GPU estiver livre, corrige o atraso do áudio e gera o texto com tempos

Pode rodar de novo: só cria o que falta, nunca sobrescreve. Leitura do bruto:
  - rotação: um vídeo gravado em pé pode vir 3840x2160 com rotation=-90; o ffmpeg gira sozinho e o quadro inteiro já é
    9:16 (sem crop). Uma folha de contato feita com scale=480:270 sai achatada e engana o enquadramento.
  - atraso do áudio: há câmeras em que o áudio começa 20 a 90 ms depois do vídeo. O audio.wav extraído ignora isso,
    então os cortes caem cedo. Com --transcribe, as palavras e o audio.wav recebem o mesmo atraso (original guardado
    em words_audiotime.json). Um atraso de ~20 ms no arquivo já graduado é o priming do AAC: ignore.
  - mesma sessão: outros jobs com bruto da mesma pasta, e a LUT que usam (mesma luz e ajustes = mesma cor).
"""
import datetime, json, os, pathlib, re, shutil, subprocess, sys

from common import vetools

ROOT = vetools.ROOT
PRODUCTS = {            # produto → pasta com os modelos (cut.json + arquivos do produto, com __JOB__ etc.)
    "stories": "short/job_templates/stories",
    "reels": "short/job_templates/reels",
    "cartoon": "animation/cartoon/job_template",
    "long": "long/job_templates/long",
    "talk": "long/job_templates/talk",
}
SKILL = {"stories": "short-video", "reels": "short-video", "cartoon": "animation", "long": "long-video", "talk": "long-video"}


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def opts(name):
    return [sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == name]


def say(tag, msg):
    print(f"  {tag:8s} {msg}")


def rel(p):
    p = pathlib.Path(p)
    return p.relative_to(ROOT) if p.is_relative_to(ROOT) else p


def write_new(path, text):
    path = pathlib.Path(path)
    if path.exists():
        say("existe", rel(path))
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    say("created", rel(path))
    return True


# ------------------------------------------------------------------ atraso do áudio
def wav16(src, t=None, delay=None, sr_in=48000, out=None):
    cmd = [vetools.FF, "-nostdin", "-v", "error", "-y"] + (["-t", str(t)] if t else []) + ["-i", str(src), "-vn"]
    if delay:
        cmd += ["-af", f"adelay=delays={round(delay * sr_in)}S:all=1"]
    cmd += ["-ac", "1", "-ar", "16000"]
    if out:
        return subprocess.run(cmd + ["-c:a", "pcm_s16le", str(out)], check=True)
    import numpy as np
    raw = subprocess.run(cmd + ["-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32)


def wav_lag(raw, wav):
    """atraso (s) do audio.wav em relação a uma extração sem atraso do bruto, medido no trecho mais alto do 1º minuto"""
    import numpy as np, wave
    a = wav16(raw, t=60)
    w = wave.open(str(wav))
    b = np.frombuffer(w.readframes(min(w.getnframes(), 16000 * 61)), np.int16).astype(np.float32)
    e = np.convolve(a ** 2, np.ones(1600), "same")
    c = int(np.argmax(e[24000:-24000])) + 24000                   # centro de 3 s de voz
    seg = a[c - 24000: c + 24000]
    lo, hi = max(0, c - 24000 - 3200), min(len(b), c + 24000 + 3200)
    ref = b[lo:hi]
    n = len(ref) + len(seg)
    corr = np.fft.irfft(np.fft.rfft(ref, n) * np.conj(np.fft.rfft(seg, n)), n)[: len(ref) - len(seg) + 1]
    return (lo + int(np.argmax(corr)) - (c - 24000)) / 16000


def fix_delay(jdir, info, raw):
    """palavras e audio.wav no tempo do VÍDEO da câmera (o que os cortes usam)"""
    tdir = jdir / "transcript"
    words, keep = tdir / "words.json", tdir / "words_audiotime.json"
    off = info["off"]
    if not words.exists() or off <= 0.001:
        return
    if not keep.exists():
        shutil.copy(words, keep)
        d = json.load(open(words, encoding="utf-8"))
        for w in d["words"] + d.get("segments", []):
            if w.get("start") is not None:
                w["start"], w["end"] = round(w["start"] + off, 3), round(w["end"] + off, 3)
        d["_time_base"] = (f"tempo do vídeo da câmera: +{off:.6f} s (áudio do bruto começa em start_pts {info['start_pts']}/{info['sr']}); "
                           "audio.wav com o mesmo atraso")
        json.dump(d, open(words, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        say("áudio", f"words.json deslocado +{off * 1000:.1f} ms (original em words_audiotime.json)")
    wav = tdir / "audio.wav"
    if wav.exists():
        lag = wav_lag(raw, wav)
        if abs(lag - off) < 0.004:
            say("áudio", f"audio.wav já está atrasado {lag * 1000:.1f} ms")
        elif abs(lag) < 0.004:
            tmp = wav.with_name("audio_delayed.wav")       # arquivo novo + replace: o hardlink de outra parte fica intacto
            wav16(raw, delay=off, sr_in=info["sr"], out=tmp)
            os.replace(tmp, wav)
            say("áudio", f"audio.wav refeito com {off * 1000:.1f} ms de atraso (lido de volta: {wav_lag(raw, wav) * 1000:.1f} ms)")
        else:
            say("AVISO", f"audio.wav tem {lag * 1000:.1f} ms de atraso, o esperado é 0 ou {off * 1000:.1f}: confira à mão")


# ------------------------------------------------------------------ leitura do bruto
def camera_txt(tags):
    """ISO / obturador / WB quando a câmera grava nos metadados (Blackmagic Cam e outras); vazio se não houver"""
    pick = {}
    for k, v in tags.items():
        kl = k.lower()
        for name in ("iso", "shutter", "aperture", "whitebalancekelvin", "whitebalancetint", "lenstype", "daterecorded"):
            if kl.endswith(name) or kl.endswith("." + name):
                pick[name] = v
    if not pick:
        return "sem metadados de câmera (ISO/WB) no arquivo"
    return " ".join(f"{k}={v}" for k, v in pick.items())


def same_session(job, origin):
    out = []
    for jj in (ROOT / "projects").glob("*/job.json"):
        if jj.parent.name == job:
            continue
        d = json.load(open(jj, encoding="utf-8"))
        o = d.get("origin")
        if o and pathlib.Path(o).parent == pathlib.Path(origin).parent:
            luts = sorted({json.load(open(c, encoding="utf-8")).get("lut") for c in jj.parent.glob("*/cut.json")} - {None, ""})
            out.append((jj.parent.name, pathlib.Path(o).name, luts))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for o in ("--theme", "--same-raw-as"):
        if o in sys.argv:
            args.remove(opt(o))
    for v in opts("--product"):
        args.remove(v)
    if len(args) != 2:
        sys.exit(__doc__)
    job, rawarg = args
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", job):
        sys.exit(f"nome do job em kebab-case pelo conteúdo do vídeo: {job!r}")
    if rawarg.startswith("\\\\"):
        sys.exit("caminho de rede (\\\\servidor\\…): use o mesmo arquivo por uma letra de drive mapeada")
    products = opts("--product")
    for p in products:
        if p not in PRODUCTS:
            sys.exit(f"produto {p!r} não existe; há: {', '.join(PRODUCTS)}")
    raw = pathlib.Path(os.path.abspath(rawarg))       # abspath, não resolve(): resolve() num drive mapeado devolve o UNC
    if not raw.is_file():
        sys.exit(f"bruto não encontrado: {raw}")
    jdir = ROOT / "projects" / job
    slug = job.replace("-", "_")
    print(f"== {job}")
    for d in ("raw", "transcript", "media"):
        (jdir / d).mkdir(parents=True, exist_ok=True)

    # ---- bruto
    dst = raw if raw.parent == jdir / "raw" else jdir / "raw" / raw.name
    if dst.exists() or dst.is_symlink():
        say("existe", rel(dst))
    elif "--link" in sys.argv:
        try:
            os.symlink(str(raw), str(dst))
            say("link", f"{rel(dst)} -> {raw}")
        except OSError as e:
            sys.exit(f"não consegui criar o link ({e}); no Windows ative o Modo de Desenvolvedor ou rode sem --link")
    else:
        print(f"  copiando {raw.name} ({raw.stat().st_size / 2**30:.1f} GB)…", flush=True)
        shutil.copy2(raw, dst)
        say("cópia", rel(dst))

    jj = jdir / "job.json"
    meta = json.load(open(jj, encoding="utf-8")) if jj.exists() else {}
    meta.setdefault("created", datetime.date.today().isoformat())
    meta.setdefault("origin", str(raw))
    meta.setdefault("raw", f"raw/{dst.name}")
    if opt("--theme"):
        meta["theme"] = opt("--theme")
    meta.setdefault("theme", "neutral")
    jj.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # ---- ffprobe
    info = vetools.probe(raw)
    vert = info["h"] > info["w"]
    print(f"\n  bruto    {raw.name}: {info['codec']} {info['pix']}, rotation {info['rot']} -> {info['w']}x{info['h']} "
          f"({'em pé: o quadro inteiro é 9:16, sem crop' if vert else 'deitado (16:9)'}), {info['fps']} fps, {info['dur'] / 60:.1f} min")
    print(f"  áudio    começa {info['off'] * 1000:.1f} ms depois do vídeo"
          + (" -> palavras e audio.wav precisam do mesmo atraso (--transcribe faz)" if info["off"] > 0.001 else ""))
    cam = camera_txt(info["tags"])
    print(f"  câmera   {cam}")
    for j, f, luts in same_session(job, raw):
        print(f"  sessão   {j} usa {f} da mesma pasta" + (f", LUT {', '.join(luts)}: mesma luz e ajustes = pode usar" if luts else ""))

    # ---- outra parte da mesma gravação
    lut, lut_note = "", "sem LUT: a câmera já grava em Rec.709. Câmera em log (Apple Log etc.)? gere candidatas com " \
                        "common/color_stills.sh, meça a pele com common.skin_measure e ponha aqui luts/<job>_<x>.cube"
    sibling = opt("--same-raw-as")
    if sibling:
        S = vetools.job_dir(sibling)
        for f in ("words.json", "words_audiotime.json"):
            if (S / "transcript" / f).exists() and not (jdir / "transcript" / f).exists():
                shutil.copy(S / "transcript" / f, jdir / "transcript" / f)
                say("cópia", f"transcript/{f} de {sibling}")
        for f in ("transcript/audio.wav", "media/cam_709.mov"):
            if (S / f).exists() and not (jdir / f).exists():
                os.link(S / f, jdir / f)
                say("hardlink", f"{f} = o de {sibling}")
        cuts = [json.load(open(c, encoding="utf-8")) for c in S.glob("*/cut.json")]
        lut0 = next((c["lut"] for c in cuts if c.get("lut")), "")
        if lut0:
            lut, lut_note = lut0, f"mesma gravação de {sibling}: a LUT aprovada dela"

    # ---- produtos
    print()
    for p in products:
        mdir = ROOT / PRODUCTS[p]
        if not mdir.is_dir():
            say("AVISO", f"modelos de {p} não existem em {PRODUCTS[p]}")
            continue
        for f in sorted(mdir.rglob("*")):
            if f.is_dir() or f.name.startswith("_") or "__pycache__" in f.parts:
                continue
            txt = f.read_text(encoding="utf-8")
            for k, v in (("__JOB__", job), ("__SLUG__", slug), ("__PRODUCT__", p), ("__RAW__", f"raw/{dst.name}"),
                         ("__LUT__", lut), ("__LUT_NOTE__", lut_note.replace('"', "'"))):
                txt = txt.replace(k, v)
            write_new(jdir / p / f.relative_to(mdir), txt)

    # ---- transcrição
    words = jdir / "transcript" / "words.json"
    if "--transcribe" in sys.argv and not words.exists():
        vetools.gpu_free_or_exit()
        print("\n  transcrevendo (GPU ≈10 s por minuto de áudio; CPU bem mais)…", flush=True)
        subprocess.run([sys.executable, "-m", "common.transcribe", job, "--file", f"raw/{dst.name}"], check=True,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), cwd=str(ROOT), stdout=subprocess.DEVNULL)
    if words.exists():
        fix_delay(jdir, info, raw)
        txt = jdir / "transcript" / "transcript_with_times.txt"
        if not txt.exists():
            subprocess.run([sys.executable, "-m", "common.transcript_txt", job], check=True, cwd=str(ROOT),
                           env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"), stdout=subprocess.DEVNULL)
        n = len(json.load(open(words, encoding="utf-8"))["words"])
        say("text", f"{rel(txt)} ({n} palavras): leia inteiro antes de cortar")

    print(f"""
próximos passos (skill edit-video):
  1  ler transcript/transcript_with_times.txt inteiro; python -m common.suggest_retakes {job}
  2  cor: LUT da mesma sessão, ou candidatas (common/color_stills.sh) medidas com python -m common.skin_measure
  3  <product>/cut.json: seq de faixas de palavras; python -m common.retake_scan {job} --cut <product> --run
  4  o produto: {', '.join(f'skill {SKILL[p]} ({p})' for p in products) or 'escolha com --product'}""")


if __name__ == "__main__":
    main()
