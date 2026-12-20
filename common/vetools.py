"""Tudo que muda de uma máquina para outra, num lugar só (`from common import vetools`).

Um Mac (Homebrew, VideoToolbox, venv em bin/python) e um PC com Windows (ffmpeg do winget/chocolatey, NVENC, venv em
Scripts/python.exe, Git Bash) só diferem aqui. Nenhum outro arquivo tem caminho de ferramenta fixo.

Variáveis que trocam a detecção automática:
  VE_FFMPEG / VE_FFPROBE   caminho absoluto dos binários
  VE_HWENC                 videotoolbox | nvenc | sw   (sw = libx264 / libx265)
  VE_CV2_PY                python com opencv, se não for o venv do WhisperX
  VE_GPU_LOCK              pasta da trava da GPU (padrão ~/.cache/video-editor/gpu.lock)
  VE_TMP                   pasta de trabalho dos renders do HyperFrames (padrão ~/.cache/video-editor/tmp)
"""
import json, math, os, pathlib, re, shutil, subprocess, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path(os.path.expanduser("~/.cache/video-editor"))
FPS = 30


def _tool(name, env):
    p = os.environ.get(env)
    if p:
        return p
    hb = f"/opt/homebrew/bin/{name}"          # o shell do agente no Mac nem sempre traz o PATH do Homebrew
    if os.path.exists(hb):
        return hb
    return shutil.which(name) or name


FFMPEG, FFPROBE = _tool("ffmpeg", "VE_FFMPEG"), _tool("ffprobe", "VE_FFPROBE")
FF, FP = FFMPEG, FFPROBE


def job_dir(job):
    """projects/<job> (aceita o nome ou um caminho)"""
    p = pathlib.Path(job)
    return p.resolve() if p.is_dir() else ROOT / "projects" / job


def venv_python(name="whisperx-venv"):
    """~/.cache/video-editor/<name>/bin/python (POSIX) ou Scripts/python.exe (Windows)."""
    base = CACHE / name
    return str(base / "Scripts" / "python.exe") if os.name == "nt" else str(base / "bin" / "python")


def cv2_python():
    """python com opencv (rastreio do rosto): VE_CV2_PY, senão o venv do WhisperX (requirements/extras.txt)."""
    return os.environ.get("VE_CV2_PY") or venv_python("whisperx-venv")


