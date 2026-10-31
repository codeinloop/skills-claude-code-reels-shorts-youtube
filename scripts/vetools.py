"""Per-machine tool lookup shared by every script in scripts/ (`import vetools` — scripts/ is sys.path[0]).

A Mac (Homebrew, VideoToolbox, venv at bin/python) and a Windows PC (chocolatey/winget ffmpeg, NVENC,
venv at Scripts/python.exe, Git Bash) differ only here. Override the auto-detection with:
  VE_FFMPEG / VE_FFPROBE   absolute path to the binaries
  VE_HWENC                 videotoolbox | nvenc | sw   (sw = libx264 / libx265)
"""
import os, shutil, subprocess, sys, urllib.parse, urllib.request

CACHE = os.path.expanduser("~/.cache/video-editor")


def _tool(name, env):
    p = os.environ.get(env)
    if p:
        return p
    hb = f"/opt/homebrew/bin/{name}"          # the agent shell on the Mac does not always carry the Homebrew PATH
    if os.path.exists(hb):
        return hb
    return shutil.which(name) or name


FFMPEG, FFPROBE = _tool("ffmpeg", "VE_FFMPEG"), _tool("ffprobe", "VE_FFPROBE")


def venv_python(name):
    """~/.cache/video-editor/<name>/bin/python (POSIX) or Scripts/python.exe (Windows)."""
    base = os.path.join(CACHE, name)
    return os.path.join(base, "Scripts", "python.exe") if os.name == "nt" else os.path.join(base, "bin", "python")


def hwenc():
    e = os.environ.get("VE_HWENC")
    if e:
        return e
    if sys.platform == "darwin":
        return "videotoolbox"
    out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return "nvenc" if "hevc_nvenc" in out else "sw"


def h264_args(bitrate):
    """8-bit H.264 for screen / PIP renders. The h264_metadata bsf forces the bt709 VUI tags into the
    bitstream: nvenc (like hevc_videotoolbox) otherwise leaves them out and editors read the bitstream."""
    enc = {"videotoolbox": ["-c:v", "h264_videotoolbox", "-profile:v", "high"],
           "nvenc": ["-c:v", "h264_nvenc", "-profile:v", "high", "-preset", "p5"],
           "sw": ["-c:v", "libx264", "-preset", "medium"]}[hwenc()]
    return enc + ["-b:v", bitrate,
                  "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"]


def hevc10_args(bitrate):
    """10-bit HEVC main10 for the graded camera bake; put pix10() at the end of the filter chain."""
    return {"videotoolbox": ["-c:v", "hevc_videotoolbox", "-profile:v", "main10"],
            "nvenc": ["-c:v", "hevc_nvenc", "-profile:v", "main10", "-preset", "p5"],
            "sw": ["-c:v", "libx265", "-preset", "medium"]}[hwenc()] + ["-b:v", bitrate]


def pix10():
    return "yuv420p10le" if hwenc() == "sw" else "p010le"


def hwdec_args():
    """Hardware decode of the camera. Only VideoToolbox: NVDEC on Ampere (RTX 30) has no HEVC 4:2:2."""
    return ["-hwaccel", "videotoolbox"] if hwenc() == "videotoolbox" else []


def filter_path(p):
    """A file path inside an ffmpeg filter option, e.g. lut3d=file='...': forward slashes, and the Windows
    drive colon escaped — the quotes protect it from the graph parser, the backslash from the option parser."""
    return os.path.abspath(p).replace("\\", "/").replace(":", "\\:")


def bash():
    """bash for subprocess: on Windows plain "bash" resolves to the WSL launcher (exit 127), so use Git Bash by path."""
    if os.name == "nt":
        for p in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if os.path.exists(p):
                return p
    return shutil.which("bash") or "bash"


def url_to_path(u):
    """OTIO target_url -> local path. Plain paths (what the Mac writes), file:///Users/..., file:///C:/..."""
    if not u.startswith("file:"):
        return u
    return urllib.request.url2pathname(urllib.parse.urlparse(u).path)
