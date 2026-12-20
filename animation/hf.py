"""HyperFrames 0.8.40 (HTML + GSAP renderizado em vídeo) do jeito que este repo usa: versão fixa, GSAP local, render 4K
sem encher o disco, checagem antes do render e o master de cor/loudness depois.

    from animation import hf
    hf.prepare(comp)                      # vendor/gsap.min.js (+ plugins), hyperframes.json
    hf.check(comp)                        # npx hyperframes validate: erro de runtime ou de layout bloqueia
    hf.render(comp, out, vertical=True)    # 4K em pé (2160x3840) com NVENC quando há; --draft = 1080
    hf.master(out)                         # tags bt709 no bitstream + loudness de volta ao alvo

Por que cada coisa:
- versão fixa: um `npx hyperframes` sem versão muda como o gráfico renderiza de um dia para o outro.
- GSAP: vem do pacote npm (gsap@3.15.0, cache em ~/.cache/video-editor/gsap-3.15.0) e é copiado para cada composição;
  a licença do GSAP permite usar, então o repo não redistribui o arquivo.
- 4K: a captura padrão grava cada quadro RGBA cru (33 MB por quadro em 4K: 116 GB para 2 min); HF_CAPTURE_PARALLEL_STREAM
  manda os quadros dos workers direto para o encoder. O diretório de trabalho do render é o TEMP do sistema: aponte
  VE_TMP para um disco com espaço.
- h264_nvenc deixa primaries/transfer sem valor no bitstream (só a matriz diz bt709): o master escreve bt709 no SPS.
"""
import json, os, pathlib, shutil, subprocess, sys, tarfile

from common import vetools
from common.vetools import FF, run

HF = "hyperframes@0.8.40"
GSAP_VER = "3.15.0"
GSAP_DIR = vetools.CACHE / f"gsap-{GSAP_VER}" / "package" / "dist"

HYPERFRAMES_JSON = {
    "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
    "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
    "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
    "media": {"autoProxy": True},
}


def npx(*args):
    return [vetools.npx(), "--yes", HF, *[str(a) for a in args]]


def gsap_dist():
    """pasta dist do gsap@3.15.0 (baixa com `npm pack` na primeira vez)"""
    if (GSAP_DIR / "gsap.min.js").exists():
        return GSAP_DIR
    dst = GSAP_DIR.parents[1]
    dst.mkdir(parents=True, exist_ok=True)
    npm = shutil.which("npm") or shutil.which("npm.cmd") or "npm"
    r = subprocess.run([npm, "pack", f"gsap@{GSAP_VER}", "--silent"], cwd=str(dst), capture_output=True, text=True,
                       shell=os.name == "nt")
    tgz = dst / (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else f"gsap-{GSAP_VER}.tgz")
    if not tgz.exists():
        raise SystemExit(f"npm pack gsap@{GSAP_VER} falhou: {r.stderr[-500:]}")
    with tarfile.open(tgz) as t:
        t.extractall(dst, filter="data")
    tgz.unlink()
    return GSAP_DIR


def prepare(comp, plugins=()):
    """vendor/gsap.min.js (+ plugins, ex. "DrawSVGPlugin") e hyperframes.json numa pasta de composição"""
    comp = pathlib.Path(comp)
    (comp / "vendor").mkdir(parents=True, exist_ok=True)
    d = gsap_dist()
    for f in ["gsap.min.js"] + [f"{p}.min.js" for p in plugins]:
        shutil.copy(d / f, comp / "vendor" / f)
    (comp / "hyperframes.json").write_text(json.dumps(HYPERFRAMES_JSON, indent=2), encoding="utf-8")