def whisper_env():
    """ambiente para rodar o WhisperX: no Windows o ctranslate2 acha cuDNN/cuBLAS pelo PATH das DLLs do torch."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if os.name == "nt":
        lib = pathlib.Path(venv_python()).parent.parent / "Lib" / "site-packages" / "torch" / "lib"
        env["PATH"] = str(lib) + os.pathsep + env.get("PATH", "")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def whisper_device():
    """(device, compute_type) para o WhisperX: CUDA float16 quando o torch do venv vê uma GPU, senão CPU int8.
    Só funciona dentro do venv do WhisperX. MPS (Mac) fica de fora: falha em silêncio com resultado errado."""
    if os.name == "nt":       # o ctranslate2 acha cuDNN/cuBLAS pelo PATH das DLLs: entregue as cópias do torch
        lib = pathlib.Path(sys.executable).parent.parent / "Lib" / "site-packages" / "torch" / "lib"
        if lib.is_dir() and str(lib) not in os.environ.get("PATH", ""):
            os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")
    import torch
    return ("cuda", "float16") if torch.cuda.is_available() else ("cpu", "int8")


def hwenc():
    e = os.environ.get("VE_HWENC")
    if e:
        return e
    if sys.platform == "darwin":
        return "videotoolbox"
    out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return "nvenc" if "hevc_nvenc" in out else "sw"


BT709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
H264_TAGS = ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"]


def h264_args(bitrate):
    """H.264 8 bits para tela / PIP. O bsf h264_metadata grava as tags bt709 no bitstream: o nvenc (como o
    hevc_videotoolbox) deixa de fora, e editores e players leem o bitstream."""
    enc = {"videotoolbox": ["-c:v", "h264_videotoolbox", "-profile:v", "high"],
           "nvenc": ["-c:v", "h264_nvenc", "-profile:v", "high", "-preset", "p5"],
           "sw": ["-c:v", "libx264", "-preset", "medium"]}[hwenc()]
    return enc + ["-b:v", bitrate] + H264_TAGS


def delivery_vcodec(fps=FPS):
    """H.264 High 8 bits de entrega (pedaços, base, master): qualidade alta, bt709 no bitstream."""
    e = hwenc()
    if e == "nvenc":
        v = ["-c:v", "h264_nvenc", "-profile:v", "high", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "17",
             "-b:v", "0", "-maxrate", "90M", "-bufsize", "180M"]
    elif e == "videotoolbox":
        v = ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", "60M"]
    else:
        v = ["-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "16"]
    return v + ["-g", str(fps * 2)] + H264_TAGS + BT709


def hevc10_args(bitrate):
    """HEVC main10 10 bits para o bake da câmera graduada; ponha pix10() no fim da cadeia de filtros."""
    return {"videotoolbox": ["-c:v", "hevc_videotoolbox", "-profile:v", "main10"],
            "nvenc": ["-c:v", "hevc_nvenc", "-profile:v", "main10", "-preset", "p5"],
            "sw": ["-c:v", "libx265", "-preset", "medium"]}[hwenc()] + ["-b:v", bitrate]


def pix10():
    return "yuv420p10le" if hwenc() == "sw" else "p010le"


def hwdec_args():
    """Decodificação por hardware da câmera. Só VideoToolbox: o NVDEC das RTX 30 (Ampere) não tem HEVC 4:2:2."""
    return ["-hwaccel", "videotoolbox"] if hwenc() == "videotoolbox" else []


def filter_path(p):
    """Caminho dentro de uma opção de filtro do ffmpeg (lut3d=file='...'): barras normais e os dois-pontos do drive
    escapados. As aspas protegem do parser do grafo, a barra invertida do parser de opções."""
    return os.path.abspath(p).replace("\\", "/").replace(":", "\\:")


def font_file():
    """uma fonte para textos de diagnóstico (drawtext em folhas de contato); None = a fonte padrão do ffmpeg"""
    for p in (ROOT / "animation" / "themes" / "_fonts" / "Inter-Bold.ttf", pathlib.Path(r"C:\Windows\Fonts\arial.ttf"),
              pathlib.Path("/System/Library/Fonts/Supplemental/Arial.ttf"), pathlib.Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        if p.exists():
            return p
    return None


def drawtext(text, x=4, y=4, size=22):
    """rótulo amarelo sobre caixa preta (folhas de contato). O texto é escapado: ':' e apóstrofo quebravam o filtro"""
    text = str(text).replace("\\", "/").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\\\%")
    f = font_file()
    ff = f"fontfile='{filter_path(f)}':" if f else ""
    return f"drawtext={ff}text='{text}':x={x}:y={y}:fontsize={size}:fontcolor=yellow:box=1:boxcolor=black@0.6"


def bash():
    """bash para subprocess: no Windows "bash" cai no launcher do WSL (exit 127), então o Git Bash pelo caminho."""
    if os.name == "nt":
        for p in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if os.path.exists(p):
                return p
    return shutil.which("bash") or "bash"


def npx():
    return shutil.which("npx") or "npx"


def url_to_path(u):
    """target_url do OTIO -> caminho local. Caminho simples, file:///Users/..., file:///C:/..."""
    if not u.startswith("file:"):
        return u
    return urllib.request.url2pathname(urllib.parse.urlparse(u).path)


# ------------------------------------------------------------------ execução e mídia
def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def probe(path):
    """ffprobe resumido: w, h (já com a rotação aplicada), rot, fps, dur, pix, codec, off (atraso do áudio em relação ao
    vídeo, s), sr, start_pts do áudio e as tags do formato"""
    j = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                  capture_output=True, text=True, encoding="utf-8").stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    rot = next((sd.get("rotation") for sd in v.get("side_data_list", []) if "rotation" in sd), 0) or 0
    rot = int(float(rot))
    w, h = v["width"], v["height"]
    if abs(rot) in (90, 270):
        w, h = h, w
    off = round(float(a.get("start_time", 0)) - float(v.get("start_time", 0)), 6) if a else 0.0
    return dict(w=w, h=h, rot=rot, fps=v.get("r_frame_rate"), dur=float(j["format"]["duration"]), pix=v.get("pix_fmt"),
                codec=v.get("codec_name"), off=off, sr=int(a["sample_rate"]) if a else 48000,
                start_pts=a.get("start_pts") if a else None, tags=j["format"].get("tags", {}))


def dur(path):
    return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout.strip())


