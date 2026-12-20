#!/usr/bin/env python3
"""Check that this machine can run the whole workflow. Any python 3 works (it does not import the venvs, it runs them).

uso: python -m common.doctor [--quick]     (--quick skips the npx / HyperFrames checks)

Exit 1 when a REQUIRED item is missing; OPTIONAL items only warn.
"""
import os, pathlib, shutil, subprocess, sys

from common import vetools

ROOT = vetools.ROOT
HF = "hyperframes@0.8.40"
SKILLS = ["edit-video", "short-video", "long-video", "animation", "hyperframes", "hyperframes-core", "hyperframes-cli",
          "hyperframes-animation", "hyperframes-creative", "hyperframes-keyframes", "hyperframes-registry",
          "hyperframes-audio", "media-use"]
rows, failed = [], False


def run(cmd, timeout=120, env=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def check(name, ok, detail="", required=True):
    global failed
    rows.append(("OK " if ok else ("FALTA" if required else "AVISO"), name, detail))
    failed |= required and not ok


# ffmpeg / ffprobe / encoder
code, out = run([vetools.FFMPEG, "-hide_banner", "-version"])
check("ffmpeg", code == 0, out.splitlines()[0] if code == 0 else vetools.FFMPEG)
code, out = run([vetools.FFPROBE, "-hide_banner", "-version"])
check("ffprobe", code == 0, out.splitlines()[0] if code == 0 else vetools.FFPROBE)
if code == 0:
    enc = vetools.hwenc()
    check("encoder", True, {"videotoolbox": "VideoToolbox (Mac)", "nvenc": "NVENC (NVIDIA)", "sw": "software x264/x265 (lento, mas funciona)"}[enc])

# Windows python defaults to cp1252: accents in prints/pipes break without UTF-8 mode (the scripts open files as utf-8)
if os.name == "nt":
    check("python em UTF-8", sys.flags.utf8_mode == 1,
          "PYTHONUTF8=1" if sys.flags.utf8_mode else "defina a variável de usuário PYTHONUTF8=1", required=False)

# bash (the .sh scripts)
b = vetools.bash()
code, _ = run([b, "-c", "echo ok"])
check("bash", code == 0, b + ("" if os.name != "nt" else "  (Git Bash; o bash do WSL não serve)"))

# whisperx venv
py = vetools.venv_python("whisperx-venv")
if os.path.exists(py):
    env = dict(os.environ)
    if os.name == "nt":
        env["PATH"] = str(pathlib.Path(py).parent.parent / "Lib" / "site-packages" / "torch" / "lib") + os.pathsep + env["PATH"]
    code, out = run([py, "-c", "import warnings; warnings.filterwarnings('ignore'); import torch, whisperx, numpy; "
                     "print(torch.__version__, 'cuda' if torch.cuda.is_available() else 'cpu')"], timeout=300, env=env)
    last = out.splitlines()[-1] if out else ""
    check("whisperx venv", code == 0, f"torch {last}" if code == 0 else last[:200])
    code, out = run([py, "-c", "import cv2; cv2.CascadeClassifier; print(cv2.__version__)"], env=env)
    check("OpenCV (rosto, pele, palestra)", code == 0, f"cv2 {out}" if code == 0 else
          "uv pip install --python <venv> --no-deps -r requirements/extras.txt", required=False)
else:
    check("whisperx venv", False, f"{py} não existe")

# ocio venv (only for Apple Log footage)
py = vetools.venv_python("ocio-venv")
if os.path.exists(py):
    code, out = run([py, "-c", "import PyOpenColorIO as o, numpy; print(o.__version__)"])
    check("ocio venv", code == 0, f"OpenColorIO {out}" if code == 0 else out[:200], required=False)
else:
    check("ocio venv", False, "só precisa para câmera em Apple Log (LUT)", required=False)
lut = ROOT / "luts" / "applelog2_to_709_aces2.cube"
check("LUT base Apple Log 2", lut.exists(), str(lut.relative_to(ROOT)), required=False)

# node / HyperFrames
node = shutil.which("node")
code, out = run([node, "--version"]) if node else (1, "")
check("node", code == 0, out if code == 0 else "não encontrado (Node 22+)")
if "--quick" not in sys.argv and node:
    npx = shutil.which("npx") or "npx"
    code, out = run([npx, "--yes", HF, "--version"], timeout=600)
    check(HF, code == 0, out.splitlines()[-1] if out else "")
    code, out = run([npx, "--yes", HF, "doctor"], timeout=600)
    check("hyperframes doctor", code == 0, "ok" if code == 0 else "rode `npx hyperframes@0.8.40 doctor` e veja o que falta",
          required=False)

# temas: fontes (OFL, no repo) e GSAP (baixado do npm na 1ª composição, não é redistribuído)
sys.path.insert(0, str(ROOT))
try:
    from animation import theme
    missing = [f"{n}: {f['file']}" for n in theme.names() for f in theme.load(n).FONTS.values() if not (theme.FONTS / f["file"]).exists()]
    check("temas e fontes", not missing, ", ".join(theme.names()) if not missing else "faltando " + "; ".join(missing))
except Exception as e:                       # noqa: BLE001
    check("temas e fontes", False, str(e)[:200])
from animation import hf
gs = hf.GSAP_DIR / "gsap.min.js"
check("GSAP " + hf.GSAP_VER, gs.exists(), str(gs) if gs.exists() else "baixa sozinho na 1ª composição (npm pack)", required=False)

# skills in the repo
missing = [s for s in SKILLS if not (ROOT / ".claude" / "skills" / s / "SKILL.md").exists()]
check("skills do projeto", not missing, "todas em .claude/skills" if not missing else "faltando: " + ", ".join(missing))
sfx = ROOT / ".claude" / "skills" / "media-use" / "audio" / "assets" / "sfx"
check("biblioteca de SFX", sfx.is_dir() and any(sfx.glob("*.mp3")), str(sfx.relative_to(ROOT)))

w = max(len(r[1]) for r in rows)
for st, name, detail in rows:
    print(f"[{st:5s}] {name:{w}s}  {detail}")
print("\n" + ("Tudo pronto." if not failed else "Falta algo obrigatório (FALTA acima)."))
sys.exit(1 if failed else 0)
