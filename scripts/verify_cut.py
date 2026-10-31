#!/usr/bin/env python3
"""Check an assembled cut by ear-proxy: re-transcribe the base and diff it against the words that were kept,
and measure the camera audio at every cut point. Run with the whisperx venv python.

usage: verify_cut.py <job>      (the job's social/build_social.py must define SEQ, PIECES, WORDS, A, COMP)
Device: cuda/float16 when the venv's torch sees a GPU, else cpu/int8.
"""
import difflib, importlib.util, json, os, pathlib, re, subprocess, sys
import vetools

ROOT = pathlib.Path(__file__).resolve().parent.parent
job = sys.argv[1]
spec = importlib.util.spec_from_file_location("b", ROOT / "projects" / job / "social" / "build_social.py")
b = importlib.util.module_from_spec(spec); sys.argv = [sys.argv[0], "noop"]; spec.loader.exec_module(b)

norm = lambda w: re.sub(r"[^\wà-ú]", "", w.lower())
want = [x for x in (norm(b.WORDS[i]["word"]) for s in b.SEQ if "w" in s for i in range(s["w"][0], s["w"][1] + 1)) if x]   # entradas sem "w" = holds (quadro parado)

out = b.COMP / "_verify"
out.mkdir(exist_ok=True)
wav = out / "base.wav"
subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-y", "-i", str(b.COMP / "assets" / "_segs" / "cat.mov"),
                "-ac", "1", "-ar", "16000", str(wav)], check=True)
env = dict(os.environ)
if os.name == "nt":   # ctranslate2 finds cuDNN/cuBLAS through the DLL search path: hand it torch's copies
    env["PATH"] = str(pathlib.Path(sys.executable).parent.parent / "Lib" / "site-packages" / "torch" / "lib") + os.pathsep + env["PATH"]
import torch
dev = "cuda" if torch.cuda.is_available() else "cpu"
subprocess.run([sys.executable, "-m", "whisperx", str(wav), "--model", "large-v3", "--language", "pt", "--device", dev,
                "--compute_type", "float16" if dev == "cuda" else "int8", "--output_dir", str(out), "--output_format", "json"],
               check=True, env=env, capture_output=True)
got_w = [w for s in json.load(open(out / "base.json", encoding="utf-8"))["segments"] for w in s["words"]]
got = [norm(w["word"]) for w in got_w]

print(f"== {job}: {len(want)} palavras esperadas, {len(got)} ouvidas na base")
sm = difflib.SequenceMatcher(a=want, b=got, autojunk=False)
bad = 0
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op != "equal":
        bad += 1
        t = got_w[j1].get("start", "?") if j1 < len(got_w) else "fim"
        print(f"  {op:8s} esperado {' '.join(want[i1:i2]) or '-':40s} ouvido {' '.join(got[j1:j2]) or '-':30s} @base {t}")
print("  transcrição bate com o roteiro" if not bad else f"  {bad} diferença(s)")

# energia no ponto de corte (áudio original da câmera): voz forte aqui = palavra cortada
A = b.A
for k, p in enumerate(b.PIECES):
    for tag, t in (("início", p["a0"]), ("fim", p["a1"])):
        db = max(A.db[A.fr(t) - 1], A.db[A.fr(t)])
        if db > A.thr + 12:
            print(f"  ! pedaço {k} ({p['seg']}) {tag} @{t:.2f}s cai em voz ({db:.0f} dB, limiar {A.thr:.0f})")