def delivery_4k(path):
    """tamanho de entrega: sempre 4K, em pé (2160x3840) ou deitado (3840x2160), pela orientação do arquivo"""
    p = probe(path)
    return (2160, 3840) if p["h"] > p["w"] else (3840, 2160)


def concat(files, out):
    lst = pathlib.Path(out).with_suffix(".txt")
    lst.write_text("".join(f"file '{pathlib.Path(f).resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    run([FF, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])


def lufs_of(path):
    r = subprocess.run([FF, "-nostdin", "-hide_banner", "-i", str(path), "-map", "0:a", "-af", "ebur128=framelog=quiet",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return float([l for l in r.stderr.splitlines() if l.strip().startswith("I:")][-1].split()[1])


def contact_sheet(stills, out, cols, tmpdir):
    """junta quadros do mesmo tamanho numa folha de contato com `cols` colunas"""
    tmpdir = pathlib.Path(tmpdir)
    rows = []
    for r in range(0, len(stills), cols):
        row = list(stills[r:r + cols])
        if len(row) < cols:                       # completa a última linha com quadros pretos do mesmo tamanho
            blank = tmpdir / "_blank.png"
            run([FF, "-nostdin", "-v", "error", "-y", "-i", str(row[-1]), "-vf", "drawbox=t=fill:c=black", "-frames:v", "1", blank])
            row += [blank] * (cols - len(row))
        o = tmpdir / f"_row{r:04d}.png"
        run([FF, "-nostdin", "-v", "error", "-y"] + sum([["-i", str(x)] for x in row], []) + ["-filter_complex", f"hstack={cols}", o])
        rows.append(o)
    if len(rows) > 1:
        run([FF, "-nostdin", "-v", "error", "-y"] + sum([["-i", str(x)] for x in rows], []) + ["-filter_complex", f"vstack={len(rows)}", "-q:v", "3", out])
    else:
        run([FF, "-nostdin", "-v", "error", "-y", "-i", rows[0], "-q:v", "3", out])
    for f in rows + list(stills) + [tmpdir / "_blank.png"]:
        pathlib.Path(f).unlink(missing_ok=True)
    print(out)


# ------------------------------------------------------------------ GPU compartilhada
GPU_JOBS = (r"whisperx(?![-_]venv)|common[./\\](transcribe|retranscribe_window|verify_cut|window_verify|stumble_scan)|"
            r"common\.(transcribe|retranscribe_window|verify_cut|window_verify|stumble_scan)|"
            r"retake_scan.*--run|hyperframes@[\d.]+\W+render")


def gpu_jobs():
    """Outros trabalhos de vídeo na GPU agora: [(pid, linha de comando)]. Dois WhisperX, ou WhisperX ao lado de um render
    NVENC, travam uma GPU de consumo por minutos. No Windows o nvidia-smi não ajuda (com WDDM lista todo app do desktop
    sem memória), então olha as linhas de comando. Ignora este processo e o pai."""
    mine = {os.getpid(), os.getppid()}
    if os.name == "nt":
        ps = ("Get-CimInstance Win32_Process -Filter \"name='python.exe' or name='pythonw.exe' or name='node.exe'\" | "
              "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout
    else:
        out = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True).stdout
        out = "\n".join("\t".join(l.strip().split(None, 1)) for l in out.splitlines())
    found = []
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition("\t")
        if "gpu_lock" in cmd:          # quem espera a trava (ou é o pai de quem a tem) não está usando a GPU
            continue
        if pid.isdigit() and int(pid) not in mine and re.search(GPU_JOBS, cmd):
            found.append((int(pid), cmd.strip()))
    return found


def gpu_free_or_exit(code=3):
    busy = gpu_jobs()
    if busy:
        print("GPU ocupada por outro trabalho; espere e rode de novo (ou use python -m common.gpu_lock -- <comando>):")
        for pid, cmd in busy:
            print(f"   {pid}  {cmd[:140]}")
        sys.exit(code)


def tmp_dir():
    d = pathlib.Path(os.environ.get("VE_TMP") or CACHE / "tmp")
    d.mkdir(parents=True, exist_ok=True)
    return d


def q0(t, fps=FPS):
    """início de pedaço: volta ao quadro (nunca para dentro da palavra)"""
    return round(int(t * fps + 1e-6) / fps, 4)


def q1(t, fps=FPS):
    """fim de pedaço: avança ao quadro"""
    return round(math.ceil(t * fps - 1e-6) / fps, 4)