def check(comp, quiet=False):
    """carrega a composição no Chrome sem tela: erro de runtime ou de layout (o guarda dos templates escreve
    `LAYOUT …` no console) bloqueia o render"""
    r = subprocess.run(npx("validate", pathlib.Path(comp).resolve(), "--json", "--no-contrast"), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=str(vetools.ROOT))
    try:
        out = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        raise SystemExit(f"hyperframes validate não respondeu JSON:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    if not quiet:
        for w in out.get("warnings", []):
            print("  ", w["text"].replace("LAYOUT-INFO ", ""))
    for e in out.get("errors", []):
        print("  ERRO", e["text"])
    if out.get("errors"):
        raise SystemExit(f"{pathlib.Path(comp).name}: {len(out['errors'])} erro(s) de layout/runtime, render bloqueado")
    return out


def env_render():
    tmp = vetools.tmp_dir()
    return dict(os.environ, TEMP=str(tmp), TMP=str(tmp), HYPERFRAMES_EXTRACT_CACHE_DIR=str(tmp / "hf-extract-cache"),
                NODE_OPTIONS="--max-old-space-size=8192",      # 6 workers de captura passam dos 4 GB padrão do V8
                HF_CAPTURE_PARALLEL_STREAM="true")


def render(comp, out, vertical=True, draft=False, alpha=False, fps=vetools.FPS, check_before=True, extra=()):
    """composição → vídeo. Em pé: CSS 1080x1920 → 2160x3840 (portrait-4k). Deitado: 1920x1080 → 3840x2160.
    draft = tamanho CSS, qualidade draft. alpha = ProRes 4444 .mov com transparência (sobreposição para o longo)."""
    if check_before:
        check(comp, quiet=True)
    vetools.gpu_free_or_exit()
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    res = ("portrait" if vertical else "landscape") + ("" if draft else "-4k")
    cmd = npx("render", pathlib.Path(comp).resolve(), "--fps", fps, "--quiet", "-o", out.resolve(), "--resolution", res)
    if alpha:
        cmd += ["--format", "mov"]
    else:
        cmd += ["--quality", "draft" if draft else "delivery"]
        if not draft and vetools.hwenc() != "sw":
            cmd += ["--gpu"]                                  # x264 em 4K: 263 s para 51 s de vídeo
    if os.environ.get("VE_HF_WORKERS"):                       # menos workers do Chrome quando falta RAM
        cmd += ["--workers", os.environ["VE_HF_WORKERS"]]
    run(cmd + list(extra), env=env_render(), cwd=str(vetools.ROOT))
    print(out)
    return out


def master(out, lufs=-14):
    """depois do render: tags bt709 no bitstream (vídeo copiado) e loudness de volta ao alvo (os efeitos sonoros mexem
    alguns décimos)"""
    out = pathlib.Path(out)
    got = vetools.lufs_of(out)
    aud = (["-c:a", "copy"] if abs(got - lufs) < 0.4 else
           ["-af", f"volume={lufs - got:.2f}dB,alimiter=limit=0.89:level=false", "-c:a", "aac", "-b:a", "256k", "-ar", "48000"])
    tmp = out.with_name(out.stem + "_m.mp4")
    run([FF, "-nostdin", "-v", "error", "-y", "-i", out, "-map", "0:v", "-map", "0:a", "-c:v", "copy"] + vetools.H264_TAGS + vetools.BT709 + aud
        + ["-movflags", "+faststart", tmp])
    tmp.replace(out)
    print(f"master: {got:.1f} → {vetools.lufs_of(out):.1f} LUFS, bt709 no bitstream")


def snapshot(comp, tempos, out_dir=None):
    """quadros da composição sem renderizar o vídeo (rápido, para conferir layout)"""
    cmd = npx("snapshot", pathlib.Path(comp).resolve(), "--at", ",".join(f"{t:.2f}" for t in tempos), "--no-end",
              "--describe", "false")
    if out_dir:
        cmd += ["-o", pathlib.Path(out_dir).resolve()]
    run(cmd, cwd=str(vetools.ROOT))


def contact_sheet(video, tempos, out, width=360, cols=6):
    """folha de contato de um vídeo pronto nos tempos dados (com o tempo escrito em cada quadro)"""
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    p = vetools.probe(video)
    h = round(width * p["h"] / p["w"] / 2) * 2
    tiles = []
    for k, t in enumerate(tempos):
        f = out.parent / f"_s{k:03d}.png"
        run([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf",
             f"scale={width}:{h}," + vetools.drawtext(f"{t:.1f}"), f])
        tiles.append(f)
    vetools.contact_sheet(tiles, out, min(cols, len(tiles)), out.parent)
    return out


def preview(src, out, width=540):
    """prévia pequena para mandar pelo celular (a entrega continua 4K)"""
    p = vetools.probe(src)
    h = round(width * p["h"] / p["w"] / 2) * 2
    run([FF, "-nostdin", "-v", "error", "-y", "-i", src, "-vf", f"scale={width}:{h}", "-c:v", "libx264", "-preset", "medium",
         "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
    print(out)
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["gsap"]:
        print(gsap_dist())
