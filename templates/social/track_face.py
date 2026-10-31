"""Face position of the subject along the clip (4 fps thumbnails) → transcript/face_track.json, in CANVAS px (1080x1920).

The camera file is a native portrait recording (2160x3840 after the -90° display matrix that ffmpeg applies on
decode). The subject sways ±180 px around the centre, so the build script uses this track only to put the zoom
origin of each punch-in on the face.

Detector: OpenCV YuNet (face_detection_yunet_2023mar.onnx from opencv_zoo) — Haar found 65 of 223 keyframes here
(glasses, beard) and a skin-colour blob found 2 on the log footage. A debug contact sheet is written next to the json.

usage: cv-venv python track_face.py <frames_dir> <pts.txt> <yunet.onnx> <out.json>
  frames_dir  thumbnails (kf_%05d.jpg) of the graded portrait proxy, any size with the proxy's aspect
  pts.txt     "n pts_time" per line (ffmpeg showinfo)
"""
import json, pathlib, sys
import cv2, numpy as np

CANVAS_W, CANVAS_H = 1080, 1920
frames_dir, pts_file, model, out = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
pts = [float(l.split()[1]) for l in open(pts_file) if l.strip()]
files = sorted(frames_dir.glob("kf_*.jpg"))
assert len(files) == len(pts), (len(files), len(pts))
det = cv2.FaceDetectorYN.create(model, "", (320, 320), score_threshold=0.5, nms_threshold=0.3, top_k=50)
rows, dbg = [], []
for k, (f, t) in enumerate(zip(files, pts)):
    img = cv2.imread(str(f))
    h, w = img.shape[:2]
    sx, sy = CANVAS_W / w, CANVAS_H / h
    det.setInputSize((w, h))
    _, faces = det.detect(img)
    best = None
    if faces is not None:
        for x, y, bw, bh, *rest in faces:
            if best is None or bw * bh > best[2] * best[3]:
                best = (x, y, bw, bh, rest[-1])
    if best:
        x, y, bw, bh, sc = best
        rows.append(dict(t=round(t, 3), cx=round((x + bw / 2) * sx), cy=round((y + bh / 2) * sy), size=round(bw * sx), det=1, score=round(float(sc), 2)))
    else:
        p = rows[-1] if rows else dict(cx=540, cy=500, size=280)
        rows.append(dict(t=round(t, 3), cx=p["cx"], cy=p["cy"], size=p["size"], det=0, score=0))
    if k % 12 == 0:
        d = img.copy()
        r = rows[-1]
        cv2.line(d, (int(r["cx"] / sx), 0), (int(r["cx"] / sx), h), (0, 255, 255), 2)
        cv2.circle(d, (int(r["cx"] / sx), int(r["cy"] / sy)), 10, (0, 0, 255), 3)
        cv2.putText(d, f"{t:.0f}s {r['cx']},{r['cy']}{'' if r['det'] else ' ?'}", (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        dbg.append(cv2.resize(d, (216, 384)))
json.dump(rows, open(out, "w", encoding="utf-8"), indent=0)
while len(dbg) % 8:
    dbg.append(np.zeros_like(dbg[0]))
sheet = np.vstack([np.hstack(dbg[i:i + 8]) for i in range(0, len(dbg), 8)])
cv2.imwrite(str(pathlib.Path(out).with_name("face_track_debug.jpg")), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
cx = np.array([r["cx"] for r in rows if r["det"]]); cy = np.array([r["cy"] for r in rows if r["det"]])
print(f"{len(rows)} frames, {int(sum(r['det'] for r in rows))} detected; cx p5 {np.percentile(cx, 5):.0f} median {np.median(cx):.0f} p95 {np.percentile(cx, 95):.0f}; "
      f"cy p5 {np.percentile(cy, 5):.0f} median {np.median(cy):.0f} p95 {np.percentile(cy, 95):.0f}; size median {np.median([r['size'] for r in rows if r['det']]):.0f}")
