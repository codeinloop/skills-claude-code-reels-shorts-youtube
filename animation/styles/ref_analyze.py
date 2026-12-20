"""Decompõe um vídeo de referência (um Reels/TikTok/YouTube de outra pessoa) para escrever o estilo dele como uma ficha
em animation/styles/<slug>.md.

uso (raiz do repo, python do venv do WhisperX; com transcrição use a trava da GPU):
    python -m common.gpu_lock --name <quem> -- python -m animation.styles.ref_analyze <video> <slug> [--no-transcript]
                                                                                       [--scene 0.3] [--language pt]

Saída em animation/styles/references/<slug>/ (nada dali vai para o git: o vídeo e a fala são de outra pessoa):
    ref.<ext>              cópia da referência (o original nunca é movido)
    probe.txt              tamanho, fps, duração, rotação, áudio
    sheet_NN.jpg           folhas de contato, 1 quadro/s, 10x2 por folha (20 s cada)
    cuts.txt             cortes de cena (score de cena do ffmpeg > --scene), em segundos
    frame_<t>.jpg         quadro inteiro 0,3 s depois de cada corte (e em 0,3 s)
    motion_<t>.jpg      tira a 6 fps dos 2 s depois de cada corte: entradas, movimento de câmera, contadores
    transition_<t>.jpg      tira a 30 fps de 0,4 s em volta de cada corte: corte seco, chicote, fade, slide
    transcript.txt        trechos do WhisperX com tempos, para casar o que é dito com o que aparece
    volume.txt             piso, mediana e pico do volume em janelas de 50 ms (tem trilha por baixo da fala ou não)

Depois olhe as folhas, quadros e tiras e escreva a ficha: layout em px, tipografia, cores (em papéis do tema), legenda,
gramática de movimento, cadência de cena, um beat map da referência e como montar cada peça com as nossas ferramentas.
"""
import json, pathlib, re, shutil, subprocess, sys

from common import vetools

FF, FP = vetools.FFMPEG, vetools.FFPROBE
OUT = pathlib.Path(__file__).resolve().parent / "references"


def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def run(args, **kw):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def ff(*args):
    r = run([FF, "-nostdin", "-v", "error", "-y", *args])
    if r.returncode:
        raise SystemExit(f"ffmpeg falhou: {' '.join(map(str, args))}\n{r.stderr[-800:]}")


def volume(ref, window=0.05):
    """volume em janelas de 50 ms (mono 8 kHz, sem numpy): piso, mediana e pico em dB; o piso diz se há trilha"""
    import array, math
    pcm = subprocess.run([FF, "-nostdin", "-v", "error", "-i", str(ref), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = array.array("h")
    x.frombytes(pcm[: len(pcm) // 2 * 2])
    n = int(8000 * window)
    db = []
    for k in range(0, len(x) - n + 1, n):
        e = sum(v * v for v in x[k:k + n]) / n
        db.append(10 * math.log10(e / 32768 ** 2) if e > 0 else -120.0)
    if not db:
        return None
    o = sorted(db)
    q = lambda f: round(o[min(len(o) - 1, int(f * len(o)))], 1)
    return dict(floor=q(0.05), p25=q(0.25), median=q(0.5), peak=q(0.98), below_50=round(sum(d < -50 for d in db) / len(db), 3))


def main():
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in ("--scene", "--language")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    src, slug = pathlib.Path(args[0]).expanduser().resolve(), args[1]
    scene = float(opt("--scene", 0.3))
    out = OUT / slug
    out.mkdir(parents=True, exist_ok=True)
    ref = out / f"ref{src.suffix.lower()}"
    if not ref.exists():
        shutil.copy2(src, ref)

    p = json.loads(run([FP, "-v", "error", "-show_format", "-show_streams", "-of", "json", ref]).stdout)
    dur = float(p["format"]["duration"])
    lines = [f"arquivo original: {src.name}", f"duração: {dur:.2f} s"]
    for s in p["streams"]:
        if s["codec_type"] == "video":
            rot = next((d.get("rotation") for d in s.get("side_data_list", []) if "rotation" in d), 0)
            lines.append(f"vídeo: {s['codec_name']} {s['width']}x{s['height']} {s['avg_frame_rate']} fps, rotação {rot}")
        elif s["codec_type"] == "audio":
            lines.append(f"áudio: {s['codec_name']} {s.get('sample_rate')} Hz {s.get('channels')} canais")
    (out / "probe.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    ff("-i", ref, "-vf", "fps=1,scale=240:-1,tile=10x2", out / "sheet_%02d.jpg")      # 1 quadro/s, 20 por folha

    r = run([FF, "-nostdin", "-i", ref, "-vf", f"select='gt(scene,{scene})',showinfo", "-an", "-f", "null", "-"])
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > 0.2]       # um por clarão
    (out / "cuts.txt").write_text("\n".join(f"{c:.2f}" for c in cuts) + "\n", encoding="utf-8")
    print(f"{len(cuts)} cortes de cena: {' '.join(f'{c:.1f}' for c in cuts)}")
    for t in [0.0] + cuts:
        tag = f"{t:06.2f}"
        ff("-ss", t + 0.3, "-i", ref, "-frames:v", 1, out / f"frame_{tag}.jpg")
        ff("-ss", t, "-t", 2, "-i", ref, "-vf", "fps=6,scale=180:-1,tile=12x1", "-frames:v", 1, out / f"motion_{tag}.jpg")
        if t > 0:
            ff("-ss", max(0, t - 0.2), "-t", 0.4, "-i", ref, "-vf", "fps=30,scale=150:-1,tile=12x1", "-frames:v", 1,
               out / f"transition_{tag}.jpg")

    v = volume(ref)
    if v:
        tem = ("sem trilha: pausas chegam ao silêncio" if v["floor"] < -55 else
               "som contínuo por baixo da fala (trilha, ambiente ou ruído): ouça uma pausa" if v["floor"] > -45 else
               "piso intermediário: trilha muito baixa ou sala com ruído; ouça uma pausa")
        txt = (f"volume em janelas de 50 ms (dB): piso {v['floor']}, p25 {v['p25']}, mediana {v['median']}, pico {v['peak']}; "
               f"{v['below_50'] * 100:.0f}% das janelas abaixo de -50 dB\n{tem}\n")
        (out / "volume.txt").write_text(txt, encoding="utf-8")
        print(txt, end="")

    if "--no-transcript" in sys.argv:
        print(f"análise em {out}")
        return
    vetools.gpu_free_or_exit()
    from common import whisper                      # só no venv do WhisperX
    M = whisper.Models(opt("--language", "pt"), align=False)
    segs = [s for s in M.model.transcribe(whisper.audio(ref), batch_size=8, language=M.lang)["segments"]]
    (out / "transcript.txt").write_text(
        "".join(f"{s['start']:6.2f}-{s['end']:6.2f}  {s['text'].strip()}\n" for s in segs), encoding="utf-8")
    print(f"análise em {out}")


if __name__ == "__main__":
    main()
