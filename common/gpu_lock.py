#!/usr/bin/env python3
"""Fila da GPU entre agentes/sessões que trabalham ao mesmo tempo (uma GPU de consumo: dois WhisperX, ou um WhisperX + um
render NVENC, travam por minutos; ver references/pitfalls.md). Trava = diretório criado de forma atômica; quem não consegue espera e tenta de novo.

uso: python -m common.gpu_lock [--name quem] -- <comando> [args...]
     python -m common.gpu_lock --status
A trava fica em ~/.cache/video-editor/gpu.lock (VE_GPU_LOCK muda; aponte para uma pasta compartilhada se mais de uma
máquina usar a mesma GPU remota). Uma trava com mais de 90 min é considerada abandonada.
"""
import os, pathlib, shutil, subprocess, sys, time

LOCK = pathlib.Path(os.environ.get("VE_GPU_LOCK") or pathlib.Path.home() / ".cache" / "video-editor" / "gpu.lock")
STALE = 90 * 60


def holder():
    try:
        return (LOCK / "who").read_text(encoding="utf-8")
    except OSError:
        return "?"


def acquire(name):
    t0 = time.time()
    said = False
    while True:
        try:
            LOCK.mkdir(parents=False)
            (LOCK / "who").write_text(f"{name} pid={os.getpid()} desde {time.strftime('%H:%M:%S')}", encoding="utf-8")
            if said:
                print(f"[gpu_lock] pegou a GPU depois de {time.time() - t0:.0f} s", flush=True)
            return
        except FileExistsError:
            try:
                age = time.time() - LOCK.stat().st_mtime
            except OSError:
                continue
            if age > STALE:
                print(f"[gpu_lock] trava abandonada ({age / 60:.0f} min, {holder()}): removendo", flush=True)
                shutil.rmtree(LOCK, ignore_errors=True)
                continue
            if not said:
                print(f"[gpu_lock] GPU ocupada por {holder()}; esperando…", flush=True)
                said = True
            time.sleep(15)


def release():
    shutil.rmtree(LOCK, ignore_errors=True)


def main():
    if "--status" in sys.argv:
        print(holder() if LOCK.exists() else "free")
        return 0
    if "--" not in sys.argv:
        sys.exit(__doc__)
    k = sys.argv.index("--")
    name = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv[:k] else os.path.basename(os.getcwd())
    cmd = sys.argv[k + 1:]
    acquire(name + ": " + " ".join(cmd)[:120])
    try:
        return subprocess.run(cmd).returncode
    finally:
        release()


if __name__ == "__main__":
    sys.exit(main())
