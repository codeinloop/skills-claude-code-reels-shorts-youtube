#!/usr/bin/env python3
"""Face box over time in a vertical base video, so overlays never land on the face.

Reads the base (the assembled cut, 9:16) at FPS_S frames per second through ffmpeg (downscaled, gray), runs OpenCV's
Haar frontal-face detector on each frame and writes <out.json>:
    {"w": 1080, "h": 1920, "fps": 4, "boxes": [[t, x0, y0, x1, y1] | [t, null], ...], "heads": [...], "pct": {...}}
in composition px (1080x1920) at camera scale 1.0. The Haar box (`boxes`) runs from mid-forehead to just under the lower
lip; `heads` = `head()` of it, widened to the hairline and the chin, which is what must stay clear (checked by eye
on --sheet contact sheets: the yellow box ends at the chin/beard line).

Run with a python that has cv2 (vetools.cv2_python(): the WhisperX venv with requirements/extras.txt, or VE_CV2_PY).
usage: python -m common.face_track <base.mp4> <out.json> [--sheet out.jpg]
"""
import json, pathlib, subprocess, sys

import cv2
import numpy as np

from common import vetools

FPS_S = 4
SW, SH = 540, 960            # analysis size
K = 1080 / SW                # → composition px


def head(b):
    """Haar box → head box (hairline to chin, ears): the box covers brows→lower lip, so the chin sits ≈0.22 h
    below it and the hairline ≈0.35 h above it"""
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0
    return [x0 - 0.08 * w, y0 - 0.35 * h, x1 + 0.08 * w, y1 + 0.22 * h]


def track(src):
    cmd = [vetools.FFMPEG, "-nostdin", "-v", "error", "-i", str(src), "-vf", f"fps={FPS_S},scale={SW}:{SH},format=gray",
           "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    out, k, n = [], 0, SW * SH
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        img = np.frombuffer(buf, np.uint8).reshape(SH, SW)
        img = cv2.equalizeHist(img)
        f = det.detectMultiScale(img, scaleFactor=1.08, minNeighbors=6, minSize=(110, 110))
        t = round(k / FPS_S, 3)
        if len(f):
            x, y, w, h = max(f, key=lambda r: r[2] * r[3])
            out.append([t] + [round(v * K, 1) for v in (x, y, x + w, y + h)])
        else:
            out.append([t, None])
        k += 1
    p.wait()
    return out


def main():
    src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    boxes = track(src)
    hb = np.array([head(b[1:]) for b in boxes if b[1] is not None])
    pct = {name: [round(float(np.percentile(hb[:, i], q)), 1) for q in (5, 50, 95, 100)]
           for i, name in enumerate(("x0", "y0", "x1", "y1"))} if len(hb) else {}
    miss = sum(1 for b in boxes if b[1] is None)
    heads = [[b[0]] + [round(v, 1) for v in head(b[1:])] if b[1] is not None else [b[0], None] for b in boxes]
    json.dump(dict(w=1080, h=1920, fps=FPS_S, boxes=boxes, heads=heads, pct=pct), open(dst, "w", encoding="utf-8"), indent=0)
    print(f"{dst}: {len(boxes)} frames, {miss} sem rosto; head box percentiles (5/50/95/max):")
    for k_, v in pct.items():
        print(f"  {k_}: {v}")
    if "--sheet" in sys.argv:          # contact sheet with the head box, to check the box against the real chin
        sheet = pathlib.Path(sys.argv[sys.argv.index("--sheet") + 1])
        idx = [i for i, b in enumerate(boxes) if b[1] is not None]
        pick = [idx[int(j * (len(idx) - 1) / 11)] for j in range(12)]
        tiles = []
        for i in pick:
            t = boxes[i][0]
            r = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                                "-vf", "scale=360:640", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
            im = np.frombuffer(r.stdout, np.uint8).reshape(640, 360, 3).copy()
            s = 360 / 1080
            x0, y0, x1, y1 = head(boxes[i][1:])
            cv2.rectangle(im, (int(x0 * s), int(y0 * s)), (int(x1 * s), int(y1 * s)), (0, 255, 255), 2)
            bx = boxes[i][1:]
            cv2.rectangle(im, (int(bx[0] * s), int(bx[1] * s)), (int(bx[2] * s), int(bx[3] * s)), (255, 0, 255), 1)
            cv2.putText(im, f"{t:.1f}", (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            tiles.append(im)
        rows = [np.hstack(tiles[r:r + 6]) for r in range(0, 12, 6)]
        cv2.imwrite(str(sheet), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(sheet)


if __name__ == "__main__":
    main()
