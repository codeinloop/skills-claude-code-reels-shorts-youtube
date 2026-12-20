#!/usr/bin/env python3
"""Caixa da cabeça ao longo do tempo num vídeo HORIZONTAL (vídeo do YouTube já editado: câmera cheia na abertura e
facecam redonda no canto durante a gravação de tela), para o enquadramento da câmera do kit cartoon-explicativo.

Mesmo detector do face_track.py (Haar frontal, 4 quadros/s), mas sem achatar o quadro em 9:16 e com as caixas em px do
próprio vídeo. Só valem cabeças grandes (altura da caixa Haar ≥ --min-h px do vídeo, padrão 18 % da altura): a facecam
do canto (≈ 9 % da altura) não pode enquadrar um plano split/cam (seria um zoom de 6x num círculo de 190 px).

Saída (formato do face_track.py, em px do vídeo): {"w", "h", "fps", "boxes", "heads", "pct", "big": [[t0, t1], ...]}
`big` = trechos com câmera cheia (cabeça grande em ≥ 60 % das amostras de cada janela de 1 s).

usage: python -m common.face_track_wide <video> <out.json> [--min-h 0.18] [--sheet out.jpg]   (python com cv2: o do venv do WhisperX + requirements/extras.txt)
"""
import json, pathlib, subprocess, sys

import cv2
import numpy as np

from common import vetools
from common.face_track import head

FPS_S = 4


def probe(src):
    s = json.loads(subprocess.run([vetools.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                   "-of", "json", str(src)], capture_output=True, text=True).stdout)["streams"][0]
    return int(s["width"]), int(s["height"])


def track(src, min_h):
    W, H = probe(src)
    SW = 960
    SH = round(H * SW / W / 2) * 2
    K = W / SW
    cmd = [vetools.FFMPEG, "-nostdin", "-v", "error", "-i", str(src), "-vf", f"fps={FPS_S},scale={SW}:{SH},format=gray",
           "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    out, k, n = [], 0, SW * SH
    mpx = int(min_h * H / K)
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        img = cv2.equalizeHist(np.frombuffer(buf, np.uint8).reshape(SH, SW))
        f = det.detectMultiScale(img, scaleFactor=1.08, minNeighbors=6, minSize=(mpx, mpx))
        t = round(k / FPS_S, 3)
        if len(f):
            x, y, w, h = max(f, key=lambda r: r[2] * r[3])
            out.append([t] + [round(v * K, 1) for v in (x, y, x + w, y + h)])
        else:
            out.append([t, None])
        k += 1
    p.wait()
    return W, H, out


def main():
    src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    min_h = float(sys.argv[sys.argv.index("--min-h") + 1]) if "--min-h" in sys.argv else 0.18
    W, H, boxes = track(src, min_h)
    heads = [[b[0]] + [round(v, 1) for v in head(b[1:])] if b[1] is not None else [b[0], None] for b in boxes]
    hb = np.array([h[1:] for h in heads if h[1] is not None])
    pct = {name: [round(float(np.percentile(hb[:, i], q)), 1) for q in (5, 50, 95, 100)]
           for i, name in enumerate(("x0", "y0", "x1", "y1"))} if len(hb) else {}
    # trechos de câmera cheia: janelas de 1 s com rosto grande em >= 60 % das amostras
    big, cur = [], None
    for i in range(0, len(boxes), FPS_S):
        win = boxes[i:i + FPS_S]
        ok = sum(1 for b in win if b[1] is not None) >= 0.6 * len(win)
        t0 = win[0][0]
        if ok and cur is None:
            cur = [t0, t0 + 1]
        elif ok:
            cur[1] = t0 + 1
        elif cur is not None:
            big.append(cur); cur = None
    if cur is not None:
        big.append(cur)
    json.dump(dict(w=W, h=H, fps=FPS_S, boxes=boxes, heads=heads, pct=pct, big=big), open(dst, "w"), indent=0)
    miss = sum(1 for b in boxes if b[1] is None)
    print(f"{dst}: {len(boxes)} amostras, {len(boxes) - miss} com cabeça grande; câmera cheia em {big}")
    if "--sheet" in sys.argv and len(hb):
        sheet = pathlib.Path(sys.argv[sys.argv.index("--sheet") + 1])
        idx = [i for i, b in enumerate(boxes) if b[1] is not None]
        pick = [idx[int(j * (len(idx) - 1) / 11)] for j in range(12)] if len(idx) >= 12 else idx
        tiles = []
        for i in pick:
            t = boxes[i][0]
            r = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                                "-vf", "scale=480:270", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
            im = np.frombuffer(r.stdout, np.uint8).reshape(270, 480, 3).copy()
            s = 480 / W
            x0, y0, x1, y1 = heads[i][1:]
            cv2.rectangle(im, (int(x0 * s), int(y0 * s)), (int(x1 * s), int(y1 * s)), (0, 255, 255), 2)
            cv2.putText(im, f"{t:.1f}", (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            tiles.append(im)
        while len(tiles) % 4:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(sheet), np.vstack([np.hstack(tiles[r:r + 4]) for r in range(0, len(tiles), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(sheet)


if __name__ == "__main__":
    main()
