#!/usr/bin/env python3
"""Transcribe a job's raw clip with WhisperX (word-level timestamps). Cached forever.

usage: transcribe.py <job-name> [--force] [--language pt] [--file raw/<camera>.mov] [--device cuda|cpu]

Language is forced (default pt): auto-detect only listens to the first 30 s, and a
silent head gets detected as "en" -> English aligner -> wrong word timestamps.

Device comes from the venv's torch: cuda/float16 when a GPU is visible (NVIDIA + CUDA torch),
otherwise cpu/int8 (Apple Silicon: torch's MPS path is still unreliable for some ops and fails
silently wrong; CPU is slower but never wrong). --device overrides.
"""
import json, os, subprocess, sys, shutil, glob
import vetools

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_PY = vetools.venv_python("whisperx-venv")
FFMPEG = vetools.FFMPEG
MODEL = "large-v3"


def pick_device():
    if "--device" in sys.argv:
        dev = sys.argv[sys.argv.index("--device") + 1]
    else:
        r = subprocess.run([VENV_PY, "-c", "import torch; print(int(torch.cuda.is_available()))"],
                           capture_output=True, text=True)
        dev = "cuda" if r.stdout.strip().endswith("1") else "cpu"
    return dev, ("float16" if dev == "cuda" else "int8"), ("16" if dev == "cuda" else "8")


def whisperx_env():
    """ctranslate2 on Windows resolves cuDNN/cuBLAS through the DLL search path: hand it torch's copies."""
    env = dict(os.environ)
    if os.name == "nt":
        lib = os.path.join(os.path.dirname(os.path.dirname(VENV_PY)), "Lib", "site-packages", "torch", "lib")
        env["PATH"] = lib + os.pathsep + env.get("PATH", "")
    return env


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: transcribe.py <job-name> [--force]")
    job = sys.argv[1]
    force = "--force" in sys.argv
    lang = sys.argv[sys.argv.index("--language") + 1] if "--language" in sys.argv else "pt"
    jdir = os.path.join(ROOT, "projects", job)
    tdir = os.path.join(jdir, "transcript")
    words_path = os.path.join(tdir, "words.json")

    if os.path.exists(words_path) and not force:
        print(f"cached: {words_path} (use --force to redo)")
        return

    raws = [p for p in glob.glob(os.path.join(jdir, "raw", "*")) if not os.path.basename(p).startswith(".")]
    if "--file" in sys.argv:
        raw = sys.argv[sys.argv.index("--file") + 1]
        raw = raw if os.path.isabs(raw) else os.path.join(jdir, raw)
    elif len(raws) == 1:
        raw = raws[0]
    else:
        sys.exit(f"{len(raws)} raws in {jdir}/raw — pass --file <raw> (camera = audio master)")
    os.makedirs(tdir, exist_ok=True)

    wav = os.path.join(tdir, "audio.wav")
    if not os.path.exists(wav):
        print(f"extracting audio -> {wav}")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-i", raw,
                        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)

    dev, ctype, batch = pick_device()
    outdir = os.path.join(tdir, ".whisperx")
    os.makedirs(outdir, exist_ok=True)
    cmd = [VENV_PY, "-m", "whisperx", wav,
           "--model", MODEL,
           "--language", lang,
           "--device", dev,
           "--compute_type", ctype,
           "--batch_size", batch,
           "--output_dir", outdir,
           "--output_format", "json",
           "--print_progress", "True"]
    print("running:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=whisperx_env())

    src = os.path.join(outdir, "audio.json")
    if not os.path.exists(src):
        cands = glob.glob(os.path.join(outdir, "*.json"))
        if not cands:
            sys.exit("whisperx produced no json")
        src = cands[0]
    data = json.load(open(src, encoding="utf-8"))

    words = []
    for seg in data.get("segments", []):
        for w in seg.get("words", []):
            if w.get("start") is None or w.get("end") is None:
                continue  # unalignable token (numerals, some symbols) — no timestamp
            words.append({"word": w.get("word", "").strip(),
                          "start": round(float(w["start"]), 3),
                          "end": round(float(w["end"]), 3),
                          "score": round(float(w.get("score", 0) or 0), 3)})

    out = {
        "source": (os.path.relpath(raw, ROOT) if os.path.splitdrive(raw)[0].lower() == os.path.splitdrive(ROOT)[0].lower()
                   else os.path.abspath(raw)).replace(os.sep, "/"),   # raw on another drive (NAS) has no relative path
        "model": MODEL,
        "device": f"{dev}/{ctype}",
        "language": data.get("language"),
        "words": words,
        "segments": [{"start": s.get("start"), "end": s.get("end"), "text": s.get("text", "").strip()}
                     for s in data.get("segments", [])],
    }
    with open(words_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"wrote {words_path}: {len(words)} words, {len(out['segments'])} segments, lang={out['language']}")


if __name__ == "__main__":
    main()
